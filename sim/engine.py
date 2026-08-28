"""
President — House Rules Simulator (core engine)

Implements the confirmed family rule set:
- Single 52-card deck, no Jokers, 3-6 players
- Ranking: 3 (low) ... A, 2 (high)
- Roles by previous-round finish order: President, Vice President, Neutral(s),
  Vice Scum, Scum (VP/VS only exist at 4+ players; see assign_roles for the
  small-table convention)
- Exchange: President<->Scum swap 2 (Scum's best forced), VP<->VS swap 1
- First-ever round: no roles, no exchange, holder of 3 of clubs leads and
  must include it in their opening play
- Subsequent rounds: Scum leads
- On your turn: play a combo (single/pair/triple/quad, all same rank) that
  matches or beats the count+rank on top of the pile, or pass
- Sweep: a running count of consecutive same-rank cards on the pile; reaching
  4 (built up across one or more plays) clears the pile, every player
  discards one card face-up out of the game for the round, and the player
  who completed the 4th card leads next
- No cumulative scoring across rounds — only current rank matters
"""

from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import Optional

RANK_ORDER = ["3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A", "2"]
RANK_STRENGTH = {r: i for i, r in enumerate(RANK_ORDER)}
SUITS = ["C", "D", "H", "S"]


@dataclass(frozen=True)
class Card:
    rank: str
    suit: str

    @property
    def strength(self) -> int:
        return RANK_STRENGTH[self.rank]

    def __repr__(self):
        return f"{self.rank}{self.suit}"

    def __lt__(self, other: "Card"):
        return self.strength < other.strength


def make_deck() -> list[Card]:
    return [Card(r, s) for r in RANK_ORDER for s in SUITS]


ROLE_PRESIDENT = "President"
ROLE_VP = "Vice President"
ROLE_NEUTRAL = "Neutral"
ROLE_VS = "Vice Scum"
ROLE_SCUM = "Scum"


@dataclass
class Player:
    name: str
    hand: list[Card] = field(default_factory=list)
    role: Optional[str] = None
    strategy: Optional[callable] = None  # (hand, pile_rank, pile_count, must_include_3c) -> choice

    def sorted_hand(self):
        return sorted(self.hand, key=lambda c: c.strength)

    def choose_play(self, hand, pile_rank, pile_count, must_include_3c):
        if self.strategy is None:
            raise ValueError(f"{self.name} has no strategy assigned")
        return self.strategy(hand, pile_rank, pile_count, must_include_3c)


def deal(players: list[Player], deck: Optional[list[Card]] = None):
    deck = deck or make_deck()
    random.shuffle(deck)
    for p in players:
        p.hand = []
    i = 0
    n = len(players)
    for card in deck:
        players[i % n].hand.append(card)
        i += 1


def assign_roles(players_in_finish_order: list[Player]):
    """players_in_finish_order[0] finished first (new President) ...
    players_in_finish_order[-1] finished last (new Scum).

    Small-table convention (not deeply tested against family play):
      n == 3: President / Neutral / Scum
      n >= 4: President / VP / [Neutral...] / Vice Scum / Scum
    """
    n = len(players_in_finish_order)
    if n < 3:
        for p in players_in_finish_order:
            p.role = ROLE_NEUTRAL
        return
    if n == 3:
        roles = [ROLE_PRESIDENT, ROLE_NEUTRAL, ROLE_SCUM]
    else:
        roles = [ROLE_NEUTRAL] * n
        roles[0] = ROLE_PRESIDENT
        roles[1] = ROLE_VP
        roles[-1] = ROLE_SCUM
        roles[-2] = ROLE_VS
    for p, r in zip(players_in_finish_order, roles):
        p.role = r


def do_exchange(players: list[Player]):
    """President<->Scum swap 2 (Scum's best are forced), VP<->VS swap 1.
    No-op if roles aren't set (i.e. first-ever round)."""
    by_role = {p.role: p for p in players}
    if ROLE_PRESIDENT in by_role and ROLE_SCUM in by_role:
        pres, scum = by_role[ROLE_PRESIDENT], by_role[ROLE_SCUM]
        _swap(pres, scum, 2)
    if ROLE_VP in by_role and ROLE_VS in by_role:
        vp, vs = by_role[ROLE_VP], by_role[ROLE_VS]
        _swap(vp, vs, 1)


