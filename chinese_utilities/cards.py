"""Card text and the CSV file for Anki's importer."""
import csv


def card_pairs(entry):
    """The two (front, back) cards for a word."""
    return [
        (entry.meaning, f"{entry.character} [{entry.pinyin}]"),
        (entry.character, f"{entry.pinyin} [{entry.meaning}]"),
    ]


def run_tag(date):
    return f"flashcards-{date}"


def write_csv(path, entries, deck, date):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("#separator:Comma\n#html:false\n#notetype:Basic\n")
        # Without this, Anki overwrites any existing note that has the same front.
        f.write("#if matches:keep current\n")
        f.write(f"#deck:{deck}\n#tags:{run_tag(date)}\n")
        writer = csv.writer(f, lineterminator="\n")
        for direction in (0, 1):
            writer.writerows(card_pairs(e)[direction] for e in entries)
