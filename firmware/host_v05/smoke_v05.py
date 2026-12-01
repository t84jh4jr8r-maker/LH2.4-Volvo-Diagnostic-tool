"""Exercise the recovered v0.5 CSV CLI with synthetic input."""

import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


PROGRAM = Path(__file__).with_name("v05_host_from_pdf.py")


def main():
    with TemporaryDirectory(prefix="volvo940-v05-smoke-") as directory:
        tmp = Path(directory)
        capture = tmp / "crank.csv"
        output = tmp / "report.json"
        with capture.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(("timestamp_us", "channel_id", "voltage", "state", "signal_valid"))
            writer.writerows((index * 1000, "CRANK_EDGE", "", "1", "true") for index in range(24))

        command = (sys.executable, "-I", "-B", str(PROGRAM), str(capture), "--output", str(output))
        subprocess.run(command, cwd=tmp, capture_output=True, text=True, timeout=10, check=True)
        report = json.loads(output.read_text(encoding="utf-8"))
        crank = report["crank"]
        assert crank["estimated_rpm"] is None
        assert crank["rpm_status"] == "DISABLED_PATTERN_NOT_CONFIRMED"
        print("Synthetic crank CSV: 24 rows; JSON produced; RPM gated by trigger verification.")

        with capture.open("a", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow(("invalid_timestamp", "CRANK_EDGE", "", "1", "true"))
        output.unlink()
        strict = subprocess.run(command, cwd=tmp, capture_output=True, text=True, timeout=10)
        assert strict.returncode != 0 and not output.exists() and "timestamp" in strict.stderr.lower()
        print("Malformed CSV with strict mode: rejected.")

        subprocess.run((*command, "--lenient"), cwd=tmp, capture_output=True, text=True, timeout=10, check=True)
        report = json.loads(output.read_text(encoding="utf-8"))
        assert report["crank"]["estimated_rpm"] is None
        assert report["data_quality"]["level"] == "PARTIAL"
        assert report["data_quality"]["data_loss_reported"] is True
        assert any(finding["code"] == "CSV_ROWS_REJECTED" for finding in report["findings"])
        print("Malformed CSV with lenient mode: rejection flagged, data partial, RPM unavailable.")


if __name__ == "__main__":
    main()
