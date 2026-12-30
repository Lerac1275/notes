#!/usr/bin/env python3
"""Turn a copied Chinese lesson list into reviewed Anki flashcards."""
import argparse
import readline
import sys
from datetime import date
from pathlib import Path

import lesson
from anki import Anki
from cards import card_pairs, run_tag, write_csv
from enrich import enrich
from lesson import HAN, UserError, key
from store import Run, Store

MAIN_DECK = "Chinese"
USAGE = "Copy the lesson text in your browser and run: flashcards [--anki] [--deck NAME] [FILE]"


class Quit(Exception):
    """The user stopped. Saved progress is kept."""


def choose(prompt, options):
    while True:
        answer = input(prompt).strip().lower()
        if answer == "q":
            raise Quit
        if answer in options:
            return answer


# Review

def groups_of(entries):
    groups = {}
    for entry in entries:
        groups.setdefault(entry.source_line, []).append(entry)
    return list(groups.values())


def show_entry(entry, number="", known=()):
    mark = "   (already known)" if key(entry.character) in known else ""
    print(f"  {number}{entry.character}  {entry.pinyin}{mark}\n     {entry.meaning}")


def ask(label, current):
    """Ask for a value, with the current one filled in ready to change."""
    readline.set_startup_hook(lambda: readline.insert_text(current))
    try:
        return input(f"  {label}: ").strip() or current
    finally:
        readline.set_startup_hook()


def edit(entry):
    print("  Change the text, or press Enter to keep it.")
    for name in ("character", "pinyin", "meaning"):
        setattr(entry, name, ask(name.capitalize(), getattr(entry, name)))


def accept(entry):
    if not all(x.strip() for x in (entry.character, entry.pinyin, entry.meaning)):
        print("  A field is empty. Choose edit to fill it in.")
        return False
    entry.decision = "accepted"
    return True


def join_split(group):
    """Turn a split line back into one entry for the whole line."""
    first = group[0]
    first.character = "".join(HAN.findall(first.source_line)) or first.character
    first.pinyin = " ".join(e.pinyin for e in group)
    first.meaning = "; ".join(e.meaning for e in group)
    first.notes = [n for e in group for n in e.notes if n.type != "split"]
    for other in group[1:]:
        other.decision = "skipped"
    return first


def review_group(group, known, position=""):
    split = len(group) > 1
    kinds = dict.fromkeys(n.type.upper() for e in group for n in e.notes)
    title = "SPLIT SUGGESTED" if split else ", ".join(kinds) or "CHECK"
    print(f"\n{position}{title}\n  Lesson:  {group[0].source_line}")
    for i, entry in enumerate(group, 1):
        show_entry(entry, f"{i}. " if split else "", known)
    for entry in group:
        for note in entry.notes:
            print(f"  Why:     {note.explanation}")
    for flag in dict.fromkeys(f for e in group for f in e.flags):
        print(f"  Check:   {flag}")

    if split:
        answer = choose("  [a]ccept split  [o]ne card  [s]kip line  [q]uit: ", "aos")
        if answer == "o":
            entry = join_split(group)
            edit(entry)
            while not accept(entry):
                edit(entry)
            return
        for entry in group:
            if answer == "s" or key(entry.character) in known:
                entry.decision = "skipped"
            else:
                while not accept(entry):
                    edit(entry)
        return

    [entry] = group
    while entry.decision == "pending":
        answer = choose("  [a]ccept  [e]dit  [s]kip word  [q]uit: ", "aes")
        if answer == "s":
            entry.decision = "skipped"
        else:
            if answer == "e":
                edit(entry)
            accept(entry)


def review(run, known, save):
    pending = groups_of(e for e in run.entries if e.decision == "pending")
    already = [g for g in pending if all(key(e.character) in known for e in g)]
    for entry in (e for g in already for e in g):
        entry.decision = "skipped"
    if already:
        print("\nAlready known:", ", ".join(e.character for g in already for e in g))
    save()

    if run.missing:
        print("\nClaude left out these lines, so they will not get cards:")
        for line in run.missing:
            print(f"  {line}")
        choose("[c]ontinue  [q]uit: ", "c")
        run.missing = []
        save()

    pending = [g for g in pending if g not in already]
    flagged = [g for g in pending if len(g) > 1 or g[0].notes or g[0].flags]
    for i, group in enumerate(flagged, 1):
        review_group(group, known, f"[{i}/{len(flagged)}] ")
        save()

    rest = [g[0] for g in pending if g not in flagged]
    while rest:
        print("\nNo corrections on these words:")
        for i, entry in enumerate(rest, 1):
            print(f"  Lesson:  {entry.source_line}")
            show_entry(entry, f"{i}. ")
        answer = input("\nType a to approve all of these, q to quit, or the numbers of words\n"
                       "you want to edit or skip (for example: 2 5): ").strip().lower()
        numbers = answer.replace(",", " ").split()
        if answer == "q":
            raise Quit
        if answer == "a":
            for entry in rest:
                entry.decision = "accepted"
        elif numbers and all(n.isdecimal() and 1 <= int(n) <= len(rest) for n in numbers):
            for n in dict.fromkeys(numbers):
                review_group([rest[int(n) - 1]], known)
                save()
        rest = [e for e in rest if e.decision == "pending"]
        save()

    drop_repeats(run, known)
    run.approved = True
    save()


