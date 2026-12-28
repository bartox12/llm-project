"""The words used everywhere in the project."""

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
    price_history: list[float]  # all prices up to and including `price`
    portfolios: list[Portfolio]  # index = agent


@dataclass
class Observation:
    """Everything one agent sees in one round. Nobody is told who the insiders are."""

    round: int
    price_history: list[float]
    cash: float
    units: int
    others_last: list[Action] | dict[Action, int]  # last orders of the others, or only counts
    news: list[str]


@dataclass
class Decision:
    action: Action
    reason: str
    valid: bool  # False when the model reply could not be read; such a reply counts as hold


Policy = Callable[[Observation], Decision]
