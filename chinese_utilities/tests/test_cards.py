import csv
import tempfile
import unittest
from pathlib import Path

from cards import card_pairs, write_csv
from lesson import Entry

WORD = Entry("唠叨", "唠叨", "Láodao", "to nag, naggy {verb}")


class CardTests(unittest.TestCase):
    def test_both_directions(self):
        self.assertEqual(card_pairs(WORD), [
            ("to nag, naggy {verb}", "唠叨 [Láodao]"),
            ("唠叨", "Láodao [to nag, naggy {verb}]"),
        ])

    def test_import_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.csv"
            write_csv(path, [WORD], "Chinese", "2026-12-30")
            lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[:6], ["#separator:Comma", "#html:false", "#notetype:Basic",
                                     "#if matches:keep current",
                                     "#deck:Chinese", "#tags:flashcards-2026-12-30"])
        self.assertEqual([tuple(row) for row in csv.reader(lines[6:])], card_pairs(WORD))
