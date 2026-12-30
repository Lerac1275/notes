"""A deliberately small AnkiConnect client. It can read notes and add notes, nothing else."""
import html
import json
import os
import re
import subprocess
import time
import unicodedata
import urllib.request

from lesson import UserError, key

URL = "http://127.0.0.1:8765"
ALLOWED = frozenset({"version", "deckNames", "findNotes", "notesInfo", "addNotes"})
OLD_FRONT = re.compile(r"^What is:\s*")
# Ignore any system proxy: the add-on is on this Mac.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class AnkiError(UserError):
    pass


def _tidy(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def _field_text(value):
    return _tidy(html.unescape(re.sub(r"<[^>]+>", " ", value)))


class Anki:
    def call(self, action, **params):
        if action not in ALLOWED:
            raise ValueError(f"AnkiConnect action not allowed: {action}")
        body = {"action": action, "version": 6, "params": params}
        if os.environ.get("ANKICONNECT_KEY"):
            body["key"] = os.environ["ANKICONNECT_KEY"]
        request = urllib.request.Request(URL, json.dumps(body).encode("utf-8"),
                                         {"Content-Type": "application/json"})
        try:
            with OPENER.open(request, timeout=30) as response:
                answer = json.load(response)
            error, result = answer["error"], answer["result"]
        except (OSError, ValueError, KeyError, TypeError) as err:
            raise AnkiError(f"Cannot reach AnkiConnect: {err}") from err
        if error:
            raise AnkiError(f"Anki refused {action}: {error}")
        return result

    def connect(self, wait_seconds=30):
        try:
            return self.call("version")
        except AnkiError:
            subprocess.run(["open", "-a", "Anki"], capture_output=True)
        deadline = time.monotonic() + wait_seconds
        while True:
            try:
                return self.call("version")
            except AnkiError as err:
                if time.monotonic() >= deadline:
                    raise AnkiError(f"{err}\nCheck that Anki is open and AnkiConnect is installed, "
                                    "or run again without --anki.") from err
            time.sleep(1)

    def require_deck(self, deck):
        decks = self.call("deckNames")
        if deck not in decks:
            raise AnkiError(f"Anki has no deck named {deck}. Decks: {', '.join(sorted(decks))}")

    def pairs(self, deck):
        """Every note in the deck as plain-text (first field, second field)."""
        ids = self.call("findNotes", query=f'"deck:{deck}"')
        found = set()
        for start in range(0, len(ids), 500):
            for note in self.call("notesInfo", notes=ids[start:start + 500]):
                fields = sorted(note.get("fields", {}).values(), key=lambda f: f["order"])
                if len(fields) >= 2:
                    found.add((_field_text(fields[0]["value"]), _field_text(fields[1]["value"])))
        return found

    def words(self, deck):
        return {key(OLD_FRONT.sub("", front)) for front, _ in self.pairs(deck)}

    def present(self, pairs, deck):
        """Which of these exact cards are in the deck."""
        existing = self.pairs(deck)
        return {p for p in pairs if (_tidy(p[0]), _tidy(p[1])) in existing}

    def add_missing(self, pairs, deck, tag):
        """Add the pairs not yet in the deck. Return (pairs now in the deck, errors)."""
        existing, errors = self.present(pairs, deck), []
        for front, back in pairs:
            if (front, back) in existing:
                continue
            note = {"deckName": deck, "modelName": "Basic", "tags": [tag],
                    "fields": {"Front": html.escape(front, quote=False),
                               "Back": html.escape(back, quote=False)},
                    "options": {"allowDuplicate": True}}
            try:
                self.call("addNotes", notes=[note])
            except AnkiError as err:
                errors.append(f"{front}: {err}")
        return self.present(pairs, deck), errors
