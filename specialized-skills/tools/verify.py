#!/usr/bin/env python3
"""Verify explicitly listed assets; run only this edition's independent offline probes."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(condition, label):
    if not condition:
        raise ValueError(label)


def main():
    doc = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    entries = doc['entries']
    check(doc['schemaVersion'] == 1 and len(entries) == 36, 'edition mismatch')
    seen = set()
    checks = malformed = file_count = 0
    expected = set()
    for entry in entries:
        path = Path(entry['entry'])
        check(not path.is_absolute() and '..' not in path.parts, 'unsafe path')
        folder = ROOT / path.parent
        check(folder.resolve() == folder, 'redirected path')
        check(entry['name'] not in seen, 'duplicate name')
        seen.add(entry['name'])
        for rel, digest in entry['files'].items():
            sub = Path(rel)
            check(not sub.is_absolute() and '..' not in sub.parts, 'unsafe asset')
            target = folder / sub
            check(target.is_file() and target.resolve() == target, 'missing or linked asset')
            data = target.read_bytes()
            check(hashlib.sha256(data).hexdigest() == digest, 'hash mismatch: ' + str(path.parent / sub))
            expected.add(target)
            file_count += 1
            if entry['zone'] == 'portable':
                text = data.decode('utf-8')
                check(not re.search(r'\.corp\.|/Users/|BEGIN [A-Z ]*PRIVATE KEY', text), 'nonportable asset')
                if sub.suffix == '.py':
                    ast.parse(text, feature_version=(3, 9))
        if entry['zone'] == 'upstream':
            check(any(x.startswith('LICENSE') for x in entry['files']), 'missing license')
            continue
        check(entry['zone'] == 'portable', 'unknown zone')
        script = str(folder / 'scripts' / 'example.py')
        result = subprocess.run([sys.executable, '-B', script, '--test'], check=True,
                                capture_output=True, text=True, timeout=10)
        check(result.stdout.strip() == 'pass ' + str(entry['tests']), 'self-test count mismatch')
        checks += entry['tests']
        sample = subprocess.run([sys.executable, '-B', script], check=True,
                                capture_output=True, text=True, timeout=10)
        check(isinstance(json.loads(sample.stdout), dict), 'sample output')
        for bad in ('{}', 'null', '[]', '{bad'):
            proc = subprocess.run([sys.executable, '-B', script, '-'], input=bad,
                                  capture_output=True, text=True, timeout=10)
            check(proc.returncode == 2 and not proc.stdout, 'malformed input accepted')
            malformed += 1
    actual = {p for zone in ['portable', 'upstream'] for p in (ROOT / zone).rglob('*') if p.is_file()}
    check(actual == expected, 'unregistered assets')
    result = subprocess.run([sys.executable, '-B', str(ROOT / 'tools/context-properties.py')],
                            check=True, capture_output=True, text=True, timeout=15)
    properties = json.loads(result.stdout)
    check(properties == {'property_checks': 90, 'status': 'passed'}, 'context property checks')
    result = subprocess.run([sys.executable, '-B', str(ROOT / 'tools/structured-properties.py')],
                            check=True, capture_output=True, text=True, timeout=15)
    structured = json.loads(result.stdout)
    check(structured == {'property_checks': 75, 'status': 'passed'}, 'structured property checks')
    result = subprocess.run([sys.executable, '-B', str(ROOT / 'tools/isolation-properties.py')],
                            check=True, capture_output=True, text=True, timeout=15)
    isolation = json.loads(result.stdout)
    check(isolation == {'property_checks': 48, 'status': 'passed'}, 'isolation property checks')
    node = subprocess.run(['node', '--test', str(ROOT / 'portable/testing/fixture-order-audit/scripts/isolation-lab.test.mjs')],
                          check=True, capture_output=True, text=True, timeout=15)
    check(re.search(r'# tests 7\b', node.stdout) and re.search(r'# fail 0\b', node.stdout), 'isolation Node lab')
    print(json.dumps(dict(entries=len(entries), file_hashes=file_count, synthetic_checks=checks,
                          malformed_rejections=malformed, node_isolation_tests=7,
                          property_checks=properties['property_checks'] + structured['property_checks'] + isolation['property_checks'],
                          status='passed'), ensure_ascii=False))


if __name__ == '__main__':
    main()
