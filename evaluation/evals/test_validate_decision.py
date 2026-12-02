import json
import sys
import unittest
from pathlib import Path
from typing import Any

EVALS_DIR = Path(__file__).resolve().parent
if str(EVALS_DIR) not in sys.path:
    sys.path.insert(0, str(EVALS_DIR))

from run_openrouter_models import (  # noqa: E402
    DEFAULT_PROVIDER,
    RESPONSE_SCHEMA,
    flatten_record,
    make_log_record,
    response_details,
    validate_decision,
)


def make_api_response(content: str, *, response_id: str = "chatcmpl-test") -> dict[str, Any]:
    return {
        "id": response_id,
        "choices": [
            {
                "finish_reason": "stop",
                "message": {"content": content},
            }
        ],
        "usage": {
            "prompt_tokens": 120,
            "prompt_tokens_details": {"cached_tokens": 20, "cache_write_tokens": 0},
            "completion_tokens": 15,
            "completion_tokens_details": {"reasoning_tokens": 0},
            "total_tokens": 135,
        },
    }


def make_sample_row(expected_category: str = "1", expected_rewrite: str = "") -> dict[str, str]:
    return {
        "id": "row-001",
        "campaign_prompt": "How was the workshop?",
        "text": "The workshop was clear and useful.",
        "category": expected_category,
        "rewrite": expected_rewrite,
    }


class ResponseSchemaTest(unittest.TestCase):
    def test_schema_matches_production_nullable_rewrite_contract(self) -> None:
        self.assertEqual(RESPONSE_SCHEMA["type"], "object")
        self.assertEqual(RESPONSE_SCHEMA["required"], ["category", "rewrite"])
        self.assertFalse(RESPONSE_SCHEMA["additionalProperties"])
        self.assertEqual(
            RESPONSE_SCHEMA["properties"]["category"],
            {"type": "integer", "enum": [1, 2, 3, 4]},
        )
        self.assertEqual(
            RESPONSE_SCHEMA["properties"]["rewrite"],
            {"type": ["string", "null"]},
        )
        self.assertNotIn("minLength", RESPONSE_SCHEMA["properties"]["rewrite"])


class ValidateDecisionTest(unittest.TestCase):
    def test_valid_non_rewrite_categories_with_null(self) -> None:
        for category in (1, 3, 4):
            with self.subTest(category=category):
                decision = {"category": category, "rewrite": None}
                self.assertEqual(validate_decision(decision), decision)

    def test_invalid_non_rewrite_categories_reject_non_null_rewrite(self) -> None:
        bad_rewrites: list[Any] = ["", "   ", "Some rewrite.", "null", False, 0, []]
        for category in (1, 3, 4):
            for rewrite in bad_rewrites:
                with self.subTest(category=category, rewrite=rewrite):
                    with self.assertRaises(ValueError):
                        validate_decision({"category": category, "rewrite": rewrite})

    def test_valid_category_2_with_nonempty_string(self) -> None:
        for rewrite in ("The font was too small to read.", "  Clearer critique.  "):
            with self.subTest(rewrite=rewrite):
                decision = {"category": 2, "rewrite": rewrite}
                self.assertEqual(validate_decision(decision), decision)

    def test_invalid_category_2_rejects_null_empty_whitespace_and_non_string(self) -> None:
        bad_rewrites: list[Any] = [None, "", "   ", "\t\n ", 123, True, False, ["rewrite"], {}]
        for rewrite in bad_rewrites:
            with self.subTest(rewrite=rewrite):
                with self.assertRaises(ValueError):
                    validate_decision({"category": 2, "rewrite": rewrite})

    def test_missing_extra_keys_and_non_dict_inputs(self) -> None:
        bad_decisions: list[Any] = [
            None,
            [],
            '{"category": 1, "rewrite": null}',
            {},
            {"category": 1},
            {"rewrite": None},
            {"category": 1, "rewrite": None, "extra": "unexpected"},
            {"category": 2, "rewrite": "Clean critique.", "extra": 1},
        ]
        for decision in bad_decisions:
            with self.subTest(decision=decision):
                with self.assertRaises(ValueError):
                    validate_decision(decision)

    def test_invalid_category_types_and_out_of_range_ints(self) -> None:
        bad_categories: list[Any] = [True, False, 1.0, 2.0, "1", "2", None, 0, -1, 5, 99]
        for category in bad_categories:
            rewrite = "Clean critique." if category == 2.0 else None
            with self.subTest(category=category, rewrite=rewrite):
                with self.assertRaises(ValueError):
                    validate_decision({"category": category, "rewrite": rewrite})


