import csv
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lesson import Entry, Note, UserError
from store import Run, Store

OLD = "Character,Pinyin,Meaning,Remarks,date_added\n计划,Jìhuà,Plan,,\n复杂,Fùzá,Complex,Usually people,"


class StoreTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(temporary.name)
        self.store.master.write_text(OLD, encoding="utf-8")
        self.word = Entry("迷上", "迷上", "Míshàng", 'hooked, "keen" {verb}',
                          [Note("meaning", "love", "That is 爱上")])

    def rows(self):
        with open(self.store.master, encoding="utf-8", newline="") as f:
            return list(csv.reader(f))

    def test_append_keeps_old_text_and_backs_up(self):
        self.assertEqual(self.store.append_master([self.word], "2026-12-30"), 1)
        self.assertTrue(self.store.master.read_text(encoding="utf-8").startswith(OLD + "\n"))
        self.assertEqual(self.rows()[-1],
                         ["迷上", "Míshàng", 'hooked, "keen" {verb}', "That is 爱上", "2026-12-30"])
        [backup] = self.store.backups.iterdir()
        self.assertEqual(backup.read_text(encoding="utf-8"), OLD)

    def test_append_twice_adds_once(self):
        self.store.append_master([self.word], "2026-12-30")
        self.assertEqual(self.store.append_master([self.word], "2026-12-30"), 0)
        self.assertEqual(len(self.rows()), 4)

    def test_interrupted_write_leaves_master_intact(self):
        with mock.patch("store.os.replace", side_effect=OSError), self.assertRaises(OSError):
            self.store.append_master([self.word], "2026-12-30")
        self.assertEqual(self.store.master.read_text(encoding="utf-8"), OLD)

    def test_unexpected_columns_stop_the_run(self):
        self.store.master.write_text("a,b\n", encoding="utf-8")
        with self.assertRaises(UserError):
            self.store.master_words()

    def test_run_round_trip_and_clear(self):
        self.assertIsNone(self.store.load())
        run = Run("2026-12-30", [self.word], ["饭店"], True, "Test")
        self.store.save(run)
        self.assertEqual(self.store.load(), run)
        self.store.clear()
        self.assertIsNone(self.store.load())

    def test_damaged_state_is_a_user_error(self):
        self.store.save(Run("2026-12-30", []))
        self.store.state.write_text("{", encoding="utf-8")
        with self.assertRaises(UserError):
            self.store.load()
