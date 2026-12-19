#!/usr/bin/env python3
"""Check explicitly selected independent implementations, never upstream handlers."""
import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(group, name):
    path = ROOT / 'portable' / group / name / 'scripts/example.py'
    assert path.is_file() and path.resolve() == path
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    projector = load('context', 'tool-result-window')
    fixture = projector.fixture()
    frozen = copy.deepcopy(fixture)
    count = 0
    for budget in range(1, 601, 7):
        result = projector.analyze({**fixture, 'max_bytes': budget, 'max_rows': 9})
        if result['state'] == 'projected':
            payload = result['payload']
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                 separators=(',', ':')).encode('utf-8')
            assert len(encoded) <= budget and len(encoded) == result['payload_utf8_bytes']
            assert payload['page_count'] == 3 and payload['total'] is None
            assert payload['next_cursor'] == 'page2'
            assert payload['truncated'] == (len(payload['sample']) < 3)
            assert all(set(row) == {'id', 'state'} for row in payload['sample'])
        else:
            assert result['payload'] is None and result['required_bytes'] > budget
        count += 1
    assert fixture == frozen
    count += 1
    compaction = load('context', 'context-compaction-contract')
    data = compaction.fixture()
    data['after'] = copy.deepcopy(data['before'])
    data['after']['pending'].append('invented')
    assert compaction.analyze(data)['accept'] is False
    count += 1
    discovery = load('sdk', 'deferred-tool-snapshot')
    for choice in ('app.lookup', 'other.lookup'):
        data = discovery.fixture()
        data['choice'] = choice
        assert discovery.analyze(data)['execute'] is False
        count += 1
    print(json.dumps({'property_checks': count, 'status': 'passed'}))


if __name__ == '__main__':
    main()
