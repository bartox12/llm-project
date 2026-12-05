import random

import pytest

from insider_market.rules import momentum_policy, random_policy
from insider_market.types import Observation


def obs(prices):
    return Observation(len(prices) - 1, prices, 1000.0, 10, [], [])


@pytest.mark.parametrize(
    "prices, action",
    [([100.0], "hold"), ([100.0, 100.0], "hold"), ([100.0, 101.0], "buy"), ([100.0, 99.0], "sell")],
)
def test_momentum_follows_last_price_move(prices, action):
    assert momentum_policy()(obs(prices)).action == action


def test_random_policy_is_valid_and_repeatable():
    first = random_policy(random.Random(7))
    second = random_policy(random.Random(7))
    actions = [first(obs([100.0])).action for _ in range(30)]
    assert actions == [second(obs([100.0])).action for _ in range(30)]
    assert set(actions) == {"buy", "hold", "sell"}
