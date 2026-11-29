"""Build an isolated LK full-narration corpus; never overwrite a build directory."""

import argparse
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

from scripts.corpus.data_creation import BOOK_ORDER, BOOK_NAME_MAP, REQUIRED_COLUMNS, get_source_commit


def clean(value):
    text = " ".join((value or "").split())
    return "" if text.lower() in {"nan", "none", "null"} else text


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(source, output):
    paths = []
    for book in BOOK_ORDER:
        files = sorted((source / book).rglob("*.csv"))
        if not files:
            raise ValueError(f"Missing CSV files for {book}")
        paths.extend((book, path) for path in files)
    output.mkdir(parents=True, exist_ok=False)
    database = output / "hadiths.db"
    manifest = {"schema_version": 1, "representation": "full_narration",
                "eligibility": "nonempty Arabic_Hadith after whitespace/placeholder cleaning",
                "source_commit": get_source_commit(source), "files": [], "books": {}}
    connection = sqlite3.connect(database)
    try:
        connection.execute("""CREATE TABLE HADITHS (
            id INTEGER PRIMARY KEY, Source_ID TEXT NOT NULL UNIQUE,
            LK_Book TEXT NOT NULL, Book TEXT NOT NULL, Source_File TEXT NOT NULL,
            Source_Row INTEGER NOT NULL, Hadith_Number TEXT,
            Arabic_Text TEXT NOT NULL, English_Text TEXT NOT NULL,
            Original_Record TEXT NOT NULL)""")
        with (output / "document_ids.csv").open("w", encoding="utf-8", newline="") as mapping, \
             (output / "excluded_records.jsonl").open("w", encoding="utf-8") as exclusions:
            writer = csv.writer(mapping)
            writer.writerow(["id", "source_id"])
            next_id = 1
            for book, path in paths:
                relative = path.relative_to(source).as_posix()
                before = sha256(path)
                stats = manifest["books"].setdefault(book, {
                    "parsed": 0, "retained": 0, "excluded": 0,
                    "missing_english_full_text": 0, "missing_arabic_matn": 0,
                    "missing_english_matn": 0})
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.DictReader(stream)
                    missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
                    if missing:
                        raise ValueError(f"{relative}: missing columns {sorted(missing)}")
                    for row_number, row in enumerate(reader, 1):
                        if None in row or any(value is None for value in row.values()):
                            raise ValueError(f"{relative}: malformed record {row_number}")
                        source_id = f"{relative}#{row_number}"
                        stats["parsed"] += 1
                        arabic = clean(row["Arabic_Hadith"])
                        if not arabic:
                            stats["excluded"] += 1
                            exclusions.write(json.dumps({"source_id": source_id,
                                "reason": "missing_arabic_full_text", "original_record": row},
                                ensure_ascii=False) + "\n")
                            continue
                        english = clean(row["English_Hadith"])
                        connection.execute("INSERT INTO HADITHS VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (next_id, source_id, book, BOOK_NAME_MAP[book], relative, row_number,
                             row["Hadith_number"], arabic, english,
                             json.dumps(row, ensure_ascii=False)))
                        writer.writerow([next_id, source_id])
                        next_id += 1
                        stats["retained"] += 1
                        stats["missing_english_full_text"] += int(not english)
                        stats["missing_arabic_matn"] += int(not clean(row["Arabic_Matn"]))
                        stats["missing_english_matn"] += int(not clean(row["English_Matn"]))
                if sha256(path) != before:
                    raise RuntimeError(f"Source changed during import: {relative}")
                manifest["files"].append({"path": relative, "sha256": before})
        connection.commit()
        retained = connection.execute("SELECT COUNT(*) FROM HADITHS").fetchone()[0]
        if retained == 0:
            raise ValueError("Refusing to publish an empty corpus")
        manifest["totals"] = {key: sum(book[key] for book in manifest["books"].values())
                              for key in ("parsed", "retained", "excluded")}
        assert manifest["totals"]["parsed"] == retained + manifest["totals"]["excluded"]
        assert retained == manifest["totals"]["retained"]
    finally:
        connection.close()
    manifest["artifacts"] = {name: sha256(output / name) for name in
                             ("hadiths.db", "document_ids.csv", "excluded_records.jsonl")}
    # ponytail: source IDs are stable within a source snapshot; revised CSV row order needs explicit remapping.
    manifest["source_id_policy"] = "relative CSV path plus 1-based data-record ordinal"
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory; existing paths are refused")
    args = parser.parse_args()
    print(json.dumps(build(args.source.resolve(), args.output.resolve())["totals"], indent=2))


if __name__ == "__main__":
    main()
