"""Runs batches of simulated games and stores results in the database."""

import random
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from sim.engine import Player, play_round, assign_roles
from sim.strategies import greedy_lowest_strategy, random_legal_strategy
import db

STRATEGIES = {
    "greedy_lowest": greedy_lowest_strategy,
    "random_legal": random_legal_strategy,
}


def run_batch(num_players: int, num_rounds: int, strategy_names: list[str], seed=None):
    """strategy_names: list of strategy name per seat (len == num_players).
    Simulates one continuous game (roles carry over) of num_rounds rounds."""
    if seed is not None:
        random.seed(seed)

    assert len(strategy_names) == num_players
    players = [
        Player(name=f"Seat{i}_{strategy_names[i]}", strategy=STRATEGIES[strategy_names[i]])
        for i in range(num_players)
    ]

    strategy_config = ",".join(strategy_names)
    game_id = db.insert_game(num_players, strategy_config)

    first_ever = True
    for round_num in range(1, num_rounds + 1):
        seat_of = {id(p): i for i, p in enumerate(players)}
        result = play_round(players, first_ever=first_ever)
        first_ever = False
        assign_roles(result.finish_order)

        player_rows = []
        for finish_pos, p in enumerate(result.finish_order, start=1):
            seat = seat_of[id(p)]
            player_rows.append({
                "seat": seat,
                "player_name": p.name,
                "strategy_name": strategy_names[seat],
                "role": p.role,
                "finish_position": finish_pos,
            })

        db.insert_round(
            game_id=game_id,
            round_number=round_num,
            sweeps=result.sweeps,
            tricks=result.tricks,
            first_ever=(round_num == 1),
            player_rows=player_rows,
        )

    return game_id


def run_default_seed_data():
    """Populates the DB with a reasonable v1 dataset: several player-count
    configs, mixing strategies, so the dashboard has something to show."""
    db.reset_db()

    configs = [
        (3, ["greedy_lowest"] * 3, 300),
        (4, ["greedy_lowest"] * 4, 300),
        (5, ["greedy_lowest"] * 5, 500),
        (6, ["greedy_lowest"] * 6, 300),
        (5, ["greedy_lowest", "greedy_lowest", "random_legal", "random_legal", "greedy_lowest"], 400),
        (6, ["random_legal"] * 6, 200),
    ]
    for i, (n, strat, rounds) in enumerate(configs):
        run_batch(num_players=n, num_rounds=rounds, strategy_names=strat, seed=100 + i)
        print(f"Seeded game with {n} players, {rounds} rounds, strategies={strat}")

    print("Done seeding.")


if __name__ == "__main__":
    run_default_seed_data()
