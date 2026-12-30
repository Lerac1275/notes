"""MASTER.csv, its backups, and the saved state of an unfinished run."""
import csv
import io
import json
import os
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from lesson import Entry, Note, UserError, key

COLUMNS = ["Character", "Pinyin", "Meaning", "Remarks", "date_added"]


@dataclass
class Run:
    date: str
    entries: list[Entry]
    missing: list[str] = field(default_factory=list)
    approved: bool = False
    anki_deck: str | None = None  # set before the first card is added directly

    def accepted(self):
        return [e for e in self.entries if e.decision == "accepted"]


class Store:
    def __init__(self, folder):
        folder = Path(folder)
        self.master = folder / "MASTER.csv"
        self.csv_out = folder / "chinese_out.csv"
        self.state = folder / ".state" / "current.json"
        self.backups = folder / ".state" / "backups"

    def master_words(self):
        try:
            with open(self.master, encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames != COLUMNS:
                    raise UserError(f"{self.master} should have the columns {', '.join(COLUMNS)}")
                return {key(row["Character"]) for row in reader}
        except OSError as err:
            raise UserError(f"Cannot read {self.master}: {err}") from err

    def append_master(self, entries, date):
        """Add new words. Existing text is copied unchanged. Safe to repeat."""
        known = self.master_words()
        new = [e for e in entries if key(e.character) not in known]
        if not new:
            return 0
        self.backups.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        shutil.copy2(self.master, self.backups / f"MASTER-{stamp}.csv")
        rows = io.StringIO()
        writer = csv.writer(rows, lineterminator="\n")
        for e in new:
            remarks = "; ".join(n.explanation for n in e.notes)
            writer.writerow([e.character, e.pinyin, e.meaning, remarks, date])
        old = self.master.read_bytes()
        gap = b"" if old.endswith(b"\n") else b"\n"
        _replace(self.master, old + gap + rows.getvalue().encode("utf-8"))
        return len(new)

    def save(self, run):
        self.state.parent.mkdir(parents=True, exist_ok=True)
        _replace(self.state, json.dumps(asdict(run), ensure_ascii=False, indent=1).encode("utf-8"))

    def load(self):
        if not self.state.exists():
            return None
        try:
            data = json.loads(self.state.read_text(encoding="utf-8"))
            for e in data["entries"]:
                e["notes"] = [Note(**n) for n in e["notes"]]
            data["entries"] = [Entry(**e) for e in data["entries"]]
            return Run(**data)
        except (ValueError, KeyError, TypeError) as err:
            raise UserError(f"The saved run is damaged. Move or delete {self.state}") from err

    def clear(self):
        self.state.unlink(missing_ok=True)


def _replace(path, data):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)
