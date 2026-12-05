import hashlib
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "scan_pinned_objects.py"
spec = importlib.util.spec_from_file_location("scanner", SCRIPT)
scanner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scanner)

class InventoryTest(unittest.TestCase):
    def test_pinned_trees_and_blobs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", "-C", directory, *args]).decode().strip()
            git("init", "-q")
            git("config", "user.name", "Inventory test")
            git("config", "user.email", "inventory@example.invalid")
            payload = b"original\x00binary\n"
            (root / "a.bin").write_bytes(payload)
            (root / "copy.bin").write_bytes(payload)
            git("add", ".")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            (root / "a.bin").write_bytes(b"changed")
            (root / "copy.bin").unlink()
            (root / "new.txt").write_text("new", encoding="utf-8")
            git("add", "-A")
            git("commit", "-qm", "changed")
            head = git("rev-parse", "HEAD")
            manifest = {"repository": "synthetic", "baseline_index": 0,
                        "branch_pins": [["base", base], ["head", head]]}
            result = scanner.scan(root, manifest)
            self.assertEqual(result, scanner.scan(root, manifest))
            self.assertEqual(result["counts"]["unique_commits"], 2)
            self.assertEqual(result["counts"]["unique_paths"], 3)
            self.assertEqual(result["counts"]["unique_blobs"], 3)
            self.assertEqual(result["counts"]["cross_path_blob_groups"], 1)
            self.assertEqual(result["counts"]["file_occurrences"], 4)
            duplicate = result["exact_git_blob_groups"][0]
            self.assertEqual(result["blob_metadata"][duplicate["blob"]]["sha256"],
                             hashlib.sha256(payload).hexdigest())
            changes = {row["path"]: row for row in result["path_variations"]}
            self.assertEqual(len(changes["a.bin"]["variants"]), 2)
            self.assertEqual(changes["copy.bin"]["absent_branches"], [1])
            self.assertEqual(changes["new.txt"]["absent_branches"], [0])
            self.assertFalse(result["safety"]["vehicle_connection_approved"])
            self.assertFalse(result["checkpoint"]["semantic_review_complete"])
            self.assertFalse(result["checkpoint"]["historical_blob_inventory_complete"])
            with self.assertRaises(ValueError):
                scanner.scan(root, dict(manifest, branch_pins=[["bad", "HEAD"]]))

if __name__ == "__main__":
    unittest.main()
