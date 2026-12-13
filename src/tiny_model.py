"""
A tiny neural network that tries to predict the next drawing from recent ones.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

# imports
import torch
from torch import nn

from baselines import PB_MAX, WHITE_COUNT, WHITE_MAX, score
from dataset import TEST_START, VAL_START, load_draws, split_by_date

# constants
RULES_START = "2015-10-07"   # first drawing with 69 white / 26 red
HISTORY = 10                 # how many past drawings the model sees
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
EPOCHS = 200          # passes through the training questions
LEARNING_RATE = 0.001 # how big each knob nudge is

# functions
def encode(row: dict) -> torch.Tensor:
    """Turn one drawing into 95 slots: 69 white balls, then 26 Powerballs."""
    x = torch.zeros(WHITE_MAX + PB_MAX)
    for col in ("s1", "s2", "s3", "s4", "s5"):
        x[row[col] -1] = 1
    x[WHITE_MAX + row["pb"] - 1] = 1
    return x

def make_examples(draws) -> tuple[torch.Tensor, torch.Tensor]:
    """Build (last HISTORY drawings -> next drawing) pairs, oldest first."""
    rows = [encode(r) for r in draws.to_dict("records")]
    questions = []
    answers = []
    for i in range(HISTORY, len(rows)):
        questions.append(torch.cat(rows[i - HISTORY:i]))
        answers.append(rows[i])
    return torch.stack(questions), torch.stack(answers)

class TinyModel(nn.Module):
    """Two layers: 950 numbers in, 95 ball scores out."""

    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(HISTORY * (WHITE_MAX + PB_MAX), 128),
            nn.ReLU(),
            nn.Linear(128, WHITE_MAX + PB_MAX),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)

def train(model: TinyModel, questions: torch.Tensor, answers: torch.Tensor) -> None:
    """Nudge the model's weights to fit the answers, printing the loss as it goes."""
    loss_fn = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
    questions = questions.to(DEVICE)
    answers = answers.to(DEVICE)
    for epoch in range(EPOCHS):
        optimizer.zero_grad()                       # clear last round's directions
        loss = loss_fn(model(questions), answers)   # steps 1 and 2: guess, measure
        loss.backward()                             # step 3: work out directions
        optimizer.step()                            # step 4: nudge the knobs
        if epoch % 50 == 0:
            print("epoch", epoch, "loss", round(loss.item(), 4))

def predict(model: TinyModel, question: torch.Tensor) -> tuple[set[int], int]:
    """Turn the model's 95 scores into a guess: top 5 white balls, top Powerball."""
    with torch.no_grad():
        scores = model(question.to(DEVICE))
    whites = set((scores[:WHITE_MAX].topk(WHITE_COUNT).indices + 1).tolist())
    pb = int(scores[WHITE_MAX:].argmax()) + 1
    return whites, pb

# entry point
if __name__ == "__main__":
    df = load_draws("main")
    old, current = split_by_date(df, RULES_START)
    before_test, test = split_by_date(current, TEST_START)
    train_rows, val = split_by_date(before_test, VAL_START)

    questions, answers = make_examples(before_test)
    n_val = len(val)
    torch.manual_seed(0)
    model = TinyModel().to(DEVICE)
    train(model, questions[:-n_val], answers[:-n_val])

    total_whites = 0
    total_pb = 0
    for question, row in zip(questions[-n_val:], val.to_dict("records")):
        guess_whites, guess_pb = predict(model, question)
        real_whites = {row["s1"], row["s2"], row["s3"], row["s4"], row["s5"]}
        w, p = score(guess_whites, guess_pb, real_whites, row["pb"])
        total_whites += w
        total_pb += p

    print("model white matches:", total_whites / n_val, " (chance 0.274 to 0.452)")
    print("model pb hit rate:", total_pb / n_val, " (chance 0.013 to 0.070)")