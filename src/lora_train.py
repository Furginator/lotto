"""
LoRA-tune a small language model to write the next Powerball drawing.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

# imports
import os
import re
import shutil
from pathlib import Path

import pandas as pd
import torch
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
from safetensors.torch import load_file
from transformers import AutoModelForCausalLM, AutoTokenizer

from baselines import score
from dataset import TEST_START, VAL_START, load_draws, split_by_date
from db import connect
from experiments import log_experiment
from ingest import DB_PATH

# constants
MODEL_NAME = "Qwen/Qwen3-0.6B-Base"   # small base (not chat) language model
HISTORY = 10                          # past drawings shown in each prompt
EPOCHS = 1                            # passes through the training prompts
BATCH_SIZE = 8                        # prompts per knob nudge
LEARNING_RATE = 2e-4                  # how big each nudge is
LORA_RANK = 8                         # size of the LoRA add-on layers
MAX_NEW_TOKENS = 24                   # room for "nn nn nn nn nn | nn"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
DROP_ONLY = True       # train only on windows where every drawing has real machine drop order
SEED = int(os.environ.get("LORA_SEED", "0"))   # set LORA_SEED to repeat the run with new dice
RUNS_DIR = (Path(__file__).resolve().parent.parent / "runs"
            / (("lora_drop_only" if DROP_ONLY else "lora_drop") + (f"_seed{SEED}" if SEED else "")))
CHECKPOINT_DIR = RUNS_DIR / "checkpoint"   # mid-training saves, for crash recovery
CHECKPOINT_EVERY = 50                      # steps between checkpoints
ANSWER_PATTERN = re.compile(r"^\s*(\d+) (\d+) (\d+) (\d+) (\d+) \| (\d+)")


# functions
def load_rules() -> pd.DataFrame:
    """Read the rule periods from pb_rules."""
    conn = connect(DB_PATH)
    rules = pd.read_sql_query("SELECT * FROM pb_rules ORDER BY start_date", conn)
    conn.close()
    return rules


def rules_for(rules: pd.DataFrame, draw_date: str) -> tuple[int, int]:
    """Return (white_max, pb_max) for the rule period containing draw_date."""
    started = rules[rules["start_date"] <= draw_date]
    last = started.iloc[-1]
    return int(last["white_max"]), int(last["pb_max"])


def draw_text(row: dict) -> tuple[str, str]:
    """
    One drawing as (kind, text), e.g. ('drop', ' 31 18 51 43 62 | 12').
    Uses drop order (d1-d5) when known, otherwise the sorted numbers (s1-s5).
    pandas loads d1-d5 as decimals with NaN where unknown, hence notna() and int().
    """
    if pd.notna(row["d1"]):
        kind, cols = "drop", ("d1", "d2", "d3", "d4", "d5")
    else:
        kind, cols = "sorted", ("s1", "s2", "s3", "s4", "s5")
    whites = " ".join(str(int(row[col])) for col in cols)
    return kind, f" {whites} | {int(row['pb'])}"


def make_examples(draws: pd.DataFrame, rules: pd.DataFrame) -> list[dict]:
    """Build one prompt per drawing from the HISTORY drawings before it."""
    rows = draws.to_dict("records")
    examples = []
    for i in range(HISTORY, len(rows)):
        target = rows[i]
        window = rows[i - HISTORY:i + 1]   # the history plus the answer
        if DROP_ONLY and not all(pd.notna(r["d1"]) for r in window):
            continue   # keep only windows that are entirely the machine's real drop order
        white_max, pb_max = rules_for(rules, target["draw_date"])
        lines = []
        for r in rows[i - HISTORY:i]:
            kind, text = draw_text(r)
            lines.append(f"{r['draw_date']} {kind}:{text}")
        target_kind, target_text = draw_text(target)
        legend = (
            "'drop' lines list the white balls in the order they came out of the machine.\n"
            if DROP_ONLY else
            "'drop' lines list the white balls in the order they came out of the machine. "
            "'sorted' lines only show which white balls came out, smallest first.\n"
        )
        prompt = (
            f"Powerball rules: 5 different white balls from 1 to {white_max}, "
            f"1 Powerball from 1 to {pb_max}.\n"
            + legend +
            "Previous drawings:\n" + "\n".join(lines) + "\n"
            f"Next drawing {target['draw_date']} {target_kind}:"
        )
        examples.append({
            "prompt": prompt,
            "answer": target_text + "\n",
            "kind": target_kind,
            "row": target,
            "white_max": white_max,
            "pb_max": pb_max,
        })
    return examples


def make_batch(tokenizer, batch: list[dict]) -> dict[str, torch.Tensor]:
    """Tokenize prompts + answers; only the answer tokens count toward the loss."""
    ids_list, labels_list = [], []
    for ex in batch:
        prompt_ids = tokenizer(ex["prompt"]).input_ids
        answer_ids = tokenizer(ex["answer"]).input_ids + [tokenizer.eos_token_id]
        ids_list.append(prompt_ids + answer_ids)
        labels_list.append([-100] * len(prompt_ids) + answer_ids)   # -100 = ignore
    longest = max(len(ids) for ids in ids_list)
    pad = tokenizer.pad_token_id
    input_ids, labels, mask = [], [], []
    for ids, lab in zip(ids_list, labels_list):
        extra = longest - len(ids)
        input_ids.append(ids + [pad] * extra)
        labels.append(lab + [-100] * extra)
        mask.append([1] * len(ids) + [0] * extra)
    return {
        "input_ids": torch.tensor(input_ids, device=DEVICE),
        "labels": torch.tensor(labels, device=DEVICE),
        "attention_mask": torch.tensor(mask, device=DEVICE),
    }


def save_checkpoint(model, optimizer, epoch: int, step: int, orders: list[list[int]]) -> None:
    """Save the LoRA weights, optimizer and position, so a crash only loses a few steps."""
    model.save_pretrained(str(CHECKPOINT_DIR))
    torch.save(
        {"optimizer": optimizer.state_dict(), "epoch": epoch, "step": step, "orders": orders},
        CHECKPOINT_DIR / "state.pt",
    )


def load_checkpoint(model, optimizer) -> dict | None:
    """Restore a saved checkpoint into model and optimizer; None if there isn't one."""
    state_path = CHECKPOINT_DIR / "state.pt"
    if not state_path.exists():
        return None
    weights = load_file(CHECKPOINT_DIR / "adapter_model.safetensors", device=DEVICE)
    set_peft_model_state_dict(model, weights)
    state = torch.load(state_path, map_location=DEVICE)
    optimizer.load_state_dict(state["optimizer"])
    return state


