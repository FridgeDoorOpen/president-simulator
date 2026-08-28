# President — Simulation Dashboard (v1)

A self-hosted Flask app that runs simulated games of your house-rules
variant of President and visualizes the results — same shape as the
earlybirds project (scrape/simulate → SQLite → Flask → Chart.js).

## Design

Card-table grounded, not generic dark-mode: felt green background, ivory
"card stock" text, brass for President, brick red for Scum/sweep alerts.
The homepage's rank ladder is the signature element — it mirrors the
climb-or-fall structure that's actually the heart of the game.

## Setup

```bash
cd president_web
pip install -r requirements.txt
python3 simulate_batch.py   # seeds president.db with ~2,000 rounds across several configs
python3 app.py              # runs on http://localhost:5050
```

## Structure

- **sim/** — the validated game engine (`engine.py`) and bot strategies
  (`strategies.py`), same code as the standalone simulator.
- **db.py** — SQLite schema (games → rounds → round_players) and query
  helpers the routes use.
- **simulate_batch.py** — runs batches of games with configurable player
  counts and strategy mixes, writes results to the DB. Edit `configs` in
  `run_default_seed_data()` to change what gets seeded, or call `run_batch()`
  directly for one-off runs.
- **app.py** — Flask routes: `/` (rank ladder + summary + strategy standings),
  `/roles` (seat-position distribution), `/sweeps` (sweep frequency over
  time), `/strategies` (head-to-head bot comparison).
- **templates/**, **static/css/style.css** — the front end.

## What v1 shows

- Rank ladder from the most recently simulated round
- Aggregate stats: games/rounds simulated, total sweeps, sweep rate
- Role distribution by seat (is there a positional advantage?)
- Sweep frequency over the last 250 rounds
- Strategy head-to-head: `greedy_lowest` vs `random_legal` — greedy already
  shows a real edge (avg finish 2.82 vs 3.69, President rate 23% vs 11%
  in the seeded data), which is a nice early signal even though both bots
  are still naive.

## Deploying on your NAS

Same pattern as earlybirds: run behind a production WSGI server (gunicorn)
rather than the Flask dev server, and expose via your existing tunnel/proxy
setup. Not wired up yet — flag it if you want that layer built out.

```bash
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:5050 app:app
```

## Next steps

1. **Smarter bots** in `sim/strategies.py` — once those exist, re-run
   `simulate_batch.py` with more configs and the Strategies page gets a lot
   more interesting.
2. **More seed data / larger batches** — 2,000 rounds is enough to sanity
   check the dashboard, not enough for confident stats yet.
3. **Head-to-head matrix** (à la earlybirds) once there are 3+ distinct
   strategies worth comparing pairwise.
4. **Live "run a batch" button** in the UI instead of a CLI script, if you
   want to trigger new simulations from the browser.