def drop_repeats(run, known):
    """An edit can turn an entry into a word that is already known or accepted."""
    seen = set(known)
    for entry in run.accepted():
        if key(entry.character) in seen:
            print(f"Skipping {entry.character}: already known or already accepted")
            entry.decision = "skipped"
        seen.add(key(entry.character))


# Command

def new_run(path):
    lines, other = lesson.split_lines(lesson.read_lesson(path))
    if not lines:
        raise UserError(f"There is no Chinese text in the {'file' if path else 'clipboard'}.\n{USAGE}")
    print(f"{len(lines)} lines from the {'file' if path else 'clipboard'}:")
    for line in lines[:3]:
        print(f"  {line}")
    if other:
        print(f"Ignoring {len(other)} lines without Chinese text, such as: {other[0]}")
    if choose("Use this lesson? [y]es  [n]o: ", "yn") == "n":
        raise Quit
    print("Asking Claude. This can take a few minutes for a full lesson...")
    entries, missing, repeated = lesson.check_entries(lines, enrich(lines))
    if repeated:
        print("Repeated in this lesson:", ", ".join(repeated))
    return Run(date.today().isoformat(), entries, missing)


def find_run(store, args):
    run = store.load()
    if run:
        print(f"There is an unfinished run from {run.date}.")
        if choose("[r]esume  [d]iscard  [q]uit: ", "rd") == "r":
            return run
        if run.anki_deck:
            print(f"Cards it already added keep the tag {run_tag(run.date)} in Anki.")
        store.clear()
    run = new_run(args.file)
    store.save(run)
    return run


def output_csv(run, store, deck):
    words = run.accepted()
    write_csv(store.csv_out, words, deck, run.date)
    print(f"\nWrote {2 * len(words)} cards to {store.csv_out}")
    print("In Anki, choose File > Import and select that file. Before importing, check that:")
    print(f"  - Deck is {deck}")
    print("  - Existing notes is NOT set to Update, which would overwrite your old cards")
    if input("Type y once it is imported, or Enter to finish later: ").strip().lower() != "y":
        raise Quit
    return words


def output_anki(run, store, anki, deck):
    run.anki_deck = deck
    store.save(run)
    words = run.accepted()
    pairs = [pair for e in words for pair in card_pairs(e)]
    present, errors = anki.add_missing(pairs, deck, run_tag(run.date))
    for error in errors:
        print(f"Not added: {error}")
    done = [e for e in words if present.issuperset(card_pairs(e))]
    print(f"\n{len(done)} of {len(words)} words are in the Anki deck {deck}, "
          f"tagged {run_tag(run.date)}. Check them, then sync Anki.")
    return done


def process(args, store):
    known = store.master_words()
    anki = None
    if args.anki:
        anki = Anki()
        anki.connect()
        anki.require_deck(args.deck)
        for deck in {MAIN_DECK, args.deck}:
            known |= anki.words(deck)

    run = find_run(store, args)
    if run.anki_deck and (not anki or args.deck != run.anki_deck):
        raise UserError("This run has already started adding cards to Anki. Resume it with: "
                        f'flashcards --anki --deck "{run.anki_deck}"')
    if not run.approved:
        review(run, known, lambda: store.save(run))
    elif anki and not run.anki_deck:
        # Reviewed in CSV mode, so the deck was not checked. Keep words whose cards were
        # imported but never confirmed: they still belong in MASTER.csv.
        imported = {key(e.character) for e in run.accepted()
                    if len(anki.present(card_pairs(e), args.deck)) == 2}
        drop_repeats(run, known - imported)
    if not run.accepted():
        print("\nNo new words to add.")
        store.clear()
        return

    done = output_anki(run, store, anki, args.deck) if anki else output_csv(run, store, args.deck)
    if args.deck == MAIN_DECK:
        print(f"Added {store.append_master(done, run.date)} words to MASTER.csv.")
    else:
        print("Test deck: MASTER.csv was not changed.")
    for entry in done:
        entry.decision = "done"
    if run.accepted():
        store.save(run)
        print(f"{len(run.accepted())} words were not added. Run the command again to retry them.")
    else:
        store.clear()


def main(argv=None, folder=Path(__file__).parent):
    parser = argparse.ArgumentParser(prog="flashcards", description=__doc__)
    parser.add_argument("file", nargs="?", metavar="FILE", help="read a text file, not the clipboard")
    parser.add_argument("--anki", action="store_true", help="add cards directly with AnkiConnect")
    parser.add_argument("--deck", default=MAIN_DECK, help="target deck (default: %(default)s)")
    args = parser.parse_args(argv)
    try:
        process(args, Store(folder))
    except UserError as err:
        print(f"\n{err}", file=sys.stderr)
        return 1
    except (Quit, KeyboardInterrupt, EOFError):
        print("\nStopped. Any saved progress is offered again next time.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
