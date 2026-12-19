"""Build the December 18 Windows CUDA profile with pinned inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request
import http.client
import time

HERE = Path(__file__).resolve().parent
RELEASE = "https://github.com/Niko1221/Strata/releases/download/v0.2.34/"
MODEL = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/85a51187d937d87d799be9a10fa30732ee31432c/UD-IQ4_XS/"
DRAFT = "https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2/resolve/e2d573467f835d61d460885e34eb2b0fdd52f187/"
HASHES = {name: digest for digest, name in
          (line.split() for line in (HERE / "artifacts.sha256").read_text().splitlines() if line.strip())}


def verify(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASHES[path.name]:
            raise ValueError(f"SHA-256 mismatch for {path}. Move it aside and retry.")


def fetch(base, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        verify(path)
        return
    print("Downloading", path.name, flush=True)
    tmp = path.with_name(path.name + ".part")
    for attempt in range(5):
        try:
            transfer(base + path.name, tmp)
            break
        except (OSError, http.client.IncompleteRead) as error:
            if attempt == 4:
                raise
            print(f"Retrying {path.name}: {error}", flush=True)
            time.sleep(2 ** attempt)
    with tmp.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASHES[path.name]:
            raise ValueError(f"Invalid download. Remove {tmp} and retry.")
    tmp.replace(path)


def transfer(url, tmp):
    offset = tmp.stat().st_size if tmp.exists() else 0
    request = urllib.request.Request(url)
    if offset:
        request.add_header("Range", f"bytes={offset}-")
    with urllib.request.urlopen(request, timeout=120) as response:
        append = response.status == 206
        if append and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
            raise ValueError("Unexpected download range")
        with tmp.open("ab" if append else "wb") as out:
            shutil.copyfileobj(response, out, 1024 * 1024)


IQ3_MODEL = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-IQ3_XXS/"

def prepare(root, quant):
    release = root / "release-0.2.34"
    control = release / "control"
    for folder, name in [("runtime", "strata-q4-lite-0.1.84-windows-x86_64-cuda-cuda13.tar.gz"),
                         ("control", "strata-control-0.1.84-windows-x86_64.zip")]:
        archive = release / name
        fetch(RELEASE, archive)
        target = release / folder
        target.mkdir(exist_ok=True)
        subprocess.run(["tar.exe", "-xf", archive, "-C", target], check=True)
    python = control / "python/python.exe"
    vocab = control / "data/draft_vocab_en.bin"
    verify(vocab)
    first = root / "weights" / f"Qwen4-35B-A3B-{quant}-00001-of-00002.gguf"
    second = root / "weights" / "Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf"
    fetch(IQ3_MODEL if quant == "UD-IQ3_XXS" else MODEL, first)
    fetch(MODEL, second)
    suffix = "iq3-xxs" if quant == "UD-IQ3_XXS" else "iq4-xs"
    draft = root / "dflash2-272k"
    selector = draft / "qwen4-35b-a3b-dflash2.q4_0-selq4.pack"

    def tool(name, *args):
        subprocess.run([python, control / "tools" / name, *args], cwd=control, check=True)

    if not selector.exists():
        for name in ("model.safetensors", "config.json"):
            fetch(DRAFT, draft / name)
        tool("dflash2_pack.py", draft / "model.safetensors", draft / "config.json",
             selector, "--q4_0", "--q4_0-selector")
    verify(selector)
    trunk = root / f"trunk-{suffix}.gguf"
    if not trunk.exists():
        tmp = root / f"trunk-{suffix}-building.gguf"
        tool("qwen4_split_gguf.py", "--gguf", first, "--out", tmp)
        tmp.replace(trunk)
    pack = root / f"pack-{suffix}"
    if not all((pack / f).is_file() for f in ("native_experts.txt", "tokenizer/vocab.json")):
        tool("iq_pack.py", "--gguf", trunk, "--out", pack, "--compat-bf16")
    profile = root / "iq4-xs-expert-profile.bin"
    if not profile.exists():
        subprocess.run([python, "-c", "from strata_control import qwen4_family as q; import sys; "
                        "q.write_uniform_profile(sys.argv[1])", profile], cwd=control, check=True)
    verify(profile)
    template = HERE.parent / "benchmarks/2026-12-18/strata-084.template.json"
    cfg = json.loads(template.read_text().replace("<STRATA_ROOT>", root.as_posix()))
    args = cfg["args"]
    args[args.index("--mtp-draft-vocab") + 1] = str(vocab)
    for flag, path in {"--pack": pack, "--native": trunk, "--native-dense-gguf": trunk,
                       "--ple-gguf": second}.items():
        args[args.index(flag) + 1] = str(path)
    cfg.update(tokenizer=str(pack / "tokenizer"), log=str(root / f"{suffix}-engine.log"))
    name = "pi-272k-iq3-dflash2.json" if quant == "UD-IQ3_XXS" else "pi-272k-dflash2.json"
    (root / name).write_text(json.dumps(cfg, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=HERE / ".data")
    parser.add_argument("--quant", choices=("UD-IQ3_XXS", "UD-IQ4_XS"), default="UD-IQ3_XXS")
    args = parser.parse_args()
    prepare(args.data_dir.resolve(), args.quant)
