from hashlib import sha256
from zipfile import ZipFile

from archive_manifest_audit import audit


def test_audit_distinguishes_matching_changed_and_missing_archives(tmp_path):
    archive = tmp_path / "1-01_sample.zip"
    member = "root/notes.txt"
    contents = b"example"
    with ZipFile(archive, "w") as package:
        package.writestr(member, contents)
    manifest = {
        "source": "upstream.zip",
        "archives": {"01_sample.zip": {"files": 1, "bytes": archive.stat().st_size}},
        "original_files": {
            member: {"archive": "01_sample.zip", "sha256": sha256(contents).hexdigest(),
                     "bytes": len(contents)},
        },
    }
    results = audit(manifest, [archive])
    assert results["01_sample.zip"]["status"] == "MATCH"
    assert results["01_sample.zip"]["verified_members"] == 1
    assert results["upstream.zip"]["status"] == "NOT_SUPPLIED"

    with ZipFile(archive, "w") as package:
        package.writestr(member, b"changed")
    result = audit(manifest, [archive])["01_sample.zip"]
    assert result["status"] == "DIFFERENT"
    assert result["different_members"] == [member]
