"""Read Volvo 940 specifications, sensor observations or the VST research report."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from specifications import DOMAINS, load_domain, sensor_observations
from specifications.readiness import channel_requirements, vst_capabilities

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / ".local" / "evidence.sqlite3"
VST_REPORT = ROOT / "research" / "vst" / "report01.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db", type=Path,
        help="Read sensor observations from this SQLite database. Without --db, use "
             ".local/evidence.sqlite3 if present, otherwise the specification catalog.",
    )
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--signal", help="Filter by signal name, such as rpm or ect")
    view.add_argument("--spec", choices=DOMAINS, help="Show a technical specification domain")
    view.add_argument("--list-specs", action="store_true", help="List available specification domains")
    view.add_argument("--capabilities", action="store_true", help="Show offline and live VST support status")
    view.add_argument("--channel-safety", action="store_true", help="Show candidate channel requirements")
    view.add_argument("--vst-report", action="store_true",
                      help="Show the sourced VST reference, including target validation status")
    args = parser.parse_args()
    if args.list_specs:
        print(json.dumps(DOMAINS, indent=2))
        return
    if args.spec is not None or args.capabilities or args.channel_safety:
        try:
            if args.capabilities:
                report = vst_capabilities()
            elif args.channel_safety:
                report = channel_requirements()
            else:
                report = load_domain(args.spec)
            print(json.dumps(report, ensure_ascii=False, indent=2))
        except (OSError, ValueError, KeyError) as error:
            parser.exit(1, f"specifications: {error}\n")
        return
    if args.vst_report:
        try:
            print(VST_REPORT.read_text(encoding="utf-8"), end="")
        except OSError as error:
            parser.exit(1, f"VST reference: {error}\n")
        return
    if args.db is None and not DEFAULT_DB.exists():
        try:
            rows = sensor_observations(args.signal)
        except (OSError, ValueError) as error:
            parser.exit(1, f"specifications: {error}\n")
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    try:
        database = (args.db or DEFAULT_DB).resolve().as_uri()
        with closing(sqlite3.connect(database + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("""
                SELECT m.signal, m.module, m.pin, m.operating_condition,
                       m.reference_point, m.observation, m.target_status,
                       m.source_id, e.applicability AS source_applicability,
                       e.revision AS source_sha256, e.locator AS source_image,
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
