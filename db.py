"""SQLite storage for simulation results."""

import sqlite3
from contextlib import contextmanager

DB_PATH = "president.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    num_players INTEGER NOT NULL,
    strategy_config TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rounds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL REFERENCES games(id),
    round_number INTEGER NOT NULL,
    sweeps INTEGER NOT NULL,
    tricks INTEGER NOT NULL,
    first_ever INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS round_players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    round_id INTEGER NOT NULL REFERENCES rounds(id),
    seat INTEGER NOT NULL,
    player_name TEXT NOT NULL,
    strategy_name TEXT NOT NULL,
    role TEXT NOT NULL,
    finish_position INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rounds_game ON rounds(game_id);
CREATE INDEX IF NOT EXISTS idx_round_players_round ON round_players(round_id);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def reset_db():
    with get_conn() as conn:
        conn.executescript("""
            DROP TABLE IF EXISTS round_players;
            DROP TABLE IF EXISTS rounds;
            DROP TABLE IF EXISTS games;
        """)
    init_db()


def insert_game(num_players: int, strategy_config: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO games (num_players, strategy_config) VALUES (?, ?)",
            (num_players, strategy_config),
        )
        return cur.lastrowid


def insert_round(game_id: int, round_number: int, sweeps: int, tricks: int,
                  first_ever: bool, player_rows: list[dict]) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO rounds (game_id, round_number, sweeps, tricks, first_ever) "
            "VALUES (?, ?, ?, ?, ?)",
            (game_id, round_number, sweeps, tricks, int(first_ever)),
        )
        round_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO round_players (round_id, seat, player_name, strategy_name, "
            "role, finish_position) VALUES (?, ?, ?, ?, ?, ?)",
            [(round_id, r["seat"], r["player_name"], r["strategy_name"],
              r["role"], r["finish_position"]) for r in player_rows],
        )
        return round_id


# --- Query helpers used by the Flask routes ---

def summary_stats():
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as n_rounds, COALESCE(SUM(sweeps),0) as total_sweeps, "
            "COALESCE(SUM(tricks),0) as total_tricks FROM rounds"
        ).fetchone()
        n_games = conn.execute("SELECT COUNT(*) as n FROM games").fetchone()["n"]
        return {
            "n_games": n_games,
            "n_rounds": row["n_rounds"],
            "total_sweeps": row["total_sweeps"],
            "total_tricks": row["total_tricks"],
            "sweep_rate": (row["total_sweeps"] / row["total_tricks"]) if row["total_tricks"] else 0,
        }


def role_distribution_by_seat():
    """For each seat number, how many times it ended a round in each role."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT seat, role, COUNT(*) as n FROM round_players GROUP BY seat, role ORDER BY seat"
        ).fetchall()
    return [dict(r) for r in rows]


def current_rank_ladder():
    """Most recent round's role assignment, for the 'rank ladder' hero view."""
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return []
        rows = conn.execute(
            "SELECT seat, player_name, role FROM round_players WHERE round_id = ? ORDER BY seat",
            (row["id"],),
        ).fetchall()
    role_order = {"President": 0, "Vice President": 1, "Neutral": 2, "Vice Scum": 3, "Scum": 4}
    return sorted([dict(r) for r in rows], key=lambda r: role_order.get(r["role"], 2))


def sweeps_per_round_series(limit=300):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT round_number, sweeps FROM rounds ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return list(reversed([dict(r) for r in rows]))


def role_counts_overall():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT role, COUNT(*) as n FROM round_players GROUP BY role"
        ).fetchall()
    return {r["role"]: r["n"] for r in rows}


def strategy_head_to_head():
    """Average finish position by strategy name, across all rounds played."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT strategy_name, "
            "COUNT(*) as n_rounds, "
            "AVG(finish_position) as avg_finish, "
            "SUM(CASE WHEN role = 'President' THEN 1 ELSE 0 END) as president_count, "
            "SUM(CASE WHEN role = 'Scum' THEN 1 ELSE 0 END) as scum_count "
            "FROM round_players GROUP BY strategy_name"
        ).fetchall()
    return [dict(r) for r in rows]
