"""Unit tests for Assist Ack Augment decision logic."""

from __future__ import annotations

import unittest

from custom_components.assist_ack_augment.acknowledge import (
    AcknowledgeOptions,
    MatchedTarget,
    collect_entity_ids,
    custom_acknowledge_decision,
    parse_intent_output,
    target_matches_filter,
)
from custom_components.assist_ack_augment.const import (
    ACTION_DONE,
    CONF_AREAS,
    CONF_DOMAINS,
    CONF_ENTITIES,
    CONF_MODE,
    MODE_ALWAYS,
    MODE_FILTER,
    MODE_SAME_AREA,
)

LIGHT = MatchedTarget(entity_id="light.kitchen", domain="light", area_id="kitchen")
SWITCH = MatchedTarget(entity_id="switch.fan", domain="switch", area_id="kitchen")
LOCK = MatchedTarget(entity_id="lock.front_door", domain="lock", area_id="entry")
ORPHAN = MatchedTarget(entity_id="light.unassigned", domain="light", area_id=None)


class AcknowledgeDecisionTest(unittest.TestCase):
    """Decision cases from the Assist Ack Augment plan."""

    def test_same_area_defers_to_home_assistant(self) -> None:
        options = AcknowledgeOptions(mode=MODE_SAME_AREA)
        self.assertIsNone(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT],
                options=options,
            )
        )

    def test_always_beeps_on_successful_action(self) -> None:
        options = AcknowledgeOptions(mode=MODE_ALWAYS)
        self.assertTrue(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT, LOCK],
                options=options,
            )
        )

    def test_always_speaks_when_not_action_done(self) -> None:
        options = AcknowledgeOptions(mode=MODE_ALWAYS)
        self.assertFalse(
            custom_acknowledge_decision(
                response_type="query_answer",
                targets=[LIGHT],
                options=options,
            )
        )

    def test_always_speaks_without_targets(self) -> None:
        options = AcknowledgeOptions(mode=MODE_ALWAYS)
        self.assertFalse(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[],
                options=options,
            )
        )

    def test_filter_domain_all_match(self) -> None:
        options = AcknowledgeOptions(
            mode=MODE_FILTER, domains=frozenset({"light", "switch"})
        )
        self.assertTrue(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT, SWITCH],
                options=options,
            )
        )

    def test_filter_mixed_targets_speaks(self) -> None:
        options = AcknowledgeOptions(mode=MODE_FILTER, domains=frozenset({"light"}))
        self.assertFalse(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT, LOCK],
                options=options,
            )
        )

    def test_filter_area_all_match(self) -> None:
        options = AcknowledgeOptions(mode=MODE_FILTER, areas=frozenset({"kitchen"}))
        self.assertTrue(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT, SWITCH],
                options=options,
            )
        )

    def test_filter_entity_match(self) -> None:
        options = AcknowledgeOptions(
            mode=MODE_FILTER, entities=frozenset({"lock.front_door"})
        )
        self.assertTrue(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LOCK],
                options=options,
            )
        )

    def test_filter_union_of_domain_area_and_entity(self) -> None:
        options = AcknowledgeOptions(
            mode=MODE_FILTER,
            domains=frozenset({"light"}),
            areas=frozenset({"kitchen"}),
            entities=frozenset({"lock.front_door"}),
        )
        self.assertTrue(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT, SWITCH, LOCK],
                options=options,
            )
        )

    def test_filter_empty_allowlist_does_not_beep(self) -> None:
        options = AcknowledgeOptions(mode=MODE_FILTER)
        self.assertFalse(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT],
                options=options,
            )
        )

    def test_filter_entity_without_area_does_not_match_area_list(self) -> None:
        options = AcknowledgeOptions(mode=MODE_FILTER, areas=frozenset({"kitchen"}))
        self.assertFalse(target_matches_filter(ORPHAN, options))
        self.assertFalse(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[ORPHAN],
                options=options,
            )
        )

    def test_unknown_mode_defers(self) -> None:
        options = AcknowledgeOptions(mode="nope")
        self.assertIsNone(
            custom_acknowledge_decision(
                response_type=ACTION_DONE,
                targets=[LIGHT],
                options=options,
            )
        )

    def test_options_from_mapping_defaults_to_same_area(self) -> None:
        options = AcknowledgeOptions.from_mapping({})
        self.assertEqual(options.mode, MODE_SAME_AREA)
        self.assertEqual(options.domains, frozenset())
        self.assertEqual(options.areas, frozenset())
        self.assertEqual(options.entities, frozenset())

    def test_options_from_mapping_reads_lists(self) -> None:
        options = AcknowledgeOptions.from_mapping(
            {
                CONF_MODE: MODE_FILTER,
                CONF_DOMAINS: ["light", "switch"],
                CONF_AREAS: ["kitchen"],
                CONF_ENTITIES: ["lock.front_door"],
            }
        )
        self.assertEqual(options.mode, MODE_FILTER)
        self.assertEqual(options.domains, frozenset({"light", "switch"}))
        self.assertEqual(options.areas, frozenset({"kitchen"}))
        self.assertEqual(options.entities, frozenset({"lock.front_door"}))

    def test_collect_entity_ids_prefers_matched_states(self) -> None:
        self.assertEqual(
            collect_entity_ids(
                matched_entity_ids=["light.kitchen"],
                success_ids=["light.other"],
            ),
            ["light.kitchen"],
        )

    def test_collect_entity_ids_falls_back_to_success_entity_ids(self) -> None:
        self.assertEqual(
            collect_entity_ids(
                matched_entity_ids=[""],
                success_ids=["kitchen", "light.bedroom_ceiling"],
            ),
            ["light.bedroom_ceiling"],
        )

    def test_parse_intent_output_from_pipeline_debug(self) -> None:
        response_type, entity_ids = parse_intent_output(
            {
                "response": {
                    "speech": {"plain": {"speech": "Turned on the light"}},
                    "response_type": "action_done",
                    "data": {
                        "success": [
                            {
                                "name": "Bedroom Ceiling",
                                "type": "entity",
                                "id": "light.bedroom_ceiling",
                            }
                        ],
                        "failed": [],
                    },
                }
            }
        )
        self.assertEqual(response_type, ACTION_DONE)
        self.assertEqual(entity_ids, ["light.bedroom_ceiling"])
        options = AcknowledgeOptions(mode=MODE_FILTER, domains=frozenset({"light"}))
        targets = [
            MatchedTarget(entity_id=entity_id, domain=entity_id.split(".", 1)[0])
            for entity_id in entity_ids
        ]
        self.assertTrue(
            custom_acknowledge_decision(
                response_type=response_type,
                targets=targets,
                options=options,
            )
        )


if __name__ == "__main__":
    unittest.main()
