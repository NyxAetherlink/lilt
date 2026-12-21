"""Verified local Whisper models. Publish files only after complete downloads."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import requests

BASE = Path(__file__).resolve().parent.parent
SOURCE = "https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/"
CATALOG = {
    "tiny": ("Tiny", "tiny", 77691713, "be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21"),
    "tiny_en": ("Tiny English", "tiny.en", 77704715, "921e4cf8686fdd993dcd081a5da5b6c365bfde1162e72b08d75ac75289920b1f"),
    "base": ("Base English", "base.en", 147964211, "a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002"),
    "base_multi": ("Base multilingual", "base", 147951465, "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe"),
    "small": ("Small", "small", 487601967, "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b"),
}


def path(name):
    return BASE / "models" / (name + ".bin")


def ready(name):
    file = path(name)
    return file.is_file() and file.stat().st_size == CATALOG[name][2]


def runtime_ready():
    return (BASE / "vendor/pywhispercpp/model.py").is_file()


def install(name, progress):
    _, remote, size, expected = CATALOG[name]
    if not runtime_ready():
        progress("Installing Whisper…")
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            vendor = Path(tmp) / "vendor"
            subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                            "--target", str(vendor), "pywhispercpp==1.5.1", "numpy==2.3.5"],
                           check=True, timeout=600, stdout=subprocess.DEVNULL)
            vendor.rename(BASE / "vendor")
    target = path(name)
    target.parent.mkdir(exist_ok=True)
    if ready(name):
        with target.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == expected:
                return
    digest = hashlib.sha256()
    count = 0
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        try:
            with requests.get(SOURCE + "ggml-" + remote + ".bin", stream=True, timeout=(10,60)) as response:
                response.raise_for_status()
                for chunk in response.iter_content(1024 * 1024):
                    count += len(chunk)
                    if count > size:
                        raise ValueError("Unexpected model size")
                    digest.update(chunk)
                    tmp.write(chunk)
                    progress(f"Downloading {count * 100 // size}%")
            if count != size or digest.hexdigest() != expected:
                raise ValueError("Model verification failed")
            tmp.close()
            os.replace(tmp.name, target)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
