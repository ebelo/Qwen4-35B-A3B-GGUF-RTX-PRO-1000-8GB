"""Run with python -m unittest discover -s benchmarks/sustained."""
import json
from pathlib import Path
import tempfile
import unittest

from report import load_matrix


class MatrixTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "matrix").mkdir()
        self.paths = {}
        for kind, cached in (("cold", 0), ("warm", 8187)):
            path = self.root / "matrix" / f"8192-256-1-{kind}.json"
            self.paths[kind] = path
            row = dict(size=8192, requested=256, kind=kind, rep=1, prompt_sha256="same",
                       usage=dict(prompt_tokens=8192, completion_tokens=256,
                                  prompt_tokens_details=dict(cached_tokens=cached)),
                       timings=dict(cache_n=cached, prompt_n=8192-cached, predicted_n=256),
                       samples=[[0] * 12], finish="length", total_s=6, ttft_s=2, stream_s=4)
            path.write_text(json.dumps(row))

    def load(self):
        return load_matrix(self.root, 1, [256], [8192])

    def alter(self, kind, **changes):
        path = self.paths[kind]
        row = json.loads(path.read_text())
        row.update(changes)
        path.write_text(json.dumps(row))

    def test_matched(self):
        self.assertEqual(len(self.load()), 2)

    def test_missing(self):
        self.paths["warm"].unlink()
        with self.assertRaises(FileNotFoundError):
            self.load()

    def test_different_prompts(self):
        self.alter("warm", prompt_sha256="different")
        with self.assertRaises(ValueError):
            self.load()

    def test_no_cache(self):
        cold = json.loads(self.paths["cold"].read_text())
        self.alter("warm", usage=cold["usage"], timings=cold["timings"])
        with self.assertRaises(ValueError):
            self.load()

    def test_early_stop(self):
        self.alter("warm", finish="stop")
        with self.assertRaises(ValueError):
            self.load()

    def test_no_telemetry(self):
        self.alter("cold", samples=[])
        with self.assertRaises(ValueError):
            self.load()