def _swap(high: Player, low: Player, n: int):
    high_worst = sorted(high.hand, key=lambda c: c.strength)[:n]
    low_best = sorted(low.hand, key=lambda c: c.strength, reverse=True)[:n]
    for c in high_worst:
        high.hand.remove(c)
    for c in low_best:
        low.hand.remove(c)
    high.hand.extend(low_best)
    low.hand.extend(high_worst)


def legal_combos(hand: list[Card]) -> list[tuple[str, int]]:
    """Returns list of (rank, count) combos available in hand, count 1-4."""
    from collections import Counter
    counts = Counter(c.rank for c in hand)
    combos = []
    for rank, cnt in counts.items():
        for k in range(1, cnt + 1):
            combos.append((rank, k))
    return combos


def find_three_of_clubs(players: list[Player]) -> int:
    for i, p in enumerate(players):
        if any(c.rank == "3" and c.suit == "C" for c in p.hand):
            return i
    raise ValueError("3 of clubs not found — deck/deal issue")


class RoundResult:
    def __init__(self):
        self.finish_order: list[Player] = []
        self.sweeps = 0
        self.tricks = 0


def play_round(players: list[Player], first_ever: bool, verbose: bool = False) -> RoundResult:
    """Plays one full round to completion using each player's `choose_play`
    strategy function. Mutates player hands. Returns finish order."""
    deal(players)
    if not first_ever:
        do_exchange(players)

    n = len(players)
    active = list(range(n))  # indices of players still in the round (have cards)
    result = RoundResult()

    # Determine leader
    if first_ever:
        leader = find_three_of_clubs(players)
        must_include_3c = True
    else:
        scum_idx = next(i for i, p in enumerate(players) if p.role == ROLE_SCUM)
        leader = scum_idx
        must_include_3c = False

    pile_rank: Optional[str] = None
    pile_count = 0          # size of the last combo played (for matching count)
    rank_run_count = 0      # cumulative cards of current pile_rank played consecutively
    passed_since_lead: set[int] = set()
    turn = leader
    last_player_to_play: Optional[int] = None

    def next_active(i):
        # Finds the next player (by seat order) still active, without
        # requiring `i` itself to still be in `active` (it may have just
        # finished its hand this turn).
        j = (i + 1) % n
        while j not in active:
            j = (j + 1) % n
        return j

    safety = 0
    while len(active) > 1:
        safety += 1
        if safety > 5000:
            raise RuntimeError("Round did not terminate — bug in engine")

        player = players[turn]
        if not player.hand:
            # shouldn't happen; guarded by removal below
            turn = next_active(turn)
            continue

        choice = player.choose_play(
            hand=player.hand,
            pile_rank=pile_rank,
            pile_count=pile_count,
            must_include_3c=must_include_3c and turn == leader and pile_rank is None,
        )
        # choice is either None (pass) or (rank, [cards])
        if choice is None:
            passed_since_lead.add(turn)
            if verbose:
                print(f"{player.name} passes")
        else:
            rank, cards = choice
            for c in cards:
                player.hand.remove(c)
            if verbose:
                print(f"{player.name} plays {cards}")

            if rank == pile_rank:
                rank_run_count += len(cards)
            else:
                rank_run_count = len(cards)
            pile_rank = rank
            pile_count = len(cards)
            last_player_to_play = turn
            must_include_3c = False
            result.tricks += 1

            if not player.hand:
                result.finish_order.append(player)
                active.remove(turn)

            if rank_run_count >= 4:
                # SWEEP
                result.sweeps += 1
                if verbose:
                    print(f"SWEEP triggered by {player.name}")
                for p in players:
                    if p.hand:
                        worst = min(p.hand, key=lambda c: c.strength)
                        p.hand.remove(worst)
                        if not p.hand and p not in result.finish_order:
                            result.finish_order.append(p)
                active = [i for i in active if players[i].hand]
                pile_rank, pile_count, rank_run_count = None, 0, 0
                passed_since_lead = set()
                if not active:
                    break
                if turn in active:
                    leader = turn
                else:
                    leader = active[0]
                turn = leader
                last_player_to_play = None
                continue

            passed_since_lead = set()

        if len(active) <= 1:
            break

        # Check if pile clears (everyone else active has passed since last play)
        others = [i for i in active if i != last_player_to_play]
        if last_player_to_play is not None and all(i in passed_since_lead for i in others):
            pile_rank, pile_count, rank_run_count = None, 0, 0
            passed_since_lead = set()
            leader = last_player_to_play if last_player_to_play in active else active[0]
            turn = leader
            last_player_to_play = None
            continue

        turn = next_active(turn)

    # last remaining player is last place
    if active:
        result.finish_order.append(players[active[0]])

    return result
