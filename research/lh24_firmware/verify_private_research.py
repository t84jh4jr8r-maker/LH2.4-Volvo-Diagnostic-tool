"""Offline integrity and exact R6 handoff check; no ECU or network I/O."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def check_archives(index, archive_dir):
    with index.open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    if len(rows) != 37 or len({row['archive'] for row in rows}) != 37:
        raise ValueError('expected 35 research archives and two original archives')
    results = []
    for row in rows:
        name = row['archive']
        if Path(name).name != name:
            raise ValueError('archive must be a basename')
        path = archive_dir / name
        if not path.is_file():
            results.append((name, 'MISSING'))
            continue
        if sha256(path) != row['sha256']:
            results.append((name, 'HASH_MISMATCH'))
            continue
        with ZipFile(path) as archive:
            if len(archive.infolist()) != int(row['members']) or archive.testzip() is not None:
                results.append((name, 'ZIP_MISMATCH'))
                continue
        results.append((name, 'PASS'))
    return results


def check_handoff(archive_path, ledger_path):
    ledger = json.loads(ledger_path.read_text(encoding='utf-8'))
    if ledger['verification_passed'] is not False or ledger['vehicle_connection_approved'] is not False:
        raise ValueError('R6 safety/verification gate changed')
    expected = []
    with ZipFile(archive_path) as archive:
        for ecu, count in [('937', 173), ('962', 179)]:
            data = json.loads(archive.read(f'r6_stage19/{ecu}.json'))
            ids = [row['id'] for row in data['operand_ledger']]
            if len(ids) != count or any(not item.startswith(ecu + ':') for item in ids):
                raise ValueError('source count or ECU prefix mismatch')
            expected.extend(ids)
    rows = ledger['operands']
    actual = [row['id'] for row in rows]
    if len(expected) != 352 or len(set(expected)) != 352 or sorted(expected) != sorted(actual):
        raise ValueError('exact operand identity mismatch')
    if any(row['status'] != 'OPEN' or row['global_confirmed'] is not False for row in rows):
        raise ValueError('unexpected evidence promotion')
    digest = hashlib.sha256(('\n'.join(sorted(actual)) + '\n').encode()).hexdigest()
    if digest != '657ce7ad01778be3215877bc9270e6480e9d733335470e8f7f7c1ff5ff8580bd':
        raise ValueError('frozen ID digest mismatch')
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive_dir', type=Path)
    parser.add_argument('--index', type=Path, default=Path(__file__).with_name('PRIVATE_RESEARCH_ARCHIVES.tsv'))
    parser.add_argument('--ledger', type=Path, default=Path(__file__).with_name('r6_r7_operand_handoff.json'))
    args = parser.parse_args()
    results = check_archives(args.index, args.archive_dir)
    for name, status in results:
        print(status, name)
    if any(status != 'PASS' for _, status in results):
        return 1
    digest = check_handoff(args.archive_dir / 'LH24_R6_STAGE19_RESIDUAL_REAUDIT.zip', args.ledger)
    print('PASS: 37 archives; exact 352 open operand IDs; digest', digest)
    print('Integrity only; no ECU semantic or vehicle verification.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
