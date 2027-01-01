"""Run the Serendib dashboard on this computer. No Internet connection is needed."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Timer
from urllib.parse import parse_qs, urlsplit
import webbrowser

from arrival_data import ROOT
from dashboard import load_dashboard, scenario

WEB = ROOT / "web"
ASSETS = {
    "index.html": "text/html; charset=utf-8",
    "style.css": "text/css; charset=utf-8",
    "client.js": "text/javascript; charset=utf-8",
    "charts.js": "text/javascript; charset=utf-8",
    "mark.svg": "image/svg+xml",
    "fonts/DM-Sans-Regular.ttf": "font/ttf",
    "fonts/DM-Sans-Bold.ttf": "font/ttf",
    "fonts/OFL.txt": "text/plain; charset=utf-8",
}


def parse_scenario(query):
    params = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=2)
    if set(params) - {"market", "shift"}:
        raise ValueError("Unknown parameter.")
    for values in params.values():
        if len(values) != 1 or not re.fullmatch(r"-?[0-9]{1,2}", values[0]):
            raise ValueError("Use each integer parameter only once.")
    return int(params.get("market", ["-1"])[0]), int(params.get("shift", ["0"])[0])


def encode(value):
    return json.dumps(value, allow_nan=False, separators=(",", ":")).encode("utf-8")


def server(port=8765):
    """Only explicitly listed assets and read-only predictions are available."""
    bundle, panel, data = load_dashboard()
    initial = encode(data)
    assets = {"/" + name: (kind, (WEB / name).read_bytes()) for name, kind in ASSETS.items()}
    assets["/"] = assets["/index.html"]

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body, kind="application/json; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                             "object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # The user moved the slider before this response arrived.

        def do_GET(self):
            try:
                url = urlsplit(self.path)
                if url.path in assets:
                    kind, body = assets[url.path]
                    return self.reply(200, body, kind)
                if url.path == "/health":
                    return self.reply(200, encode({"status": "ok", "model": bundle["method"]}))
                if url.path == "/api/data":
                    return self.reply(200, initial)
                if url.path == "/api/forecast":
                    market, shift = parse_scenario(url.query)
                    return self.reply(200, encode(scenario(bundle, panel, market, shift)))
                return self.reply(404, encode({"error": "Route not found."}))
            except (ValueError, OverflowError):
                return self.reply(400, encode({"error": "Use market -1 to 50 and shift -30 to 30 as integers."}))

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8765, type=int, help="Local port (default 8765)")
    parser.add_argument("--open", action="store_true", help="Launch the default browser")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Choose a port from 0 through 65535.")
    try:
        http = server(args.port)
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing file: {exc.filename}. Check the app files and Step 8 outputs.")
    except (KeyError, ValueError) as exc:
        raise SystemExit(f"Check the project data and rerun final_evaluation.py. {exc}")
    except OSError as exc:
        raise SystemExit(f"Cannot start the local server. Try --port 8766. {exc}")

    with http:
        address = f"http://127.0.0.1:{http.server_port}/"
        print(f"Serendib is ready at {address}  (Ctrl+C to stop)", flush=True)
        if args.open:
            Timer(0.3, webbrowser.open, args=(address,)).start()
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            print("\nSerendib stopped.")


if __name__ == "__main__":
    main()
