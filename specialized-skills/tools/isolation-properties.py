"""Permutation properties for the offline fixture checker. No external operations."""
import copy
import importlib.util
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    path = ROOT / 'portable/testing/fixture-order-audit/scripts/example.py'
    spec = importlib.util.spec_from_file_location('fixture_audit', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    names = ['A', 'B', 'C', 'D']
    count = 0
    for order in itertools.permutations(names):
        data = {'condition': 'fixed', 'baseline': [[k, 'ok'] for k in names], 'runs': [
            {'id': 'first', 'condition': 'fixed', 'sequence': [[k, 'ok'] for k in order]},
            {'id': 'second', 'condition': 'fixed', 'sequence': [[k, 'ok'] for k in reversed(order)]}]}
        original = copy.deepcopy(data)
        assert module.analyze(data)['state'] == 'no_drift_in_observed_orders'
        assert data == original
        count += 1
        data['runs'][0]['sequence'][-1][1] = 'failed'
        result = module.analyze(data)
        assert result['drifts'] == [['first', order[-1]]]
        assert result['root_cause_verified'] is False
        count += 1
    assert count == 48
    print(json.dumps({'property_checks': count, 'status': 'passed'}))


if __name__ == '__main__':
    main()
