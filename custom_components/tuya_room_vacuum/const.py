"""Constants for the Tuya Room Vacuum integration."""

from __future__ import annotations

DOMAIN = "tuya_room_vacuum"

CONF_DEVICE_ID = "device_id"
CONF_LOCAL_KEY = "local_key"
CONF_PROTOCOL_VERSION = "protocol_version"
CONF_MAP_ID = "map_id"
CONF_MODEL = "model"
CONF_SEGMENT_NAMES = "segment_names"
CONF_CLOUD_REGION = "cloud_region"
CONF_CLOUD_KEY = "cloud_key"
CONF_CLOUD_SECRET = "cloud_secret"

DEFAULT_CLOUD_REGION = "us"
CLOUD_REGIONS = ["us", "us-e", "eu", "eu-w", "in", "sg", "cn"]

DEFAULT_NAME = "Robot vacuum"
DEFAULT_PROTOCOL_VERSION = "3.3"
PROTOCOL_VERSIONS = ["3.1", "3.2", "3.3", "3.4", "3.5"]

# Data points (DPs) as reverse-engineered on a KaBuM! Smart 900
# (Tuya product 7vx4ulan46paequq). Other Tuya vacuums that use the
# JSON command channel on DP127 are likely to share this layout.
DP_SWITCH_GO = 101  # start/stop cleaning (bool)
DP_PAUSE = 102  # pause (bool)
DP_SWITCH_CHARGE = 103  # return to dock (bool)
DP_MODE = 104  # mode: selectroom, backcharge, ...
DP_STATUS = 105  # status, see STATUS_OPTIONS
DP_BATTERY = 106
DP_LOCATE = 112  # makes the robot speak (bool)
DP_CLEAN_TIME = 107  # current task, seconds
DP_CLEAN_AREA = 108  # current task, m²
DP_SUCTION = 109
DP_WATER_LEVEL = 110
DP_TOTAL_TIME = 116  # seconds
DP_TOTAL_AREA = 117  # m²
DP_TOTAL_COUNT = 118
DP_FAULT = 122
DP_PATH = 123  # live path (base64 JSON)
DP_COMMAND = 127  # command channel (base64 JSON)
DP_EVENT = 128  # event / voice prompt code
DP_MOP_INSTALLED = 138  # mop attached (bool)
DP_ONLY_MOP = 141  # mop without vacuuming (bool); needs the mop attached

# Consumables: seconds of use. Lifetimes derived from the vendor app.
# DP order (side, main, filter) follows the usual Tuya layout.
CONSUMABLES = (
    # key, dp, lifetime (h)
    ("side_brush", 119, 200),
    ("main_brush", 120, 300),
    ("filter", 121, 150),
)

# Values the robot accepts, weakest first. DP109 also reports "mop", which is not a choice.
SUCTION_LEVELS = ["quiet", "auto", "strong", "max"]
WATER_LEVELS = ["low", "mid", "high"]

# Status values (DP105) -> activity groups
STATUS_DOCKED = {"chargring", "charging", "fullcharge", "charge_done", "dustcenterworking"}
STATUS_RETURNING = {"tocharge", "goto_charge", "backcharge"}
STATUS_PAUSED = {"pause", "paused"}
STATUS_IDLE = {"standby", "sleep", "idle", "dormant"}
STATUS_ERROR = {"fault", "error"}

# Known raw status values (enum sensor options; translated in strings.json).
STATUS_OPTIONS = [
    "selectroom",
    "totaling",
    "smart",
    "zone",
    "pose",
    "part",
    "sweep",
    "mop",
    "areaing",
    "pointing",
    "curpointing",
    "remotectl",
    "tocharge",
    "goto_charge",
    "backcharge",
    "dustcenterworking",
    "chargring",
    "charging",
    "fullcharge",
    "charge_done",
    "standby",
    "idle",
    "pause",
    "paused",
    "sleep",
    "dormant",
    "fault",
    "error",
]

# Room-clean command (DP127)
INFO_TYPE_ROOM_CLEAN = 21023
INFO_TYPE_MODE = 21005
INFO_TYPE_ENVELOPE = 30000
MODE_ROOM_CLEAN = "reAppointClean"

# Client
SOCKET_TIMEOUT = 1.0
HEARTBEAT_INTERVAL = 10.0
STATUS_POLL_INTERVAL = 60.0
RECONNECT_MIN = 5.0
RECONNECT_MAX = 60.0
NO_DATA_TIMEOUT = 300.0  # reconnect after this long without any DP
REFUSED_POLLS = 3  # consecutive refused status queries before reporting it
IGNORED_ERRORS = {"904"}  # periodic packet tinytuya cannot decode
