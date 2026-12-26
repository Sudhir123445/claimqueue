"""Fetch immutable benchmark inputs, verify their contents and cache them locally."""
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen


def dataset(folder, fetch=False):
    root = Path(folder)
    root.mkdir(exist_ok=True, parents=True)
    for name, expected in CHECKSUMS.items():
        path = root / name
        if not path.exists():
            if not fetch:
                raise FileNotFoundError(f"Missing {path}. Use --fetch to download benchmark data.")
            with tempfile.NamedTemporaryFile(dir=root, delete=False) as out:
                tmp = Path(out.name)
                try:
                    with urlopen(BASE + name, timeout=90) as response:
                        while block := response.read(1024 * 1024):
                            out.write(block)
                except Exception:
                    out.close()
                    tmp.unlink(missing_ok=True)
                    raise
            if hashlib.sha256(tmp.read_bytes()).hexdigest() != expected:
                tmp.unlink()
                raise ValueError(f"Download checksum mismatch for {name}")
            os.replace(tmp, path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {path}. Check the cached file.")
    return root

BASE = "https://raw.githubusercontent.com/ParticleMedia/RAGTruth/c103204b9ce28d6bbad859304bf30de72b8ed8fe/dataset/"
CHECKSUMS = {
    "response.jsonl": "e4c2e4ac24fff676d8984cc61c35d791612fadc58015335d97dd632375e18073",
    "source_info.jsonl": "0dffc26ea9f3c1c3d7c7e8336b56ef1646e3cec876edffcca3c9c624d12d578b",
}
