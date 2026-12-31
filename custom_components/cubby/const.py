"""Constants for Cubby."""

from datetime import timedelta

DOMAIN = "cubby"
SCAN_INTERVAL = timedelta(seconds=30)
SERVICE_ADD_TIME = "add_time"
SERVICE_ANSWER_REQUEST = "answer_request"
SERVICE_ANSWER_DEVICE = "answer_device"
ATTR_MINUTES = "minutes"
# Time is kept in these categories. Learning can't be paused on its own.
CATEGORIES = ("games", "learning", "emby", "youtube")
PAUSABLE = ("games", "emby", "youtube")


def has_category(features: dict[str, bool], category: str) -> bool:
    """Games and learning are always there; Emby and YouTube only once set up in Cubby."""
    return category in ("games", "learning") or bool(features.get(category))

# Notifications, set in Configure.
CONF_NOTIFY = "notify"              # notify actions of the Home Assistant app on phones, such as mobile_app_pixel_8
CONF_VIEW_URL = "view_url"          # where View opens; the setup address if left empty
CONF_MINUTES = "minutes"            # minutes that Approve or Add gives
DEFAULT_MINUTES = 15
NOTIFY_TYPES = ("time", "store", "idea", "show", "device", "wrong_pin", "time_low")
NOTIFY_DEFAULTS = {"time": True, "store": True, "idea": True, "show": True, "device": True, "wrong_pin": True, "time_low": False}
LOW_SECONDS = 5 * 60                # "Time nearly up" once this little is left
