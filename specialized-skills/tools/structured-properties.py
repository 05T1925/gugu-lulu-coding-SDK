"""Offline properties for data-only structured-output helpers; no model calls."""
import importlib.util
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    program = ROOT / 'portable/sdk' / name / 'scripts/example.py'
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), program)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    count = 0
    fidelity = load('json-parse-fidelity')
    values = ['a,]', '\\quotes', {'x': 'comma,}', 'arr': [True, None, 1]},
              [1, 2], True, None, 9007199254740993, 0.125]
    for value, space in itertools.product(values, ['', '\n', ' ', '\t']):
        text = json.dumps(value, ensure_ascii=True)
        assert fidelity.analyze({'source': text, 'candidate': space + text + space})['state'] == 'unchanged'
        count += 1
    audit = load('schema-keyword-audit')
    for key in ['type', 'enum', '$ref', 'oneOf', 'properties', 'a/b', 'a~b']:
        data = audit.fixture()
        data['schema'] = {'type': 'object', 'properties': {key: {'type': 'string'}}}
        assert audit.analyze(data)['keyword_coverage'] is True
        count += 1
    gate = load('structured-output-gate')
    for used, cap in itertools.product(range(5), range(4)):
        data = {**gate.fixture(), 'requests_used': used, 'request_cap': cap}
        result = gate.analyze(data)
        assert result['next'] == ('budget_exhausted' if used >= cap else 'adjust_output_budget')
        assert result['execute'] is False and result['accept'] is False
        count += 1
    for flags in itertools.product([True, False], repeat=4):
        data = {**gate.fixture(), 'terminal': 'refused'}
        data.update(zip(['contract_supported', 'parse_valid', 'schema_valid', 'business_valid'], flags))
        assert gate.analyze(data)['next'] == 'stop'
        count += 1
    assert count == 75
    print(json.dumps({'property_checks': count, 'status': 'passed'}))


if __name__ == '__main__':
    main()
