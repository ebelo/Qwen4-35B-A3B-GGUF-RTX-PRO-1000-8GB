"""Build the Strata 0.2.40 Windows CUDA profile with pinned inputs."""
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
RELEASE = "https://github.com/Niko1221/Strata/releases/download/"
MODEL = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/3260a77d6f04ad2a5b227b1915b6a1d148140fad/"
DRAFT = "https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2/resolve/162f0a55c9d0649a91eaf7d4514df15f6c5c95c8/"
HASHES = {name: digest for digest, name in
          (line.split() for line in (HERE / "artifacts-0.2.40.sha256").read_text().splitlines() if line.strip())}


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


def prepare(root, quant):
    release = root / "release-0.2.40"
    control = release / "control"
    # The 0.2.40 feed reuses the specialized Windows CUDA 13 engine from 0.2.37.
    for folder, tag, name in [
        ("runtime", "v0.2.37", "strata-q4-lite-0.1.89-windows-x86_64-cuda-cuda13.tar.gz"),
        ("control", "v0.2.40", "strata-control-0.1.92-windows-x86_64.zip"),
    ]:
        archive = release / name
        fetch(RELEASE + tag + "/", archive)
        target = release / folder
        target.mkdir(exist_ok=True)
        subprocess.run(["tar.exe", "-xf", archive, "-C", target], check=True)
    python = control / "python/python.exe"
    verify(release / "runtime/strata.exe")
    vocab = control / "data/draft_vocab_en.bin"
    verify(vocab)
    weights = root / "weights"
    # The original IQ4 first shard has the same filename but different MTP weights.
    first_dir = weights if quant == "UD-IQ3_XXS" else weights / "3260a77d"
    first = first_dir / f"Qwen4-35B-A3B-{quant}-00001-of-00002.gguf"
    second = weights / "Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf"
    fetch(MODEL + "UD-IQ4_XS/", second)
    suffix = "iq3-xxs" if quant == "UD-IQ3_XXS" else "iq4-xs"
    draft = root / "dflash2-272k"
    selector = release / "qwen4-35b-a3b-dflash2.q4_0-selq4.pack"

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
        fetch(MODEL + quant + "/", first)
        tmp = root / f"trunk-{suffix}-building.gguf"
        tool("qwen4_split_gguf.py", "--gguf", first, "--out", tmp)
        tmp.replace(trunk)
    verify(trunk)
    pack = root / f"pack-{suffix}"
    if not all((pack / f).is_file() for f in ("native_experts.txt", "tokenizer/vocab.json")):
        tool("iq_pack.py", "--gguf", trunk, "--out", pack, "--compat-bf16")
    profile = root / "iq4-xs-expert-profile.bin"
    if not profile.exists():
        subprocess.run([python, "-c", "from strata_control import qwen4_family as q; import sys; "
                        "q.write_uniform_profile(sys.argv[1])", profile], cwd=control, check=True)
    verify(profile)
    write_profile(root, quant, suffix, trunk, pack, second, selector)


def write_profile(root, quant, suffix, trunk, pack, second, selector):
    release = root / "release-0.2.40"
    control = release / "control"
    vocab = control / "data/draft_vocab_en.bin"
    template = HERE.parent / "benchmarks/2026-12-18/strata-084.template.json"
    cfg = json.loads(template.read_text().replace("<STRATA_ROOT>", root.as_posix()))
    args = cfg["args"]
    # The 0.1.89 layer-major prefill can dereference a missing expert on 8 GB GPUs.
    # See Niko1221/Strata#10724 and #11057. Limit the workaround to this profile.
    cfg.update(env={"STRATA_PREFILL_LAYER_MAJOR": "0"},
               cwd=str(control), exe=str(release / "runtime/strata.exe"),
               lib_dirs=[str(release / "runtime")])
    args[args.index("--draft-model") + 1] = str(selector)
    args[args.index("--mtp-draft-vocab") + 1] = str(vocab)
    for flag, path in {"--pack": pack, "--native": trunk, "--native-dense-gguf": trunk,
                       "--ple-gguf": second}.items():
        args[args.index(flag) + 1] = str(path)
    cfg.update(tokenizer=str(pack / "tokenizer"), log=str(release / f"{suffix}-engine.log"))
    name = "pi-272k-iq3-dflash2.json" if quant == "UD-IQ3_XXS" else "pi-272k-dflash2.json"
    target = release / name
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    tmp.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=HERE / ".data")
    parser.add_argument("--quant", choices=("UD-IQ3_XXS", "UD-IQ4_XS"), default="UD-IQ3_XXS")
    args = parser.parse_args()
    prepare(args.data_dir.resolve(), args.quant)
