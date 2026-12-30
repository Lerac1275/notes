import contextlib
import io
import os
import pty
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import flashcards
from anki import AnkiError
from lesson import Entry, Note
from store import Store

HEADER = "Character,Pinyin,Meaning,Remarks,date_added\n机场,Jīchǎng,airport,,\n"
SPLIT = "离 机场 ji1chang3 airport"


def clean(word="饭店", pinyin="Fàndiàn", meaning="restaurant {noun}"):
    return Entry(word, word, pinyin, meaning)


def noted():
    return Entry("迷上 fall in love", "迷上", "Míshàng", "hooked {verb}",
                 [Note("meaning", "fall in love", "That is 爱上")])


def split():
    return [Entry(SPLIT, "离", "Lí", "away from", [Note("split", SPLIT, "Two words")]),
            Entry(SPLIT, "机场", "Jīchǎng", "airport")]


class FakeAnki:
    """Remembers cards between runs, like a real deck."""

    def __init__(self, reject=(), old_words=()):
        self.cards, self.reject, self.old_words = {}, set(reject), set(old_words)

    def connect(self):
        pass

    def require_deck(self, deck):
        if deck not in ("Chinese", "Test"):
            raise AnkiError(f"no deck {deck}")

    def words(self, deck):
        cards = {front for front, _ in self.cards.get(deck, [])}
        return cards | (self.old_words if deck == "Chinese" else set())

    def present(self, pairs, deck):
        return {p for p in pairs if p in self.cards.get(deck, [])}

    def add_missing(self, pairs, deck, tag):
        cards = self.cards.setdefault(deck, [])
        cards += [p for p in pairs if p not in cards and p[0] not in self.reject]
        return {p for p in pairs if p in cards}, []


class EditTests(unittest.TestCase):
    def test_current_text_can_be_changed_in_place(self):
        script = "import flashcards; print('got', flashcards.ask('Meaning', 'hotel {noun}'))"
        pid, terminal = pty.fork()
        if pid == 0:
            os.chdir(Path(flashcards.__file__).parent)
            os.environ["TERM"] = "xterm"
            os.execv(sys.executable, [sys.executable, "-c", script])
        output, typed = b"", False
        with contextlib.suppress(OSError):  # can be raised when the child exits
            while data := os.read(terminal, 1024):
                output += data
                if not typed and b"hotel {noun}" in output:
                    os.write(terminal, b"\x01big \n")  # Ctrl-A moves to the start of the line
                    typed = True
        os.close(terminal)
        os.waitpid(pid, 0)
        self.assertIn("got big hotel {noun}", output.decode())


class CommandTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.store = Store(self.folder)
        self.store.master.write_text(HEADER, encoding="utf-8")
        self.anki = FakeAnki()

    def run_command(self, answers, entries=None, args=(), text=None):
        """Run with scripted answers. entries=None means Claude must not be called."""
        if text is None and entries is not None:
            text = "\n".join(dict.fromkeys(e.source_line for e in entries))
        claude = mock.Mock(return_value=entries)
        if entries is None:
            claude.side_effect = AssertionError("Claude was called")
        output = io.StringIO()
        with mock.patch("builtins.input", side_effect=list(answers)) as asked, \
                mock.patch("flashcards.enrich", claude), \
                mock.patch("flashcards.lesson.read_lesson", return_value=text), \
                mock.patch("flashcards.Anki", return_value=self.anki), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = flashcards.main(list(args), self.folder)
        self.assertEqual(asked.call_count, len(answers), output.getvalue())
        return code, output.getvalue()

    def master(self):
        return self.store.master.read_text(encoding="utf-8")

    def test_csv_run(self):
        code, _ = self.run_command(["y", "a", "a", "y"], [noted(), clean()])
        self.assertEqual(code, 0)
        self.assertIn("迷上,Míshàng,hooked {verb},That is 爱上,", self.master())
        self.assertIn("饭店,Fàndiàn", self.master())
        self.assertIn("#deck:Chinese", self.store.csv_out.read_text(encoding="utf-8"))
        self.assertIsNone(self.store.load())

    def test_master_waits_for_csv_import(self):
        self.run_command(["y", "a", ""], [clean()])
        self.assertEqual(self.master(), HEADER)
        self.run_command(["r", "y"])
        self.assertIn("饭店", self.master())

    def test_quit_keeps_decisions(self):
        second = Entry("热爱 love", "热爱", "Rè'ài", "passion", [Note("meaning", "love", "x")])
        self.run_command(["y", "s", "q"], [noted(), second])
        self.run_command(["r", "a", "y"])
        self.assertNotIn("迷上", self.master())
        self.assertIn("热爱", self.master())

    def test_end_of_input_is_a_quit(self):
        with mock.patch("builtins.input", side_effect=EOFError), \
                mock.patch("flashcards.lesson.read_lesson", return_value="饭店"), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(flashcards.main([], self.folder), 0)

    def test_split_adds_only_the_new_word(self):
        _, output = self.run_command(["y", "a", "y"], split())
        self.assertIn("(already known)", output)
        self.assertIn("\n离,Lí,away from,Two words,", self.master())
        self.assertEqual(self.master().count("机场"), 1)

    def test_split_kept_as_one_card(self):
        self.run_command(["y", "o", "", "Lí jīchǎng", "from the airport", "y"], split())
        self.assertIn("\n离机场,Lí jīchǎng,from the airport,,", self.master())

    def test_word_in_a_rejected_split_and_on_its_own_line_is_kept(self):
        for answers in (["y", "s", "a", "y"], ["y", "o", "", "", "", "a", "y"]):
            with self.subTest(answers):
                self.store.master.write_text(HEADER, encoding="utf-8")
                entries = [Entry("离 学校", "离", "Lí", "away from"),
                           Entry("离 学校", "学校", "Xuéxiào", "school"),
                           clean("学校", "Xuéxiào", "school")]
                self.run_command(answers, entries)
                self.assertIn("\n学校,Xuéxiào,school,,", self.master())

    def test_word_accepted_in_a_split_and_on_its_own_line_is_added_once(self):
        entries = [Entry("离 学校", "离", "Lí", "away from"),
                   Entry("离 学校", "学校", "Xuéxiào", "school"),
                   clean("学校", "Xuéxiào", "school")]
        self.run_command(["y", "a", "a", "y"], entries)
        self.assertEqual(self.master().count("\n学校,"), 1)

    def test_switching_an_approved_run_to_anki_checks_the_deck(self):
        self.anki.old_words = {"饭店"}
        self.run_command(["y", "a", ""], [clean(), clean("酒店", "Jiǔdiàn", "hotel")])
        self.run_command(["r"], args=["--anki"])
        self.assertEqual([c[0] for c in self.anki.cards["Chinese"]], ["hotel", "酒店"])
        self.assertNotIn("饭店", self.master())

    def test_imported_but_unconfirmed_words_reach_master_after_switching(self):
        self.run_command(["y", "a", ""], [clean()])
        self.anki.cards["Chinese"] = flashcards.card_pairs(clean())
        self.run_command(["r"], args=["--anki"])
        self.assertEqual(len(self.anki.cards["Chinese"]), 2)
        self.assertIn("饭店", self.master())

    def test_known_word_is_not_added(self):
        _, output = self.run_command(["y"], [clean("机场", "Jīchǎng", "airport")])
        self.assertIn("No new words", output)
        self.assertEqual(self.master(), HEADER)

    def test_edit_into_a_known_word_is_skipped(self):
        self.run_command(["y", "e", "机场", "", ""], [noted()])
        self.assertEqual(self.master(), HEADER)

    def test_empty_field_cannot_be_accepted(self):
        entry = clean(pinyin="")
        self.run_command(["y", "a", "e", "", "Fàndiàn", "", "y"], [entry])
        self.assertIn("饭店,Fàndiàn", self.master())

    def test_review_one_word_from_the_list(self):
        self.run_command(["y", "9", "2", "s", "a", "y"], [clean(), clean("酒店", "Jiǔdiàn", "hotel")])
        self.assertIn("饭店", self.master())
        self.assertNotIn("酒店", self.master())

    def test_missing_line_is_shown(self):
        _, output = self.run_command(["y", "c", "a", "y"], [clean()], text="饭店\n首尔")
        self.assertIn("left out these lines, so they will not get cards:\n  首尔", output)

    def test_ignored_lines_are_mentioned(self):
        _, output = self.run_command(["n"], text="饭店\nfan4dian4")
        self.assertIn("Ignoring 1 lines without Chinese text, such as: fan4dian4", output)

    def test_no_chinese_text(self):
        code, output = self.run_command([], text="hello")
        self.assertEqual(code, 1)
        self.assertIn("no Chinese text in the clipboard", output)

    def test_anki_run_checks_the_deck(self):
        self.anki.old_words = {"饭店"}
        self.run_command(["y", "a"], [clean(), noted()], ["--anki"])
        self.assertEqual([c[0] for c in self.anki.cards["Chinese"]], ["hooked {verb}", "迷上"])
        self.assertIn("迷上", self.master())
        self.assertNotIn("饭店", self.master())

    def test_rejected_word_stays_out_of_master_and_can_be_retried(self):
        self.anki.reject = {"饭店"}
        words = [clean(), clean("酒店", "Jiǔdiàn", "hotel")]
        self.run_command(["y", "a"], words, ["--anki"])
        self.assertNotIn("饭店", self.master())
        self.assertIn("酒店", self.master())
        self.anki.reject = set()
        self.run_command(["r"], args=["--anki"])
        self.assertIn("饭店", self.master())
        self.assertEqual(len(self.anki.cards["Chinese"]), 4)

    def test_failure_after_adding_cards_can_be_resumed(self):
        with mock.patch.object(Store, "append_master", side_effect=OSError), \
                self.assertRaises(OSError):
            self.run_command(["y", "a"], [clean()], ["--anki"])
        self.run_command(["r"], args=["--anki"])
        self.assertEqual(len(self.anki.cards["Chinese"]), 2)
        self.assertIn("饭店", self.master())

    def test_mode_and_deck_cannot_change_after_adding(self):
        self.anki.reject = {"饭店"}
        self.run_command(["y", "a"], [clean()], ["--anki", "--deck", "Test"])
        for args in ([], ["--anki"]):
            code, output = self.run_command(["r"], args=args)
            self.assertEqual(code, 1)
            self.assertIn('--deck "Test"', output)

    def test_test_deck_never_changes_master(self):
        self.run_command(["y", "a"], [clean()], ["--anki", "--deck", "Test"])
        self.run_command(["y", "a", "y"], [clean()], ["--deck", "Test"])
        self.assertEqual(self.master(), HEADER)
        self.assertNotIn("Chinese", self.anki.cards)
