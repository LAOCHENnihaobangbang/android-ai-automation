import random

from app.core.loop import human_reaction_delay_seconds


def test_human_reaction_delay_skips_wait_actions():
    delay = human_reaction_delay_seconds(
        "wait",
        min_ms=1200,
        max_ms=2800,
        enabled=True,
        rng=random.Random(1),
    )

    assert delay == 0


def test_human_reaction_delay_uses_configured_range_for_clicks():
    delay = human_reaction_delay_seconds(
        "click",
        min_ms=1200,
        max_ms=2800,
        enabled=True,
        rng=random.Random(2),
    )

    assert 1.2 <= delay <= 2.8


def test_human_reaction_delay_can_be_disabled():
    delay = human_reaction_delay_seconds(
        "click",
        min_ms=1200,
        max_ms=2800,
        enabled=False,
        rng=random.Random(3),
    )

    assert delay == 0
