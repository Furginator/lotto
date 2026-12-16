# Lotto Lab

*In loving memory of Patricia Furuglyas*

Every Powerball and Mega Millions drawing, the order the balls actually came out of the machine,
and tools to explore them.

**Website:** https://furginator.github.io/lotto/

## What's here

- **A data pipeline** (Python + SQLite). It downloads public results from three state lotteries
  (Texas, New York, Missouri), loads them as-is into staging tables, and cleans and cross-checks
  them with SQL. It keeps the machine drop order wherever a source recorded it.
- **Rule periods** for both games. Every number is checked against how many balls were in the
  machine that day.
- **Experiments**: baselines, a small neural network, and LoRA fine-tuning of a small language
  model on drop-order history. Every run is logged in `results/experiments.jsonl`.
- **A website** (`docs/`, served by GitHub Pages): check your numbers, number profiles, a
  drop-order map, and jackpot history.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements.txt   # install the torch build for your GPU separately
python src/ingest.py              # download sources, build data/sql/lotto.db
python src/fetch_videos.py        # optional: official drawing videos (needs YOUTUBE_API_KEY)
python src/fetch_reports.py       # optional: viewer drop-order reports (needs REPORTS_CSV_URL)
python src/build_site.py          # export the website data to docs/data/
python src/review.py              # optional: review station, check drawings against their videos
```

To preview the site locally, run `python -m http.server -d docs` and open http://localhost:8000.

The live site updates itself every morning: `.github/workflows/update-site.yml` runs the steps above
(except `review.py`) on GitHub and pushes `docs/` when there are new drawings, videos or reports.
It reads `YOUTUBE_API_KEY` and `REPORTS_CSV_URL` from the repository's Actions secrets.

## Layout

| Path | What it is |
|---|---|
| `src/ingest.py` | Download sources, load staging, run the SQL steps |
| `data/sql/` | Table designs, transforms, rule periods, data checks, gold views |
| `src/build_site.py` | Export drawings, rules and jackpots for the website |
| `docs/` | The website |
| `src/dataset.py`, `baselines.py`, `evaluate.py` | Train/validation/test split and random baselines |
| `src/tiny_model.py`, `lora_train.py` | Models |
| `src/lotto_tools.py`, `mcp_server.py` | Read-only tools for AI assistants (MCP) |

## Data and disclaimer

The winning numbers are compiled from public results published by the Texas Lottery,
New York State (data.ny.gov) and the Missouri Lottery. This project is not affiliated with,
endorsed by, or connected to any lottery. Powerball and Mega Millions are named only to describe
the games. Always confirm results with your official state lottery.

## License

Code is released under the MIT License (see `LICENSE`).
