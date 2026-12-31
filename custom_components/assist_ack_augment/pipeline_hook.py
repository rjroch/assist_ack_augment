"""Wrap Assist pipeline acknowledgement with configurable filters."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import wraps
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)

from .acknowledge import (
    AcknowledgeOptions,
    MatchedTarget,
    collect_entity_ids,
    custom_acknowledge_decision,
    parse_intent_output,
)
from .const import DOMAIN, HOOK_METHOD, ISSUE_PIPELINE_HOOK

_LOGGER = logging.getLogger(__name__)

_INTENT_ATTR = "_assist_ack_augment_intent"
_PatchedMethod = Callable[..., Any]

try:
    from homeassistant.components.assist_pipeline.const import ACKNOWLEDGE_PATH
except ImportError:
    ACKNOWLEDGE_PATH = None

# Import at module load (HA import executor), never from the event loop.
_PROCESSOR_CLASSES: list[type] = []
_SEEN_PROCESSORS: set[int] = set()


def _register_processor(cls: type | None) -> None:
    if cls is None:
        return
    marker = id(cls)
    if marker in _SEEN_PROCESSORS:
        return
    _SEEN_PROCESSORS.add(marker)
    _PROCESSOR_CLASSES.append(cls)


try:
    from homeassistant.components.assist_pipeline.default_pipeline import (  # noqa: E402
        _DefaultPipelineProcessor,
    )
except ImportError:
    pass
else:
    _register_processor(_DefaultPipelineProcessor)

try:
    from homeassistant.components.assist_pipeline.agent_pipeline import (  # noqa: E402
        _AgentPipelineProcessor,
    )
except ImportError:
    pass
else:
    _register_processor(_AgentPipelineProcessor)

try:
    from homeassistant.components.assist_pipeline.run import (  # noqa: E402
        PipelineRun as RunPipelineRun,
    )
except ImportError:
    pass
else:
    _register_processor(RunPipelineRun)

try:
    from homeassistant.components.assist_pipeline.pipeline import (  # noqa: E402
        PipelineRun as LegacyPipelineRun,
    )
except ImportError:
    pass
else:
    _register_processor(LegacyPipelineRun)


@dataclass
class HookState:
    """Installed wraps of pipeline methods."""

    originals: list[tuple[type, str, _PatchedMethod]] = field(default_factory=list)


def iter_processor_classes() -> list[type]:
    """Return Assist pipeline classes we can wrap."""
    return list(_PROCESSOR_CLASSES)


def _hass_from_processor(processor: Any) -> HomeAssistant | None:
    host = getattr(processor, "host", None)
    if host is not None:
        hass = getattr(host, "hass", None)
        if hass is not None:
            return hass
    return getattr(processor, "hass", None)


def _response_type(intent_response: Any) -> str:
    response_type = getattr(intent_response, "response_type", None)
    if response_type is None:
        return ""
    return str(response_type)


def resolve_entity_area_id(hass: HomeAssistant, entity_id: str) -> str | None:
    """Return the effective area of an entity, matching Assist pipeline logic."""
    entity_registry = er.async_get(hass)
    entry = entity_registry.async_get(entity_id)
    if entry is None:
        return None
    if entry.area_id:
        return entry.area_id
    if entry.device_id is None:
        return None

    device_registry = dr.async_get(hass)
    device = device_registry.async_get(entry.device_id)
    if device is None:
        return None

    effective = getattr(dr, "async_get_effective_area_id", None)
    if effective is not None:
        return effective(hass, device)
    return device.area_id


def _success_ids(intent_response: Any) -> list[str]:
    ids: list[str] = []
    for result in getattr(intent_response, "success_results", None) or ():
        entity_id = getattr(result, "id", None)
        if entity_id:
            ids.append(str(entity_id))
    return ids


def targets_from_entity_ids(
    hass: HomeAssistant | None, entity_ids: list[str]
) -> list[MatchedTarget]:
    """Build filter targets from entity ids."""
    targets: list[MatchedTarget] = []
    for entity_id in entity_ids:
        domain = entity_id.split(".", 1)[0]
        area_id = resolve_entity_area_id(hass, entity_id) if hass else None
        targets.append(
            MatchedTarget(entity_id=entity_id, domain=domain, area_id=area_id)
        )
    return targets


def targets_from_intent_response(
    hass: HomeAssistant, intent_response: Any
) -> list[MatchedTarget]:
    """Turn matched intent states (or success targets) into filter targets."""
    matched_ids = [
        str(getattr(state, "entity_id", "") or "")
        for state in getattr(intent_response, "matched_states", None) or ()
    ]
    entity_ids = collect_entity_ids(
        matched_entity_ids=matched_ids,
        success_ids=_success_ids(intent_response),
    )
    return targets_from_entity_ids(hass, entity_ids)


def _current_options(hass: HomeAssistant) -> AcknowledgeOptions:
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        _LOGGER.warning("No %s config entry; using same-area default", DOMAIN)
        return AcknowledgeOptions()
    entry = entries[0]
    merged = {**dict(entry.data), **dict(entry.options)}
    return AcknowledgeOptions.from_mapping(merged)


def _decision_from_output(
    hass: HomeAssistant | None, intent_output: Any, options: AcknowledgeOptions
) -> bool | None:
    response_type, entity_ids = parse_intent_output(
        intent_output if isinstance(intent_output, dict) else None
    )
    targets = targets_from_entity_ids(hass, entity_ids)
    decision = custom_acknowledge_decision(
        response_type=response_type,
        targets=targets,
        options=options,
    )
    _LOGGER.info(
        "Acknowledge decision=%s mode=%s response_type=%s targets=%s domains=%s areas=%s entities=%s",
        "beep"
        if decision is True
        else "speak"
        if decision is False
        else "same_area",
        options.mode,
        response_type,
        entity_ids,
        sorted(options.domains),
        sorted(options.areas),
        sorted(options.entities),
    )
    return decision


def _make_area_wrapper(original: _PatchedMethod) -> _PatchedMethod:
    @wraps(original)
    def wrapped(self: Any, intent_response: Any, *args: Any, **kwargs: Any) -> bool:
        hass = _hass_from_processor(self)
        if hass is None:
            return original(self, intent_response, *args, **kwargs)

        options = _current_options(hass)
        decision = custom_acknowledge_decision(
            response_type=_response_type(intent_response),
            targets=targets_from_intent_response(hass, intent_response),
            options=options,
        )
        if decision is None:
            return original(self, intent_response, *args, **kwargs)
        return decision

    return wrapped


def _make_event_wrapper(original: _PatchedMethod) -> _PatchedMethod:
    @wraps(original)
    def wrapped(self: Any, event: Any, *args: Any, **kwargs: Any) -> Any:
        event_type = str(getattr(event, "type", "") or "")
        if event_type in {"intent-end", "INTENT_END"}:
            data = getattr(event, "data", None) or {}
            if isinstance(data, dict):
                setattr(self, _INTENT_ATTR, data.get("intent_output"))
        return original(self, event, *args, **kwargs)

    return wrapped


def _make_recognize_wrapper(original: _PatchedMethod) -> _PatchedMethod:
    @wraps(original)
    async def wrapped(self: Any, *args: Any, **kwargs: Any) -> Any:
        result = await original(self, *args, **kwargs)
        if not (isinstance(result, tuple) and len(result) == 2):
            return result

        speech, flag = result
        hass = _hass_from_processor(self)
        if hass is None:
            return result

        host = getattr(self, "host", self)
        intent_output = getattr(host, _INTENT_ATTR, None)
        decision = _decision_from_output(hass, intent_output, _current_options(hass))
        if decision is None:
            return speech, flag
        return speech, decision

    return wrapped


def _make_tts_wrapper(original: _PatchedMethod) -> _PatchedMethod:
    @wraps(original)
    async def wrapped(
        self: Any,
        tts_input: str,
        override_media_path: Any | None = None,
        **kwargs: Any,
    ) -> Any:
        if override_media_path is None and ACKNOWLEDGE_PATH is not None:
            hass = _hass_from_processor(self)
            host = getattr(self, "host", self)
            intent_output = getattr(host, _INTENT_ATTR, None)
            if hass is not None:
                decision = _decision_from_output(
                    hass, intent_output, _current_options(hass)
                )
                if decision is True:
                    override_media_path = ACKNOWLEDGE_PATH
                    _LOGGER.info("Forcing acknowledge beep in text_to_speech")
        return await original(
            self, tts_input, override_media_path=override_media_path, **kwargs
        )

    return wrapped


def _patch_method(
    cls: type,
    name: str,
    factory: Callable[[_PatchedMethod], _PatchedMethod],
    originals: list[tuple[type, str, _PatchedMethod]],
) -> bool:
    original = getattr(cls, name, None)
    if original is None or not callable(original):
        return False
    setattr(cls, name, factory(original))
    originals.append((cls, name, original))
    _LOGGER.info("Wrapped %s.%s", cls.__name__, name)
    return True


@callback
def async_install_hook(hass: HomeAssistant) -> bool:
    """Wrap pipeline methods used to choose the acknowledge beep."""
    existing = hass.data.get(DOMAIN)
    if isinstance(existing, HookState) and existing.originals:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_PIPELINE_HOOK)
        _LOGGER.info(
            "Assist Ack Augment already hooked: %s",
            ", ".join(f"{cls.__name__}.{name}" for cls, name, _orig in existing.originals),
        )
        return True

    originals: list[tuple[type, str, _PatchedMethod]] = []
    classes = iter_processor_classes()
    _LOGGER.info(
        "Assist Ack Augment processor classes: %s",
        ", ".join(cls.__name__ for cls in classes) or "(none)",
    )
    for cls in classes:
        _patch_method(cls, "process_event", _make_event_wrapper, originals)
        _patch_method(cls, "recognize_intent", _make_recognize_wrapper, originals)
        _patch_method(cls, "text_to_speech", _make_tts_wrapper, originals)
        _patch_method(cls, HOOK_METHOD, _make_area_wrapper, originals)

    if not originals:
        _LOGGER.warning(
            "Could not wrap Assist pipeline methods; leaving stock same-area beeps"
        )
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_PIPELINE_HOOK,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_PIPELINE_HOOK,
        )
        return False

    hass.data[DOMAIN] = HookState(originals=originals)
    ir.async_delete_issue(hass, DOMAIN, ISSUE_PIPELINE_HOOK)
    return True


@callback
def async_uninstall_hook(hass: HomeAssistant) -> None:
    """Restore the original pipeline methods."""
    hook = hass.data.pop(DOMAIN, None)
    if not isinstance(hook, HookState):
        return
    for cls, name, original in hook.originals:
        setattr(cls, name, original)
        _LOGGER.info("Restored %s.%s", cls.__name__, name)
