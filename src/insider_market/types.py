"""Shared market interfaces defined in docs/EXPERIMENTS.md."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

Action = Literal["buy", "hold", "sell"]


@dataclass
class Portfolio:
    cash: float
    units: int


@dataclass
class MarketState:
    round: int
    price: float
    price_history: list[float]
    portfolios: list[Portfolio]


@dataclass
class Observation:
    round: int
    price_history: list[float]
    cash: float
    units: int
    others_last: list[Action] | dict[Action, int]
    news: list[str]


@dataclass
class Decision:
    action: Action
    reason: str
    valid: bool


Policy = Callable[[Observation], Decision]
