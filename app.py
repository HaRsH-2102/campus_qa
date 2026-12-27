"""Run: python app.py   Opens Campus Desk in your browser. Works with Wi-Fi turned off."""
import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant.qa import DOCUMENT, Assistant

PAGE = Path(__file__).parent / "assistant" / "page.html"
one_at_a_time = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind, status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.send(PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/document.pdf":
            self.send(DOCUMENT.read_bytes(), "application/pdf")
        else:
            self.send(b"Not found", "text/plain", 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            question = str(json.loads(self.rfile.read(length))["question"]).strip()[:500]
        except (ValueError, KeyError, TypeError):
            question = ""
        if not question:
            return self.send(b'{"error": "Please type a question."}', "application/json", 400)
        with one_at_a_time:
            result = assistant.ask(question)
        self.send(json.dumps(result).encode(), "application/json")

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows, reuse would let two programs share one port
    daemon_threads = True


def open_server(first_port):
    """Uses the first free port, because another program may already have the usual one."""
    for port in range(first_port, first_port + 20):
        try:
            return Server(("127.0.0.1", port), Handler), port
        except OSError:
            continue
    raise SystemExit(f"Ports {first_port} to {first_port + 19} are all in use. Try: python app.py --port 9500")


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--cpu", action="store_true", help="do not use the graphics card")
    options.add_argument("--port", type=int, default=8765)
    options.add_argument("--no-browser", action="store_true")
    options = options.parse_args()

    server, port = open_server(options.port)
    print("Reading the document and starting the model. This takes up to a minute...", flush=True)
    assistant = Assistant(cpu_only=options.cpu)
    address = f"http://127.0.0.1:{port}"
    print(f"Ready: {address}   (press Ctrl+C to stop)", flush=True)
    if not options.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
