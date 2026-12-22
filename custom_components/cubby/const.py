"""Constants for Cubby."""

from datetime import timedelta

DOMAIN = "cubby"
SCAN_INTERVAL = timedelta(seconds=30)
SERVICE_ADD_TIME = "add_time"
ATTR_MINUTES = "minutes"
# Time is kept in these categories. Learning can't be paused on its own.
CATEGORIES = ("games", "learning", "emby", "youtube")
PAUSABLE = ("games", "emby", "youtube")


def has_category(features: dict[str, bool], category: str) -> bool:
    """Games and learning are always there; Emby and YouTube only once set up in Cubby."""
    return category in ("games", "learning") or bool(features.get(category))
