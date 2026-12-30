"""Read a lesson word list and check Claude's entries against it."""
import os
import re
import subprocess
import unicodedata
from dataclasses import dataclass, field

HAN = re.compile(r"[\u3400-\u9fff]")
NUMBERED = re.compile(r"((?:u:|[a-zü])+)([0-5])", re.I)
TONE_MARKS = {"1": "\u0304", "2": "\u0301", "3": "\u030c", "4": "\u0300"}


class UserError(Exception):
    """A problem to show as a plain message, without a traceback."""


@dataclass
class Note:
    type: str
    original: str
    explanation: str


@dataclass
class Entry:
    source_line: str
    character: str
    pinyin: str
    meaning: str  # full card text, including {part of speech - context: ...}
    notes: list[Note] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    decision: str = "pending"  # pending, accepted, skipped or done


def key(text):
    """Form used to compare words and lines: no spaces, case or width differences."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()


def read_lesson(path=None):
    if path is None:
        env = {**os.environ, "LC_ALL": "en_US.UTF-8"}
        raw = subprocess.run(["pbpaste"], capture_output=True, check=True, env=env).stdout
        return raw.decode("utf-8", errors="replace")
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as err:
        raise UserError(f"Cannot read {path}: {err}") from err


def split_lines(text):
    """Return (lines with Chinese text, other non-blank lines), without repeats."""
    tidy = (" ".join(line.split()) for line in unicodedata.normalize("NFC", text).splitlines())
    lines = [line for line in dict.fromkeys(tidy) if line]
    return ([x for x in lines if HAN.search(x)], [x for x in lines if not HAN.search(x)])


def mark_syllable(syllable, tone):
    s = syllable.lower().replace("u:", "ü").replace("v", "ü")
    vowels = [i for i, c in enumerate(s) if c in "aeiouü"]
    if tone not in TONE_MARKS or not vowels:
        return s
    at = next((s.index(v) for v in ("a", "e", "ou") if v in s), vowels[-1])
    return unicodedata.normalize("NFC", s[: at + 1] + TONE_MARKS[tone] + s[at + 1 :])


def line_pinyin(line):
    """Convert a line's numbered pinyin to tone marks: 'yu4qi2' -> 'yùqí'."""
    return "".join(mark_syllable(s, t) for s, t in NUMBERED.findall(line))


def plain_pinyin(pinyin):
    text = pinyin.lower().replace("ɑ", "a").replace("ɡ", "g")  # look-alike letters
    text = unicodedata.normalize("NFC", text)
    return "".join(c for c in text if c.isalpha())


def check_entries(lines, entries):
    """Flag problems. Return (entries without repeats, missing lines, repeated words)."""
    by_key = {key(line): line for line in lines}
    groups = {}
    for entry in entries:
        line = by_key.get(key(entry.source_line))
        if line is None:
            entry.flags.append("not matched to a lesson line")
        else:
            entry.source_line = line
            groups.setdefault(line, []).append(entry)
        for name in ("character", "pinyin", "meaning"):
            if not getattr(entry, name).strip():
                entry.flags.append(f"{name} is empty")

    for line, group in groups.items():
        expected = line_pinyin(line)
        actual = "".join(plain_pinyin(e.pinyin) for e in group)
        noted = any(n.type == "pinyin" for e in group for n in e.notes)
        if expected not in actual and not noted:
            for entry in group:
                entry.flags.append(f"pinyin differs from the lesson ({expected})")

    # A split part never counts as a repeat of a word on its own line: the split may be rejected.
    parts = {id(e) for group in groups.values() if len({key(e.character) for e in group}) > 1
             for e in group}
    kept, repeated, seen = [], [], set()
    for entry in entries:
        word = key(entry.character), entry.source_line if id(entry) in parts else None
        if word[0] and word in seen:
            repeated.append(entry.character)
            continue
        seen.add(word)
        kept.append(entry)
    return kept, [line for line in lines if line not in groups], repeated
