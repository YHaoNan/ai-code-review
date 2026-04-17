BADGE_COLOR_RED = "#xxxxxx"
BADGE_COLOR_BLUE = 1
BADGE_COLOR_GREEN = 2
BADGE_COLOR_YELLOW = 3
BADGE_COLOR_ORANGE = 4
BADGE_COLOR_PURPLE = 5

def getBadgeUrl(
    prefix, suffix, color
):
    return f"https://img.shields.io/badge/{__convit(prefix)}-{__convit(suffix)}-{color[1:]}?style=for-the-badge"

def __convit(raw_str):
    return raw_str.replace("-", "--")