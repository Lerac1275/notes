# Chinese flashcards

`flashcards` turns a word list copied from a Chinese lesson into reviewed Anki cards, and records the new words in `MASTER.csv`.

- [Use it](#use-it)
- [Maintain it](#maintain-it)
- [How it works](#how-it-works)
- [Change it safely](#change-it-safely)

## Use it

### Weekly steps

1. Copy the lesson text in the browser. Each line should be one thing to learn. Pinyin and English are optional:

   ```
   预期 yu4qi2 expect
   饭店
   ```

2. Run `flashcards`. Check the lines it shows and type `y`. A full lesson of about 80 lines takes around 3 minutes.
3. Review the words.
   - **Words with corrections** appear one at a time: `a` accept, `e` edit, `s` skip.
   - **Suggested splits** appear when Claude thinks one line should be several cards: `a` accept the split, `o` keep one card, `s` skip the line.
   - **All other words** appear in one list. Type `a` to approve them all, or numbers such as `2 5` to look at those words individually.
4. In Anki, choose **File > Import** and select `chinese_out.csv` in this folder. Check that the deck is `Chinese` and that **Existing notes** is not set to **Update**, which would overwrite old cards.
5. After importing, type `y` in the terminal. Only then are the words added to `MASTER.csv`.

Type `q` at a review prompt to stop. The next run offers to resume (`r`) or discard (`d`) the unfinished one.

### Options

| Command | Effect |
|---|---|
| `flashcards` | Read the clipboard and write a CSV for the `Chinese` deck |
| `flashcards lesson.txt` | Read a text file instead of the clipboard |
| `flashcards --deck "Flashcards test"` | Target another deck. `MASTER.csv` is never changed |
| `flashcards --anki` | Add cards directly to Anki, with no CSV import |

When resuming a run, repeat the options it was started with. A CSV run does not remember its deck, so resuming a test run without `--deck` treats it as a real lesson.

Delete a test deck when you finish with it. The import skips a card if any deck already has a card with the same front.

### Direct mode (`--anki`)

**This mode has only been tested against a simulated Anki.** Before the first real use, export a full backup from Anki (`.colpkg`) and try it on a test deck.

It needs the AnkiConnect add-on: in Anki, choose **Tools > Add-ons > Get Add-ons**, enter `2055492159`, and restart Anki. If you set an API key in the add-on, put the same key in the `ANKICONNECT_KEY` environment variable.

## Maintain it

### Set up on a new Mac

1. Install Python 3.10 or later and [Claude Code](https://claude.com/claude-code), and log in to Claude Code. No Python packages are needed.
2. Restore `MASTER.csv` into this folder. It is not in git. To start with an empty list, create the file with this line:

   ```
   Character,Pinyin,Meaning,Remarks,date_added
   ```

3. Add an alias to `~/.zshrc`, using the real paths, then open a new terminal:

   ```bash
   alias flashcards='/path/to/python3 /path/to/notes/chinese_utilities/flashcards.py'
   ```

### Files that are not in git

| File | Purpose |
|---|---|
| `MASTER.csv` | Every word learned. The only copy outside Anki |
| `chinese_out.csv` | The latest Anki import file, replaced on each CSV run |
| `.state/current.json` | The unfinished run, if there is one |
| `.state/backups/` | A copy of `MASTER.csv` from before each update. Never cleaned up automatically |

The backups are on the same disk as the original, so also copy `MASTER.csv` somewhere else from time to time.

### Fix common problems

| Problem | What to do |
|---|---|
| Claude returns an error | Run `claude` on its own and check that you are logged in. Nothing was changed |
| Bad cards were imported | Search Anki for the run's tag, such as `tag:flashcards-2026-12-30`, and delete those cards. If you had confirmed the import, remove the words from `MASTER.csv` too |
| `MASTER.csv` is wrong | Copy the latest good file from `.state/backups/` over it |
| "The saved run is damaged" | Delete `.state/current.json` and start the lesson again |
| `flashcards` cannot find its file | Check the alias path, and that the current git branch contains `flashcards.py` |
| AnkiConnect cannot be reached | Open Anki and check the add-on, or run again without `--anki` |

### Known limits

- Lesson text such as `MP3` or `dian3r` can cause an unnecessary pinyin warning.
- Choosing one card for a split drops Latin letters and punctuation, so `T恤` becomes `恤`. Correct it in the edit step that follows.
- Discarding a partly added `--anki` run can leave a word with only one card.
- A mistyped `--deck` is not detected in CSV mode.
- Examples in the meaning can show the Chinese word on the English side of a card.

## How it works

Python controls every step. Claude is called once per lesson and only returns text.

```
clipboard or file
  -> lesson.split_lines      clean up lines, ignore those without Chinese
  -> enrich.enrich           Claude returns entries as JSON
  -> lesson.check_entries    flag missing lines and unexplained pinyin changes
  -> flashcards.review       the user accepts, edits or skips words
  -> cards.write_csv         or anki.add_missing with --anki
  -> store.append_master     after the import is confirmed or the cards are found
```

| File | Responsibility |
|---|---|
| `flashcards.py` | Command line, review screens and order of steps. Start reading at `process()` |
| `lesson.py` | `Entry` and `Note` types, reading the lesson, pinyin comparison, checks |
| `prompt.txt` | Instructions to Claude, in plain English |
| `enrich.py` | The `claude -p` call, JSON schema and response parsing |
| `cards.py` | Card text, run tag and CSV import headers |
| `anki.py` | AnkiConnect client |
| `store.py` | `MASTER.csv`, backups and the saved run |
| `tests/` | One test file per module |

Each word becomes two `Basic` notes:

| Front | Back |
|---|---|
| `meaning {part of speech - context: ...}` | `character [pinyin]` |
| `character` | `pinyin [meaning {...}]` |

Each entry has a `decision`: `pending`, `accepted`, `skipped` or `done`. The run is saved after each decision, so a resumed run does not call Claude again.

### Why it works this way

- **Known words are checked after the Claude call.** `离 机场` matches nothing in `MASTER.csv`. After a split, `机场` can be recognised as known.
- **Python checks the pinyin itself.** Claude sometimes corrects pinyin without saying so. Meanings cannot be checked this way, so the review always shows the lesson line.
- **`MASTER.csv` is updated last.** It should never list a word that did not reach Anki.
- **The CSV starts with `#` lines.** These are instructions to Anki. `#if matches:keep current` is essential: by default, an import overwrites existing notes that have the same front, in any deck.
- **`claude` runs with `--safe-mode` and no tools.** Personal plugins cannot affect the result, and Claude cannot change files. `ANTHROPIC_API_KEY` is removed so that the call uses the Claude Code login.
- **With `--anki`, the deck is read again after adding cards.** What is in the deck decides which words count as added.
- **Older cards have the front `What is: 计划`.** `anki.py` recognises both formats.

`chinese_flashcards.ipynb` and `utilities.py` are the earlier manual version. The command does not use them.

## Change it safely

Run the tests from this folder. They need no network, Claude or Anki:

```bash
python3 -m unittest discover -s tests -t .
```

Keep these rules:

1. Never edit or delete existing Anki cards. `ALLOWED` in `anki.py` lists the only permitted actions, and a test checks it.
2. Keep the `#if matches:keep current` header.
3. Never create a card that the user has not approved.
4. Update `MASTER.csv` only for the `Chinese` deck, and only through `Store.append_master`, which makes the backup.
5. Do not commit `MASTER.csv`. The GitHub repository is public.
6. Use only the Python standard library.
7. Try changes with `--deck "Flashcards test"` or in a copy of this folder, never on the real list.

| To change | Edit | Also check |
|---|---|---|
| What Claude writes, or its corrections | `prompt.txt` | Run a few real lines. The tests do not call Claude |
| The fields Claude returns | `SCHEMA` and `_entry()` in `enrich.py`, and `prompt.txt` | `Entry` in `lesson.py`. Finish or discard any saved run first |
| How cards look | `card_pairs()` in `cards.py` | Old cards keep the old format |
| The Claude model | `COMMAND` in `enrich.py` | Run a few real lines |
| Review steps | `review()` and `review_group()` in `flashcards.py` | `tests/test_flashcards.py` scripts the answers a user types |
| Columns in `MASTER.csv` | `COLUMNS` and `append_master()` in `store.py` | Convert the existing file first. Other columns are rejected |

Write a failing test before fixing a bug or changing behaviour, and update this README in the same commit.