def train(model, tokenizer, examples: list[dict]) -> None:
    """
    The same guess -> loss -> backward -> step loop as tiny_model.py,
    plus a checkpoint every CHECKPOINT_EVERY steps. If a checkpoint exists,
    training carries on from it with the same shuffle order.
    """
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=LEARNING_RATE
    )
    state = load_checkpoint(model, optimizer)
    if state is None:
        orders = [torch.randperm(len(examples)).tolist() for _ in range(EPOCHS)]  # shuffles
        done_epoch, done_step = 0, 0
    else:
        orders, done_epoch, done_step = state["orders"], state["epoch"], state["step"]
        print("resuming from checkpoint: epoch", done_epoch, "step", done_step)
    model.train()
    step = 0
    for epoch in range(EPOCHS):
        for start in range(0, len(orders[epoch]), BATCH_SIZE):
            if (epoch, step) < (done_epoch, done_step):
                step += 1   # already trained before the crash
                continue
            batch = [examples[i] for i in orders[epoch][start:start + BATCH_SIZE]]
            optimizer.zero_grad()
            loss = model(**make_batch(tokenizer, batch)).loss
            loss.backward()
            optimizer.step()
            if step % 50 == 0:
                print("epoch", epoch, "step", step, "loss", round(loss.item(), 4))
            step += 1
            if step % CHECKPOINT_EVERY == 0:
                save_checkpoint(model, optimizer, epoch, step, orders)


def parse_answer(text: str, white_max: int, pb_max: int) -> tuple[list[int], int] | None:
    """Read 'nn nn nn nn nn | nn' (whites kept in order); None if it breaks the rules."""
    match = ANSWER_PATTERN.match(text)
    if match is None:
        return None
    numbers = [int(n) for n in match.groups()]
    whites, pb = numbers[:5], numbers[5]
    if len(set(whites)) != 5 or min(whites) < 1 or max(whites) > white_max:
        return None
    if not 1 <= pb <= pb_max:
        return None
    return whites, pb


