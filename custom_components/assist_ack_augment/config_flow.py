"""Config flow for Assist Ack Augment."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_AREAS,
    CONF_DOMAINS,
    CONF_ENTITIES,
    CONF_MODE,
    DEFAULT_OPTIONS,
    DOMAIN,
    DOMAIN_OPTIONS,
    MODE_FILTER,
    MODE_SAME_AREA,
)

try:
    import probatio as vol
except ImportError:  # Home Assistant before Probatio
    import voluptuous as vol

MODE_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[
            selector.SelectOptionDict(
                value="same_area",
                label="Same area as the satellite (Home Assistant default)",
            ),
            selector.SelectOptionDict(
                value="always",
                label="Every successful local action",
            ),
            selector.SelectOptionDict(
                value="filter",
                label="Only selected domains, areas, or entities",
            ),
        ],
        mode=selector.SelectSelectorMode.LIST,
        translation_key="acknowledge_mode",
    )
)

MODE_SCHEMA = vol.Schema(
    {vol.Required(CONF_MODE, default=MODE_SAME_AREA): MODE_SELECTOR}
)

FILTER_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_DOMAINS, default=[]): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=DOMAIN_OPTIONS,
                multiple=True,
                custom_value=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
                sort=True,
            )
        ),
        vol.Optional(CONF_AREAS, default=[]): selector.AreaSelector(
            selector.AreaSelectorConfig(multiple=True)
        ),
        vol.Optional(CONF_ENTITIES, default=[]): selector.EntitySelector(
            selector.EntitySelectorConfig(multiple=True)
        ),
    }
)


def _filter_error(user_input: dict[str, Any]) -> dict[str, str]:
    if (
        user_input.get(CONF_DOMAINS)
        or user_input.get(CONF_AREAS)
        or user_input.get(CONF_ENTITIES)
    ):
        return {}
    return {"base": "empty_filter"}


def _entry_settings(entry: ConfigEntry) -> dict[str, Any]:
    return {**DEFAULT_OPTIONS, **dict(entry.data), **dict(entry.options)}


def _options_from_mode(mode: str, filter_input: dict[str, Any] | None = None) -> dict:
    options = {**DEFAULT_OPTIONS, CONF_MODE: mode}
    if mode == MODE_FILTER and filter_input is not None:
        options[CONF_DOMAINS] = list(filter_input.get(CONF_DOMAINS) or [])
        options[CONF_AREAS] = list(filter_input.get(CONF_AREAS) or [])
        options[CONF_ENTITIES] = list(filter_input.get(CONF_ENTITIES) or [])
    return options


class AssistAckAugmentConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Assist Ack Augment."""

    VERSION = 1
    _mode: str = MODE_SAME_AREA

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask which acknowledge mode to use."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            self._mode = user_input[CONF_MODE]
            if self._mode == MODE_FILTER:
                return await self.async_step_filter()
            settings = _options_from_mode(self._mode)
            return self.async_create_entry(
                title="Assist Ack Augment",
                data=settings,
                options=settings,
            )

        return self.async_show_form(step_id="user", data_schema=MODE_SCHEMA)

    async def async_step_filter(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect domain, area, and entity allowlists."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _filter_error(user_input)
            if not errors:
                settings = _options_from_mode(self._mode, user_input)
                return self.async_create_entry(
                    title="Assist Ack Augment",
                    data=settings,
                    options=settings,
                )

        return self.async_show_form(
            step_id="filter",
            data_schema=FILTER_SCHEMA,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> AssistAckAugmentOptionsFlow:
        """Create the options flow."""
        return AssistAckAugmentOptionsFlow()


class AssistAckAugmentOptionsFlow(OptionsFlowWithReload):
    """Handle Assist Ack Augment options."""

    _mode: str = MODE_SAME_AREA

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage acknowledge mode."""
        if user_input is not None:
            self._mode = user_input[CONF_MODE]
            if self._mode == MODE_FILTER:
                return await self.async_step_filter()
            return self.async_create_entry(data=_options_from_mode(self._mode))

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                MODE_SCHEMA, _entry_settings(self.config_entry)
            ),
        )

    async def async_step_filter(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage domain, area, and entity allowlists."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _filter_error(user_input)
            if not errors:
                return self.async_create_entry(
                    data=_options_from_mode(self._mode, user_input)
                )

        return self.async_show_form(
            step_id="filter",
            data_schema=self.add_suggested_values_to_schema(
                FILTER_SCHEMA, _entry_settings(self.config_entry)
            ),
            errors=errors,
        )
