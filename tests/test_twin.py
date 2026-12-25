import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import telemetry
import benchmark
import replay


class TelemetryTests(unittest.TestCase):
    def test_generate_train_predict(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / 'data.csv'
            telemetry.generate(data, 1000, 42)
            first = data.read_bytes()
            telemetry.generate(data, 1000, 42)
            self.assertEqual(first, data.read_bytes())
            with data.open(newline='') as stream:
                model = telemetry.fit(list(csv.DictReader(stream)))
            self.assertLess(model['test_mae_ns'], 6000)
            value = telemetry.predict(model['coefficients'], [70, 3000, 35000, 8])
            self.assertLess(abs(value - (50000 + 70*2000 + 3000*50 + 35000*2 + 8*1000)), 3000)

    def test_reject_small_data(self):
        with self.assertRaises(ValueError):
            telemetry.fit([])


class ReplayTests(unittest.TestCase):
    def test_example(self):
        with (ROOT / 'examples/depth.csv').open(newline='') as stream:
            result = replay.replay(csv.DictReader(stream))
        self.assertEqual(result['events'], 6)
        self.assertEqual(result['min_spread_ticks'], 1)
        self.assertEqual(result['best_ask_ticks'], 10002)

    def test_reject_out_of_order(self):
        rows = [dict(timestamp_ns=t, side='bid', price_ticks=10, quantity=1, action='add') for t in (2, 1)]
        with self.assertRaises(ValueError):
            replay.replay(rows)


class EngineTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cargo') and (shutil.which('g++') or shutil.which('clang++')),
                         'Rust and C++ compilers required')
    def test_engines_agree(self):
        engines, _ = benchmark.build_engines()
        for count, seed in ((1, 0), (1000, 42), (10000, 2**64 - 1)):
            results = [json.loads(benchmark.run([exe, count, seed])) for exe in engines.values()]
            self.assertEqual(results[0]['checksum'], results[1]['checksum'])
            self.assertTrue(all(r['elapsed_ns'] > 0 for r in results))


if __name__ == '__main__':
    unittest.main()
