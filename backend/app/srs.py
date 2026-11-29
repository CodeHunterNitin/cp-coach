"""Spaced repetition for re-solving problems (a simplified SM-2 schedule). Pure functions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

Grade = Literal["again", "hard", "good", "easy"]

MIN_EASE = 1.3
START_EASE = 2.5


@dataclass
class Schedule:
    ease: float = START_EASE
    interval_days: int = 1
    reps: int = 0
    lapses: int = 0


def new_card(today: date) -> tuple[Schedule, date]:
    """A freshly added problem comes back tomorrow."""
    s = Schedule()
    return s, today + timedelta(days=1)


def grade(s: Schedule, g: Grade, today: date) -> tuple[Schedule, date]:
    """Return the new schedule and due date after reviewing with grade `g`.

    again: you couldn't re-solve it -> back tomorrow, ease drops.
    hard:  solved with struggle -> interval grows a little.
    good:  solved -> 1 -> 3 -> 7 days, then interval * ease.
    easy:  solved quickly -> bigger jump, ease rises.
    """
    ease, interval, reps, lapses = s.ease, s.interval_days, s.reps, s.lapses
    if g == "again":
        reps, lapses, interval = 0, lapses + 1, 1
        ease = max(MIN_EASE, ease - 0.2)
    elif g == "hard":
        interval = max(1, round(interval * 1.2)) if reps else 1
        ease = max(MIN_EASE, ease - 0.15)
        reps += 1
    elif g == "good":
        interval = 3 if reps == 0 else 7 if reps == 1 else max(interval + 1, round(interval * ease))
        reps += 1
    else:  # easy
        interval = 5 if reps == 0 else max(interval + 2, round(interval * ease * 1.3))
        ease = ease + 0.15
        reps += 1
    interval = min(interval, 365)
    return Schedule(round(ease, 3), interval, reps, lapses), today + timedelta(days=interval)
