from __future__ import annotations

BADGE_COLOR_RED = "#C2415A"
BADGE_COLOR_BLUE = "#3E6BAA"
BADGE_COLOR_GREEN = "#2F7D5C"
BADGE_COLOR_YELLOW = "#A07A2F"
BADGE_COLOR_ORANGE = "#B86A3C"
BADGE_COLOR_PURPLE = "#6E5AA6"


def get_badge_url(prefix: str, suffix: str, color: str) -> str:
    clean_color = color.lstrip("#")
    return (
        "https://img.shields.io/badge/"
        f"{_convert(prefix)}-{_convert(suffix)}-{clean_color}?style=for-the-badge"
    )


def to_badge_markdown(prefix: str, suffix: str, color: str) -> str:
    url = get_badge_url(prefix, suffix, color)
    return f"![{prefix} {suffix}]({url})"


def build_review_badges(*, success: bool) -> str:
    flow_badge = to_badge_markdown("TyAiFlow", "CodeReview", BADGE_COLOR_PURPLE)
    status_text = "成功" if success else "失败"
    status_color = BADGE_COLOR_GREEN if success else BADGE_COLOR_RED
    status_badge = to_badge_markdown("Status", status_text, status_color)
    return f"{flow_badge} {status_badge}"


def getBadgeUrl(prefix, suffix, color):  # noqa: N802
    return get_badge_url(str(prefix), str(suffix), str(color))


def _convert(raw_str: str) -> str:
    return raw_str.replace("-", "--")
