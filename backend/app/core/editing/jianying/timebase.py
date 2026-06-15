"""Jianying native draft timebase — second-to-microsecond conversion."""

# CapCut/Jianying desktop uses microseconds (us) internally
JIANYING_TIMEBASE = 1_000_000  # 1 second = 1,000,000 us


def seconds_to_jianying_time(seconds: float) -> int:
    """Convert seconds to Jianying internal time (microseconds)."""
    return int(round(seconds * JIANYING_TIMEBASE))


def jianying_time_to_seconds(value: int) -> float:
    """Convert Jianying internal time (microseconds) to seconds."""
    return value / JIANYING_TIMEBASE


def detect_timebase_from_template(template_values: list[int]) -> int:
    """Auto-detect timebase from template values.
    If typical segment durations are ~1-10 * 1e6, it's microseconds.
    """
    if not template_values:
        return JIANYING_TIMEBASE
    avg = sum(template_values) / len(template_values)
    if avg > 100_000:   # values in millions → microseconds
        return 1_000_000
    elif avg > 1000:    # values in thousands → milliseconds
        return 1_000
    else:
        return 1_000_000  # default


def format_jy_duration(seconds: float) -> int:
    """Format a duration for Jianying draft JSON. Always microseconds."""
    return seconds_to_jianying_time(seconds)
