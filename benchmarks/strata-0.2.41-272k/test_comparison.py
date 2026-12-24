"""Offline checks for the six runs and both generated Windows profiles."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

from replay import requests

HERE = Path(__file__).resolve().parent
PREPARE = HERE.parents[1] / "strata" / "prepare-dflash2.py"


class Comparison(unittest.TestCase):
    def test_prompts(self):
        results = json.loads((HERE / "results.json").read_text())
        self.assertEqual(len(results), 6)
        for suffix in ("a", "b"):
            for name, prompt, limit, expected in requests(suffix == "b"):
                digest = hashlib.sha256(prompt.encode()).hexdigest()
                for model in ("iq3", "iq4", "gsq"):
                    row = results[f"{model}-{suffix}"][name]
                    self.assertEqual(row["prompt_sha256"], digest, (model, suffix, name))
                    self.assertLessEqual(row["generated"], limit)
                    if expected:
                        self.assertEqual(row["expected"], expected)
                        self.assertEqual(row["exact"], " ".join(row["answer"].split()) == expected)

    def test_profiles(self):
        write = runpy.run_path(str(PREPARE))["write_profile"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            release = root / "release-0.2.41"
            release.mkdir()
            for quant, suffix, filename in [
                ("UD-IQ3_XXS", "iq3-xxs", "pi-272k-iq3-dflash2.json"),
                ("UD-IQ4_XS", "iq4-xs", "pi-272k-dflash2.json"),
            ]:
                trunk = root / f"trunk-{suffix}.gguf"
                write(root, quant, suffix, trunk, root / f"pack-{suffix}",
                      root / "second.gguf", release / "selector.pack", "0.2.41")
                profile = json.loads((release / filename).read_text())
                args = profile["args"]
                flags = dict(zip(args[::2], args[1::2], strict=True))
                self.assertEqual(len(flags) * 2, len(args))
                self.assertEqual(profile["port"], 18099)
                self.assertEqual(profile["host"], "127.0.0.1")
                self.assertEqual(profile["thinking"], "off")
                for flag, value in {
                    "--native": str(trunk), "--native-dense-gguf": str(trunk),
                    "--pack": str(root / f"pack-{suffix}"), "--max-context": "278528",
                    "--kv": "q4_0", "--kv-resident": "16384", "--expert-cache": "auto",
                    "--prefill": "4096", "--draft": "dflash2", "--spec": "6",
                    "--draft-conf": "0.35", "--draft-fallback": "none",
                    "--conversation-cache-min-free-mib": "8192",
                }.items():
                    self.assertEqual(flags[flag], value, flag)


if __name__ == "__main__":
    unittest.main()
