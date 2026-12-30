"""Ask Claude Code to turn lesson lines into structured entries."""
import json
import os
import subprocess
from pathlib import Path

from lesson import Entry, Note, UserError

PROMPT_FILE = Path(__file__).with_name("prompt.txt")
TIMEOUT_SECONDS = 600


def _object(**properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


TEXT = {"type": "string"}
NOTE_TYPES = ["pinyin", "meaning", "naturalness", "split"]
SCHEMA = _object(entries={"type": "array", "items": _object(
    source_line=TEXT, character=TEXT, pinyin=TEXT, meaning=TEXT,
    part_of_speech=TEXT, context=TEXT,
    notes={"type": "array", "items": _object(
        type={"type": "string", "enum": NOTE_TYPES}, original=TEXT, explanation=TEXT)},
)})
COMMAND = ["claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence",
           "--model", "opus", "--output-format", "json",
           "--json-schema", json.dumps(SCHEMA)]


def enrich(lines):
    prompt = PROMPT_FILE.read_text(encoding="utf-8") + "\n".join(lines) + "\n"
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    try:
        done = subprocess.run(COMMAND, input=prompt, capture_output=True, encoding="utf-8",
                              env=env, timeout=TIMEOUT_SECONDS)
    except FileNotFoundError as err:
        raise UserError("Claude Code was not found. Check that `claude` runs in this terminal.") from err
    except subprocess.TimeoutExpired as err:
        raise UserError("Claude did not answer within 10 minutes. Nothing was changed.") from err
    return parse_response(done.stdout, done.stderr)


def parse_response(stdout, stderr=""):
    try:
        response = json.loads(stdout)
        if response["is_error"]:
            raise UserError(f"Claude returned an error: {response.get('result')}")
        entries = [_entry(item) for item in response["structured_output"]["entries"]]
    except (ValueError, KeyError, TypeError) as err:
        detail = (stderr or stdout).strip()[:500]
        raise UserError(f"Claude returned an unexpected answer. Nothing was changed.\n{detail}") from err
    if not entries:
        raise UserError("Claude returned no words. Nothing was changed.")
    return entries


def _entry(item):
    text = {k: " ".join(v.split()) for k, v in item.items() if isinstance(v, str)}
    details = " - context: ".join(x for x in (text["part_of_speech"], text["context"]) if x)
    meaning = text["meaning"]
    if meaning and details:
        meaning = f"{meaning} {{{details}}}"
    pinyin = text["pinyin"][:1].upper() + text["pinyin"][1:]
    return Entry(text["source_line"], text["character"], pinyin, meaning,
                 [Note(**note) for note in item["notes"]])
