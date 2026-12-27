"""Starts the local model server (llama.cpp) and talks to it on 127.0.0.1 only."""
import atexit
import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parent.parent
CHAT_MODEL = ROOT / "models" / "granite-4.0-micro-Q4_K_M.gguf"
SEARCH_MODEL = ROOT / "models" / "bge-small-en-v1.5-f16.gguf"


def _server_program(model):
    name = "llama-server.exe" if os.name == "nt" else "llama-server"
    found = sorted((ROOT / "runtime").rglob(name))
    if not found or not model.exists():
        extra = " --with-search-model" if model == SEARCH_MODEL else ""
        raise SystemExit(f"The model is not here yet. Please run this first: python setup_local.py{extra}")
    return found[0]


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LocalModel:
    def __init__(self, model, extra, cpu_only=False):
        program = _server_program(model)
        self.url = f"http://127.0.0.1:{(port := _free_port())}"
        command = [str(program), "-m", str(model), "--host", "127.0.0.1", "--port", str(port), *extra]
        if cpu_only:
            command += ["--device", "none"]
        self.log = open(ROOT / f"{Path(model).stem}.log", "w", encoding="utf-8")
        self.process = subprocess.Popen(command, cwd=program.parent, stdout=self.log, stderr=self.log)
        atexit.register(self.stop)
        self._wait_until_ready()

    def _wait_until_ready(self, limit=180):
        end = time.time() + limit
        while time.time() < end:
            if self.process.poll() is not None:
                raise SystemExit(f"The local model stopped while starting. Details are in {self.log.name}")
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=2):
                    return
            except (urllib.error.URLError, OSError):
                time.sleep(0.3)
        raise SystemExit(f"The local model took too long to start. Details are in {self.log.name}")

    def post(self, path, body):
        request = urllib.request.Request(self.url + path, json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=300) as reply:
            return json.load(reply)

    def memory_mb(self):
        """Highest main memory (RAM) used so far by this model's process."""
        info = psutil.Process(self.process.pid).memory_info()
        return getattr(info, "peak_wset", info.rss) / 1e6

    def stop(self):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=10)


class ChatModel(LocalModel):
    def __init__(self, cpu_only=False):
        super().__init__(CHAT_MODEL, ["-c", "4096", "-np", "1", "--cache-ram", "0"], cpu_only)

    def reply(self, system, user, grammar=None):
        result = self.post("/v1/chat/completions", {
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0, "seed": 1, "max_tokens": 300, **({"grammar": grammar} if grammar else {})})
        return result["choices"][0]["message"]["content"].strip()


class EmbeddingModel(LocalModel):
    def __init__(self, cpu_only=True):
        super().__init__(SEARCH_MODEL, ["--embedding", "--pooling", "cls", "-c", "2048", "-b", "2048",
                                        "-ub", "2048", "-np", "4"], cpu_only)

    def embed(self, texts):
        vectors = []
        for start in range(0, len(texts), 16):
            data = self.post("/v1/embeddings", {"input": texts[start:start + 16]})["data"]
            vectors += [item["embedding"] for item in sorted(data, key=lambda item: item["index"])]
        vectors = np.array(vectors, dtype=np.float32)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
