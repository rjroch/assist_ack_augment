"""Constants for Assist Ack Augment."""

from typing import Final

DOMAIN: Final = "assist_ack_augment"

CONF_MODE: Final = "acknowledge_mode"
CONF_DOMAINS: Final = "acknowledge_domains"
CONF_AREAS: Final = "acknowledge_areas"
CONF_ENTITIES: Final = "acknowledge_entities"

MODE_SAME_AREA: Final = "same_area"
MODE_ALWAYS: Final = "always"
MODE_FILTER: Final = "filter"

MODES: Final = (MODE_SAME_AREA, MODE_ALWAYS, MODE_FILTER)

DEFAULT_OPTIONS: Final = {
    CONF_MODE: MODE_SAME_AREA,
    CONF_DOMAINS: [],
    CONF_AREAS: [],
    CONF_ENTITIES: [],
}

# Domains commonly used with local Assist intents. Custom values are allowed.
DOMAIN_OPTIONS: Final = [
    "alarm_control_panel",
    "button",
    "climate",
    "cover",
    "fan",
    "humidifier",
    "input_boolean",
    "lawn_mower",
    "light",
    "lock",
    "media_player",
    "remote",
    "scene",
    "script",
    "siren",
    "switch",
    "vacuum",
    "valve",
    "water_heater",
]

ACTION_DONE: Final = "action_done"
ISSUE_PIPELINE_HOOK: Final = "pipeline_hook_unavailable"
HOOK_METHOD: Final = "_get_all_targets_in_satellite_area"
