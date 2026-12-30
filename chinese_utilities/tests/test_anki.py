import io
import json
import re
import unittest
from unittest import mock

import anki
from anki import Anki, AnkiError


class FakeServer:
    """Behaves like AnkiConnect for the few actions the client uses."""

    def __init__(self, notes=(), reject=()):
        self.notes, self.reject, self.actions = list(notes), set(reject), []

    def open(self, request, timeout):
        body = json.loads(request.data)
        self.actions.append(body["action"])
        self.last = body
        try:
            result, error = getattr(self, body["action"])(**body["params"]), None
        except RuntimeError as err:
            result, error = None, str(err)
        return io.BytesIO(json.dumps({"result": result, "error": error}).encode())

    def version(self):
        return 6

    def deckNames(self):
        return ["Chinese", "Test"]

    def findNotes(self, query):
        deck = re.fullmatch(r'"deck:(.*)"', query)[1]
        return [i for i, note in enumerate(self.notes) if note[0] == deck]

    def notesInfo(self, notes):
        return [{"fields": {"Front": {"value": self.notes[i][1], "order": 0},
                            "Back": {"value": self.notes[i][2], "order": 1}}} for i in notes]

    def addNotes(self, notes):
        [note] = notes
        if note["fields"]["Front"] in self.reject:
            raise RuntimeError("rejected")
        self.notes.append((note["deckName"], note["fields"]["Front"], note["fields"]["Back"]))
        return [len(self.notes)]


class AnkiTests(unittest.TestCase):
    def use(self, server):
        patch = mock.patch("anki.OPENER", server)
        patch.start()
        self.addCleanup(patch.stop)
        return server

    def test_only_reading_and_adding_is_allowed(self):
        server = self.use(FakeServer())
        for action in ("deleteNotes", "updateNoteFields", "deleteDecks", "createDeck", "sync"):
            with self.subTest(action), self.assertRaises(ValueError):
                Anki().call(action)
        self.assertEqual(server.actions, [])
        self.assertEqual(anki.ALLOWED,
                         {"version", "deckNames", "findNotes", "notesInfo", "addNotes"})

    def test_words_in_new_and_old_formats(self):
        self.use(FakeServer([("Chinese", "唠叨", "x"), ("Chinese", "What is: <b>计划</b>&nbsp;", "x"),
                             ("Test", "别的", "x")]))
        words = Anki().words("Chinese")
        self.assertEqual(words, {"唠叨", "计划"})

    def test_add_is_repeatable_and_escapes_html(self):
        server = self.use(FakeServer())
        pairs = [("a < b & c", "唠叨 [ Láodao ]"), ("唠叨", "Láodao [ a < b & c ]")]
        for _ in range(2):
            present, errors = Anki().add_missing(pairs, "Test", "flashcards-2026-12-30")
            self.assertEqual((present, errors), (set(pairs), []))
        self.assertEqual(len(server.notes), 2)
        self.assertEqual(server.notes[0][1], "a &lt; b &amp; c")

    def test_rejected_card_is_reported_and_others_continue(self):
        self.use(FakeServer(reject={"bad"}))
        present, errors = Anki().add_missing([("bad", "x"), ("good", "y")], "Test", "t")
        self.assertEqual(present, {("good", "y")})
        self.assertEqual(len(errors), 1)

    def test_missing_deck_lists_decks(self):
        self.use(FakeServer())
        with self.assertRaisesRegex(AnkiError, "Chinese, Test"):
            Anki().require_deck("Chnese")

    def test_key_is_sent_when_set(self):
        server = self.use(FakeServer())
        with mock.patch.dict("os.environ", {"ANKICONNECT_KEY": "k"}):
            Anki().call("version")
        self.assertEqual(server.last["key"], "k")

    def test_connect_opens_anki_then_gives_up_clearly(self):
        offline = mock.Mock()
        offline.open.side_effect = ConnectionRefusedError("refused")
        self.use(offline)
        with mock.patch("anki.subprocess.run") as run, \
                self.assertRaisesRegex(AnkiError, "without --anki"):
            Anki().connect(wait_seconds=0)
        run.assert_called_once_with(["open", "-a", "Anki"], capture_output=True)