def evaluate(model, tokenizer, examples: list[dict]) -> dict:
    """Generate an answer for each prompt; report rule-following and matches."""
    model.eval()
    valid = total_whites = total_pb = total_positions = 0
    for ex in examples:
        ids = tokenizer(ex["prompt"], return_tensors="pt").to(DEVICE)
        with torch.no_grad():
            out = model.generate(
                **ids,
                max_new_tokens=MAX_NEW_TOKENS,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
            )
        text = tokenizer.decode(out[0, ids.input_ids.shape[1]:], skip_special_tokens=True)
        guess = parse_answer(text, ex["white_max"], ex["pb_max"])
        if guess is None:
            continue   # an invalid answer scores 0 matches
        valid += 1
        row = ex["row"]
        real_whites = {row["s1"], row["s2"], row["s3"], row["s4"], row["s5"]}
        w, p = score(set(guess[0]), guess[1], real_whites, row["pb"])
        total_whites += w
        total_pb += p
        if ex["kind"] == "drop":
            # how many balls are in exactly the right drop position
            real_order = [int(row[col]) for col in ("d1", "d2", "d3", "d4", "d5")]
            total_positions += sum(g == r for g, r in zip(guess[0], real_order))
    n = len(examples)
    n_drop = sum(ex["kind"] == "drop" for ex in examples)
    print("  valid answers:", valid, "of", n)
    print("  white matches:", round(total_whites / n, 3), " (chance 0.274 to 0.452)")
    print("  pb hit rate:", round(total_pb / n, 3), " (chance 0.013 to 0.070)")
    if n_drop:
        print("  position matches:", round(total_positions / n_drop, 3),
              f" (random about 0.072, over {n_drop} drawings with drop order)")
    return {
        "drawings": n,
        "valid": valid,
        "white_matches": round(total_whites / n, 4),
        "pb_hit_rate": round(total_pb / n, 4),
        "position_matches": round(total_positions / n_drop, 4) if n_drop else None,
    }


# entry point
if __name__ == "__main__":
    os.environ["USE_HUB_KERNELS"] = "NO"   # don't auto-download GPU kernels (need triton)
    torch.manual_seed(SEED)   # controls the LoRA starting weights and the shuffle order
    rules = load_rules()
    df = load_draws("main")
    before_test, test = split_by_date(df, TEST_START)
    examples = make_examples(before_test, rules)
    train_ex = [ex for ex in examples if ex["row"]["draw_date"] < VAL_START]
    val_ex = [ex for ex in examples if ex["row"]["draw_date"] >= VAL_START]
    print("train prompts:", len(train_ex), " val prompts:", len(val_ex))
    print("\nexample prompt:\n" + val_ex[0]["prompt"] + val_ex[0]["answer"])

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForCausalLM.from_pretrained(MODEL_NAME, dtype=torch.bfloat16, device_map=DEVICE)

    settings = {
        "model": MODEL_NAME, "game": "powerball", "drawing": "main", "history": HISTORY,
        "order": "drop order only" if DROP_ONLY else "drop when known, else sorted",
        "epochs": EPOCHS, "batch_size": BATCH_SIZE,
        "learning_rate": LEARNING_RATE, "lora_rank": LORA_RANK, "seed": SEED,
        "train": f"all rule periods, before {VAL_START}", "eval": f"{VAL_START} to {TEST_START}",
        "train_prompts": len(train_ex), "val_prompts": len(val_ex),
    }

    resuming = (CHECKPOINT_DIR / "state.pt").exists()
    # The base model answers the same way every time (no sampling, no LoRA),
    # so score it only on seed 0 and only once (not again after a crash).
    if not resuming and SEED == 0:
        print("before LoRA:")
        before = evaluate(model, tokenizer, val_ex)
        log_experiment(f"{RUNS_DIR.name}: base model, no LoRA", settings, before)

    lora = LoraConfig(
        r=LORA_RANK,
        lora_alpha=2 * LORA_RANK,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    train(model, tokenizer, train_ex)

    print("after LoRA:")
    after = evaluate(model, tokenizer, val_ex)

    model.save_pretrained(str(RUNS_DIR))
    print("adapter saved to", RUNS_DIR)
    shutil.rmtree(CHECKPOINT_DIR, ignore_errors=True)   # finished: next run starts fresh
    log_experiment(f"{RUNS_DIR.name}: after LoRA", settings, after, note=f"adapter in {RUNS_DIR}")
