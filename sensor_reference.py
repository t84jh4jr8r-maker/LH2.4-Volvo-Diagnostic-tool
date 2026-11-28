"""Read offline sensor observations and their source metadata from SQLite."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

DEFAULT_DB = Path(__file__).resolve().parent / ".local" / "evidence.sqlite3"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--signal", help="Filter by signal name, such as rpm or ect")
    args = parser.parse_args()
    try:
        with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("""
                SELECT m.signal, m.module, m.pin, m.operating_condition,
                       m.reference_point, m.observation, m.target_status,
                       m.source_id, e.revision AS source_sha256, e.locator AS source_image,
                       m.note
                FROM sensor_reference_observations AS m
                JOIN research_evidence AS e ON m.source_id = e.id
                WHERE (? IS NULL OR m.signal = ?)
                ORDER BY m.signal, m.module, m.pin, m.operating_condition
            """, (args.signal, args.signal))
            print(json.dumps([dict(row) for row in rows], ensure_ascii=False, indent=2))
    except sqlite3.Error as error:
        parser.exit(1, f"sensor reference: {error}\n")


if __name__ == "__main__":
    main()
