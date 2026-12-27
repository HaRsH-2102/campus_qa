"""Run once: python setup_local.py

Downloads the two files the assistant needs, then checks each one against a
fixed SHA-256 fingerprint. After this step the assistant never needs the internet.

  1. llama.cpp  - the small program that runs the language model (about 30 MB)
  2. granite    - the language model that writes the answer      (2.1 GB)

Only to repeat the hybrid search experiment: python setup_local.py --with-search-model
  3. bge-small  - a search model that compares meanings          (67 MB)
"""
import hashlib
import platform
import shutil
import sys
import tarfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
MODELS = ROOT / "models"
RUNTIME = ROOT / "runtime"

HF = "https://huggingface.co"
LLAMA = "https://github.com/ggml-org/llama.cpp/releases/download/b13729/llama-b13729-bin-"

CHAT_MODEL = (
    f"{HF}/ibm-granite/granite-4.0-micro-GGUF/resolve/55cded3dcb8ab9f0fdd5373f4e960ffb7fda1c61/granite-4.0-micro-Q4_K_M.gguf",
    "97c417dcc0534b0737c74016fb2af083cb17c3b51eaac621192d23961b7024eb")
SEARCH_MODEL = (
    f"{HF}/CompendiumLabs/bge-small-en-v1.5-gguf/resolve/d32f8c040ea3b516330eeb75b72bcc2d3a780ab7/bge-small-en-v1.5-f16.gguf",
    "f0b2fef971e8366438bfd2d9aefea1b0115919389448806d290237f638bae999")

# (operating system, processor) -> (file name ending, SHA-256)
RUNTIMES = {
    ("Windows", "x64"): ("win-vulkan-x64.zip", "7d44fb73f38344cdcf69d92e1617586d34074e32ac7ec53c9c27d924f772edb2"),
    ("Windows", "arm64"): ("win-cpu-arm64.zip", "6458c9d8e45d3ca20daaefdc8b240ae61b1de189b198e7fd6b67e09bf7e07b85"),
    ("Darwin", "arm64"): ("macos-arm64.tar.gz", "3b8458cfc42f940fd9d13c442674900f20f5c143701e153ab706698689225bbf"),
    ("Linux", "x64"): ("ubuntu-vulkan-x64.tar.gz", "5d42555c3cb8ca9094cde56b158dd30bad2e4f192a163d0b479c6bb621465817"),
    ("Linux", "arm64"): ("ubuntu-arm64.tar.gz", "9529997e39e36e0be8deb77e5bcb1c932148e1c433cbb5008878c7ed8258e5c8"),
}


def fingerprint(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while block := file.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def download(url, target, sha256):
    """Download with resume, then verify. A finished file is not downloaded again."""
    if target.exists() and fingerprint(target) == sha256:
        print(f"  already here: {target.name}")
        return
    part = target.with_name(target.name + ".part")
    for attempt in range(1, 9):
        done = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(url, headers={"Range": f"bytes={done}-"} if done else {})
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                resumed = reply.status == 206
                have = done if resumed else 0
                total = have + int(reply.headers.get("Content-Length", 0))
                with open(part, "ab" if resumed else "wb") as file:
                    while block := reply.read(1 << 20):
                        file.write(block)
                        have += len(block)
                        print(f"\r  {target.name}: {have/1e6:,.0f} of {total/1e6:,.0f} MB", end="", flush=True)
            print()
            if have >= total:
                break
        except OSError as error:
            print(f"\n  connection problem ({error}); retry {attempt} of 8")
            time.sleep(3)
    if not part.exists() or fingerprint(part) != sha256:
        part.unlink(missing_ok=True)
        sys.exit(f"{target.name} did not match its expected fingerprint. Please run setup again.")
    part.replace(target)


def main():
    started = time.time()
    files = [CHAT_MODEL] + ([SEARCH_MODEL] if "--with-search-model" in sys.argv else [])
    machine = platform.machine().lower()
    processor = "arm64" if machine in ("arm64", "aarch64") else "x64"
    choice = RUNTIMES.get((platform.system(), processor))
    if choice is None:
        sys.exit(f"No ready-made runtime for {platform.system()} {machine}. See README, 'Other computers'.")
    MODELS.mkdir(exist_ok=True)
    RUNTIME.mkdir(exist_ok=True)
    if shutil.disk_usage(ROOT).free < 4e9:
        sys.exit("Please free at least 4 GB of disk space first.")

    ending, sha256 = choice
    archive = RUNTIME / ending
    print(f"Step 1 of {len(files) + 1}: model runtime")
    download(LLAMA + ending, archive, sha256)
    unpacked = RUNTIME / "unpacked.txt"  # written last, so a half finished unpack is repeated
    if not unpacked.exists() or unpacked.read_text() != sha256:
        if ending.endswith(".zip"):
            zipfile.ZipFile(archive).extractall(RUNTIME)
        else:
            tarfile.open(archive).extractall(RUNTIME)
        unpacked.write_text(sha256)

    for step, (url, sha256) in enumerate(files, start=2):
        print(f"Step {step} of {len(files) + 1}: {url.rsplit('/', 1)[1]}")
        download(url, MODELS / url.rsplit("/", 1)[1], sha256)
    print(f"Setup finished in {(time.time() - started)/60:.1f} minutes. Next: python app.py")


if __name__ == "__main__":
    main()
