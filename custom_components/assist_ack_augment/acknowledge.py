"""Decide whether a local Assist action should play the acknowledge beep."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .const import (
    ACTION_DONE,
    CONF_AREAS,
    CONF_DOMAINS,
    CONF_ENTITIES,
    CONF_MODE,
    DEFAULT_OPTIONS,
    MODE_ALWAYS,
    MODE_FILTER,
    MODE_SAME_AREA,
)


@dataclass(frozen=True, slots=True)
class MatchedTarget:
    """One entity the built-in conversation agent acted on."""

    entity_id: str
    domain: str
    area_id: str | None = None


@dataclass(frozen=True, slots=True)
class AcknowledgeOptions:
    """User-facing acknowledge settings."""

    mode: str = MODE_SAME_AREA
    domains: frozenset[str] = frozenset()
    areas: frozenset[str] = frozenset()
    entities: frozenset[str] = frozenset()

    @classmethod
    def from_mapping(cls, options: Mapping[str, Any] | None) -> AcknowledgeOptions:
        """Build options from a config entry options dict."""
        data = {**DEFAULT_OPTIONS, **(options or {})}
        return cls(
            mode=str(data.get(CONF_MODE, MODE_SAME_AREA)),
            domains=_as_frozenset(data.get(CONF_DOMAINS)),
            areas=_as_frozenset(data.get(CONF_AREAS)),
            entities=_as_frozenset(data.get(CONF_ENTITIES)),
        )


def _as_frozenset(value: Any) -> frozenset[str]:
    if not value:
        return frozenset()
    return frozenset(str(item) for item in value)


def parse_intent_output(
    intent_output: Mapping[str, Any] | None,
) -> tuple[str, list[str]]:
    """Extract response_type and entity ids from a pipeline intent_output dict."""
    if not intent_output:
        return "", []
    response = intent_output.get("response") or {}
    if not isinstance(response, Mapping):
        return "", []
    response_type = str(response.get("response_type") or "")
    data = response.get("data") or {}
    if not isinstance(data, Mapping):
        return response_type, []
    entity_ids: list[str] = []
    for item in data.get("success") or []:
        if not isinstance(item, Mapping):
            continue
        entity_id = item.get("id")
        if entity_id and "." in str(entity_id):
            entity_ids.append(str(entity_id))
    return response_type, entity_ids


def collect_entity_ids(
    *,
    matched_entity_ids: Sequence[str],
    success_ids: Sequence[str],
) -> list[str]:
    """Prefer matched states; fall back to intent success target ids."""
    ids = [entity_id for entity_id in matched_entity_ids if entity_id]
    if ids:
        return ids
    return [
        str(entity_id)
        for entity_id in success_ids
        if entity_id and "." in str(entity_id)
    ]


def target_matches_filter(
    target: MatchedTarget, options: AcknowledgeOptions
) -> bool:
    """Return True if this target is in the domain, area, or entity allowlist."""
    if target.domain in options.domains:
        return True
    if target.entity_id in options.entities:
        return True
    return bool(target.area_id and target.area_id in options.areas)


def custom_acknowledge_decision(
    *,
    response_type: str,
    targets: Sequence[MatchedTarget],
    options: AcknowledgeOptions,
) -> bool | None:
    """Decide whether to beep, or defer to Home Assistant's same-area logic.

    Returns:
        True: play the acknowledge beep.
        False: speak the full TTS response.
        None: call the original same-area method.
    """
    if options.mode == MODE_SAME_AREA:
        return None

    if response_type != ACTION_DONE or not targets:
        return False

    if options.mode == MODE_ALWAYS:
        return True

    if options.mode == MODE_FILTER:
        return all(target_matches_filter(target, options) for target in targets)

    return None
