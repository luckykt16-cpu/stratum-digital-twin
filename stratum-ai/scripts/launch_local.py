"""Local-only server with automatic browser launch after a successful health check."""
import argparse
import json
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

def free_port():
    for port in range(8000, 8011):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("Ports 8000-8010 are busy. Close another local server and retry.")

def open_when_ready(url, no_browser):
    for _ in range(100):
        try:
            with urllib.request.urlopen(url + "health", timeout=1) as response:
                health = json.load(response)
            if health.get("service") == "stratum-ai":
                print(f"\nSTRATUM AI is ready at {url}", flush=True)
                if not no_browser:
                    webbrowser.open(url)
                return
        except Exception:
            time.sleep(0.2)
    print("\nThe server did not pass the readiness check. See startup logs.", flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    from setup_delivery import activate, read_settings
    try:
        activate(read_settings())
    except Exception:
        print("Email verification is unavailable. Verified users can still sign in. Check Redis and SETUP_LOGIN.bat.")
    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    print(f"Starting STRATUM AI at {url}\nKeep this window open while using the app. Press Ctrl+C to stop.", flush=True)
    threading.Thread(target=open_when_ready, args=(url, args.no_browser), daemon=True).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=port)

if __name__ == "__main__":
    main()
