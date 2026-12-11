import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('control', Path(__file__).resolve().parents[1] / 'oracle/control.py')
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)


class AdmissionTests(unittest.TestCase):
    def snapshot(self):
        return {'memory': {'MemAvailable': 40_000_000_000},
                'storage': {'total': 100_000_000_000, 'free': 50_000_000_000}}

    def test_exact_boundaries(self):
        self.assertTrue(control.admission(self.snapshot(), 20_000_000_000, 30_000_000_000)['allowed'])
        self.assertTrue(control.admission(self.snapshot(), 20_000_000_001, 0)['allowed'])
        self.assertFalse(control.admission(self.snapshot(), 0, 30_000_000_001)['allowed'])

    def test_pressure_and_invalid_allocations(self):
        snapshot = self.snapshot()
        snapshot['memory']['MemAvailable'] = 19_000_000_000
        self.assertFalse(control.admission(snapshot, 20_000_000_000)['allowed'])
        for value in (-1, 0.5, True):
            with self.assertRaises(ValueError):
                control.admission(self.snapshot(), value)


if __name__ == '__main__':
    unittest.main()
