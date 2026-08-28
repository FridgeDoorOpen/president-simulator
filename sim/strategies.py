"""Simple starting strategies. These are deliberately naive — the point is
to get the engine producing valid games, then iterate toward smarter bots
(and eventually compare heuristics against each other) for the strategy guide.
"""

from collections import Counter
from .engine import RANK_STRENGTH


def _combos_from_hand(hand):
    counts = Counter(c.rank for c in hand)
    combos = []  # (rank, count, [cards])
    for rank, cnt in counts.items():
        cards_of_rank = [c for c in hand if c.rank == rank]
        for k in range(1, cnt + 1):
            combos.append((rank, k, cards_of_rank[:k]))
    return combos


def greedy_lowest_strategy(hand, pile_rank, pile_count, must_include_3c):
    """Plays the lowest legal combo that clears the pile requirement.
    Passes if nothing legal. Never voluntarily passes when it could play
    (no holding back) — a simple baseline, not a good player."""
    combos = _combos_from_hand(hand)

    if pile_rank is None:
        # Leading: play lowest single, unless must include 3 of clubs
        if must_include_3c:
            three_clubs = next(c for c in hand if c.rank == "3" and c.suit == "C")
            return ("3", [three_clubs])
        singles = [c for c in combos if c[1] == 1]
        singles.sort(key=lambda c: RANK_STRENGTH[c[0]])
        rank, k, cards = singles[0]
        return (rank, cards)

    legal = [c for c in combos if c[1] == pile_count and RANK_STRENGTH[c[0]] >= RANK_STRENGTH[pile_rank]]
    if not legal:
        return None
    legal.sort(key=lambda c: RANK_STRENGTH[c[0]])
    rank, k, cards = legal[0]
    return (rank, cards)


def random_legal_strategy(hand, pile_rank, pile_count, must_include_3c):
    import random
    combos = _combos_from_hand(hand)

    if pile_rank is None:
        if must_include_3c:
            three_clubs = next(c for c in hand if c.rank == "3" and c.suit == "C")
            return ("3", [three_clubs])
        rank, k, cards = random.choice([c for c in combos if c[1] == 1] or combos)
        return (rank, cards)

    legal = [c for c in combos if c[1] == pile_count and RANK_STRENGTH[c[0]] >= RANK_STRENGTH[pile_rank]]
    if not legal or random.random() < 0.3:  # sometimes pass even if legal, for variety
        return None if legal else None
    rank, k, cards = random.choice(legal)
    return (rank, cards)
