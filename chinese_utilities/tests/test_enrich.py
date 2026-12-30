import json
import subprocess
import unittest
from unittest import mock

import enrich
from lesson import UserError

ITEM = {
    "source_line": "迷上 mi2shang4 fall in love", "character": "迷上", "pinyin": "míshàng",
    "meaning": "to get hooked on", "part_of_speech": "verb", "context": "a hobby; show or person",
    "notes": [{"type": "meaning", "original": "fall in love", "explanation": "That is 爱上"}],
}


def response(*items, **extra):
    return json.dumps({"is_error": False, "structured_output": {"entries": list(items)}, **extra})


class EnrichTests(unittest.TestCase):
    def test_entry_text_matches_existing_cards(self):
        [entry] = enrich.parse_response(response(ITEM))
        self.assertEqual(entry.pinyin, "Míshàng")
        self.assertEqual(entry.meaning, "to get hooked on {verb - context: a hobby; show or person}")
        self.assertEqual(entry.notes[0].explanation, "That is 爱上")

    def test_bad_responses_are_user_errors(self):
        for stdout in ("", "not json", "[]", json.dumps({"is_error": False}), response(),
                       json.dumps({"is_error": True, "result": "Please run /login"})):
            with self.subTest(stdout), self.assertRaises(UserError):
                enrich.parse_response(stdout)

    def test_error_text_is_shown(self):
        with self.assertRaisesRegex(UserError, "Please run /login"):
            enrich.parse_response(json.dumps({"is_error": True, "result": "Please run /login"}))

    def test_call_sends_lines_and_hides_api_key(self):
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "secret"}), \
                mock.patch("enrich.subprocess.run") as run:
            run.return_value = mock.Mock(stdout=response(ITEM), stderr="")
            enrich.enrich(["迷上 mi2shang4", "饭店"])
        self.assertTrue(run.call_args.kwargs["input"].endswith("迷上 mi2shang4\n饭店\n"))
        self.assertNotIn("ANTHROPIC_API_KEY", run.call_args.kwargs["env"])

    def test_missing_program_and_timeout(self):
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("claude", 600)):
            with mock.patch("enrich.subprocess.run", side_effect=error), self.assertRaises(UserError):
                enrich.enrich(["饭店"])