class ResponseDetailsTest(unittest.TestCase):
    def test_valid_responses_for_all_categories(self) -> None:
        cases = [
            (1, None),
            (2, "The font size was hard to read."),
            (3, None),
            (4, None),
        ]
        for category, rewrite in cases:
            with self.subTest(category=category):
                content = json.dumps({"category": category, "rewrite": rewrite})
                details = response_details(make_api_response(content), DEFAULT_PROVIDER)
                self.assertTrue(details["json_valid"])
                self.assertTrue(details["valid"])
                self.assertEqual(details["error"], "")
                self.assertEqual(
                    details["parsed_output"],
                    {"category": category, "rewrite": rewrite},
                )

    def test_invalid_decisions_mark_json_valid_true_and_valid_false(self) -> None:
        invalid_payloads: list[dict[str, Any]] = [
            {"category": 1, "rewrite": ""},
            {"category": 3, "rewrite": "unexpected"},
            {"category": 4, "rewrite": "   "},
            {"category": 2, "rewrite": None},
            {"category": 2, "rewrite": ""},
            {"category": 2, "rewrite": "   "},
            {"category": 2, "rewrite": 42},
            {"category": True, "rewrite": None},
            {"category": 1.0, "rewrite": None},
            {"category": 5, "rewrite": None},
            {"category": 1},
            {"category": 1, "rewrite": None, "extra": True},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                details = response_details(
                    make_api_response(json.dumps(payload)), DEFAULT_PROVIDER
                )
                self.assertTrue(details["json_valid"])
                self.assertFalse(details["valid"])
                self.assertTrue(details["error"].startswith("ValueError:"))
                self.assertEqual(details["parsed_output"], payload)

    def test_non_json_and_empty_content(self) -> None:
        malformed = response_details(make_api_response("{not valid json"), DEFAULT_PROVIDER)
        self.assertFalse(malformed["json_valid"])
        self.assertFalse(malformed["valid"])
        self.assertIsNone(malformed["parsed_output"])
        self.assertIn("response is not JSON", malformed["error"])

        empty = response_details(make_api_response("   "), DEFAULT_PROVIDER)
        self.assertFalse(empty["json_valid"])
        self.assertFalse(empty["valid"])
        self.assertEqual(empty["error"], "empty response content")

    def test_provider_error_and_missing_choices_raise(self) -> None:
        with self.assertRaises(ValueError):
            response_details({"error": {"code": 500, "message": "boom"}}, DEFAULT_PROVIDER)
        with self.assertRaises(ValueError):
            response_details({"choices": []}, DEFAULT_PROVIDER)


class FlattenRecordTest(unittest.TestCase):
    def test_flatten_valid_non_rewrite_record_with_null_rewrite(self) -> None:
        for category in (1, 3, 4):
            with self.subTest(category=category):
                details = response_details(
                    make_api_response(json.dumps({"category": category, "rewrite": None})),
                    DEFAULT_PROVIDER,
                )
                record = make_log_record(
                    1,
                    make_sample_row(expected_category=str(category)),
                    {**details, "attempts": 1, "latency_ms": 250},
                    DEFAULT_PROVIDER,
                )
                flat = flatten_record(record)
                self.assertEqual(flat["id"], "row-001")
                self.assertEqual(flat["expected_category"], category)
                self.assertEqual(flat["category"], category)
                self.assertIsNone(flat["rewrite"])
                self.assertTrue(flat["json_valid"])
                self.assertTrue(flat["valid"])
                self.assertEqual(flat["error"], "")
                self.assertEqual(flat["total_tokens"], 135)

    def test_flatten_valid_category_2_record(self) -> None:
        rewrite = "The slides could use larger text."
        details = response_details(
            make_api_response(json.dumps({"category": 2, "rewrite": rewrite})),
            DEFAULT_PROVIDER,
        )
        record = make_log_record(
            1,
            make_sample_row(expected_category="2", expected_rewrite=rewrite),
            {**details, "attempts": 1, "latency_ms": 300},
            DEFAULT_PROVIDER,
        )
        flat = flatten_record(record)
        self.assertEqual(flat["category"], 2)
        self.assertEqual(flat["rewrite"], rewrite)
        self.assertTrue(flat["json_valid"])
        self.assertTrue(flat["valid"])
        self.assertEqual(flat["error"], "")

    def test_flatten_invalid_decision_preserves_parsed_fields_and_error(self) -> None:
        cases = [
            {"category": 1, "rewrite": ""},
            {"category": 2, "rewrite": None},
            {"category": 2, "rewrite": "   "},
            {"category": True, "rewrite": None},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                details = response_details(
                    make_api_response(json.dumps(payload)), DEFAULT_PROVIDER
                )
                record = make_log_record(
                    1,
                    make_sample_row(),
                    {**details, "attempts": 1, "latency_ms": 180},
                    DEFAULT_PROVIDER,
                )
                flat = flatten_record(record)
                self.assertEqual(flat["category"], payload["category"])
                self.assertEqual(flat["rewrite"], payload["rewrite"])
                self.assertTrue(flat["json_valid"])
                self.assertFalse(flat["valid"])
                self.assertTrue(flat["error"].startswith("ValueError:"))

    def test_flatten_malformed_json_and_non_dict_json(self) -> None:
        for raw, expected_json_valid in (("{bad", False), ('["not", "a", "dict"]', True)):
            with self.subTest(raw=raw):
                details = response_details(make_api_response(raw), DEFAULT_PROVIDER)
                record = make_log_record(
                    1,
                    make_sample_row(),
                    {**details, "attempts": 1, "latency_ms": 100},
                    DEFAULT_PROVIDER,
                )
                flat = flatten_record(record)
                self.assertIsNone(flat["category"])
                self.assertIsNone(flat["rewrite"])
                self.assertEqual(flat["json_valid"], expected_json_valid)
                self.assertFalse(flat["valid"])
                self.assertNotEqual(flat["error"], "")


if __name__ == "__main__":
    unittest.main()
