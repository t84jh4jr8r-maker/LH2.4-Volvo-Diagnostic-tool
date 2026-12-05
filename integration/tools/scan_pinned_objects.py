#!/usr/bin/env python3
"""Inventory pinned Git objects without checkout, merge, or executing source code."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ENV = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")

def scan(repo, manifest):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], env=ENV)
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("Full Git ancestry is required; shallow repository rejected")
    pins = manifest["branch_pins"]
    if not pins or len({b for b, _ in pins}) != len(pins):
        raise ValueError("Missing or duplicate branch pins")
    baseline = manifest["baseline_index"]
    if not 0 <= baseline < len(pins):
        raise ValueError("Invalid baseline index")
    inventories, commits, by_path, by_blob = [], set(), {}, {}
    gitlinks = []
    for index, (branch, sha) in enumerate(pins):
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
            raise ValueError("Non-exact commit pin: " + sha)
        actual = git("rev-parse", "--verify", sha + "^{commit}").decode().strip()
        if actual != sha:
            raise ValueError("Commit pin mismatch: " + branch)
        ancestry = git("rev-list", sha).decode().splitlines()
        commits.update(ancestry)
        entries = []
        for row in git("ls-tree", "-r", "-z", "--full-tree", sha).split(b"\0"):
            if not row:
                continue
            header, path_raw = row.split(b"\t", 1)
            mode, kind, oid = header.decode("ascii").split()
            path = path_raw.decode("utf-8", "surrogateescape")
            entry = [path, mode, kind, oid]
            entries.append(entry)
            by_path.setdefault(path, {}).setdefault((mode, kind, oid), []).append(index)
            if kind == "blob":
                by_blob.setdefault(oid, []).append([index, path, mode])
            elif kind == "commit":
                gitlinks.append([index, path, oid])
            else:
                raise ValueError("Unexpected tree object: " + kind)
        inventories.append({"branch": branch, "sha": sha, "commits": sorted(ancestry),
                            "entries": sorted(entries)})
    blob_meta = {}
    # One persistent batch process; stream bytes, not decoded text.
    with subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=ENV) as proc:
        try:
            for oid in sorted(by_blob):
                proc.stdin.write(oid.encode("ascii") + b"\n")
                proc.stdin.flush()
                header = proc.stdout.readline().decode("ascii").strip().split()
                if len(header) != 3 or header[0] != oid or header[1] != "blob":
                    raise ValueError("Missing or unexpected blob: " + oid)
                size = int(header[2])
                left = size
                digest = hashlib.sha256()
                prefix = b""
                while left:
                    chunk = proc.stdout.read(min(left, 1024 * 1024))
                    if not chunk:
                        raise EOFError("Truncated blob: " + oid)
                    if len(prefix) < 256:
                        prefix = (prefix + chunk)[:256]
                    digest.update(chunk)
                    left -= len(chunk)
                if proc.stdout.read(1) != b"\n":
                    raise ValueError("Invalid Git batch framing")
                blob_meta[oid] = {"size": size, "sha256": digest.hexdigest(),
                    "possible_lfs_pointer": prefix.startswith(
                        b"version https://git-lfs.github.com/spec/v1\n")}
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError("git cat-file failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    duplicate_groups = []
    for oid, occurrences in sorted(by_blob.items()):
        if len(occurrences) > 1:
            duplicate_groups.append({"blob": oid, "occurrences": sorted(occurrences),
                "distinct_paths": len({x[1] for x in occurrences})})
    variations = []
    for path, variants in sorted(by_path.items()):
        present = {i for indices in variants.values() for i in indices}
        missing = sorted(set(range(len(pins))) - present)
        if len(variants) > 1 or missing:
            variations.append({"path": path, "variants": [
                {"mode": k[0], "kind": k[1], "oid": k[2], "branches": sorted(v)}
                for k, v in sorted(variants.items())], "absent_branches": missing,
                "classification": "REVIEW_REQUIRED_NOT_PROVEN_SEMANTIC_CONFLICT"})
    return {
        "schema_version": 1, "repository": manifest["repository"],
        "baseline_index": baseline, "branch_pins": pins,
        "entry_columns": ["path", "mode", "kind", "oid"],
        "inventories": inventories, "unique_commits": sorted(commits),
        "blob_metadata": blob_meta, "exact_git_blob_groups": duplicate_groups,
        "path_variations": variations, "gitlinks_not_expanded": gitlinks,
        "counts": {"source_branches": len(pins), "unique_commits": len(commits),
            "file_occurrences": sum(len(x["entries"]) for x in inventories),
            "unique_paths": len(by_path), "unique_blobs": len(by_blob),
            "repeated_blob_groups": len(duplicate_groups),
            "cross_path_blob_groups": sum(x["distinct_paths"] > 1 for x in duplicate_groups),
            "path_variations": len(variations)},
        "scope": "Full pinned tip trees and reachable commit IDs; hashes of Git blobs at tips. "
                 "Historical file versions, LFS payloads, submodule contents and semantics not assessed.",
        "checkpoint": {"pinned_tip_tree_inventory_complete": True,
            "reachable_commit_id_inventory_complete": True,
            "pinned_tip_blob_hash_inventory_complete": True,
            "semantic_review_complete": False,
            "historical_blob_inventory_complete": False,
            "next": "review path variations and research identities; preserve source provenance"},
        "safety": {"vehicle_connection_approved": False, "topology_approved": False,
            "s00_pass": False, "runtime_changes": False, "merge_approved": False}
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve() == args.manifest.resolve():
        parser.error("Output must not replace the source manifest")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = scan(args.repo, manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent,
                                     delete=False) as handle:
        temp = Path(handle.name)
        json.dump(report, handle, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        handle.write("\n")
    temp.replace(args.output)
    print(json.dumps(report["counts"], sort_keys=True))

if __name__ == "__main__":
    main()
