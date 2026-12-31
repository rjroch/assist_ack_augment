"""Configurable Assist acknowledge beep (Assist Ack Augment)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

try:
    from homeassistant.helpers import config_validation as cv
except ImportError:
    CONFIG_SCHEMA = dict
else:
    CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Import the hook at module load so assist_pipeline modules are imported in
# Home Assistant's import executor, not in async_setup_entry.
try:
    from .pipeline_hook import async_install_hook, async_uninstall_hook
except ImportError:
    async_install_hook = None  # type: ignore[assignment]
    async_uninstall_hook = None  # type: ignore[assignment]

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up Assist Ack Augment."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Assist Ack Augment from a config entry."""
    if async_install_hook is None or not async_install_hook(hass):
        _LOGGER.warning(
            "Assist Ack Augment is loaded but could not hook the voice pipeline"
        )
    else:
        _LOGGER.info("Assist Ack Augment is ready")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload Assist Ack Augment and restore stock pipeline behavior."""
    if async_uninstall_hook is not None:
        async_uninstall_hook(hass)
    return True
