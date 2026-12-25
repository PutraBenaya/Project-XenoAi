"""Run the installed Termux backend and one local WhatsApp bridge together."""
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time

import requests

BRIDGE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:5000/call-audio"


def bridge_env():
    private = {"GEMINI_API_KEY", "TAVILY_API_KEY", "OPENAI_API_KEY", "GROQ_API_KEY"}
    allowed = {"XENO_ROLE", "XENO_PAIR_KEY", "XENO_ALERT_JID", "XENO_WA_BRIDGE_TOKEN", "XENO_FAMILY_NICKNAME_NUMBERS",
               "XENO_FAMILY_NICKNAME_CORRECTION"}
    return {k: v for k, v in os.environ.items()
            if k not in private and (not k.startswith("XENO_") or k in allowed)}


def wait_ready(backend):
    # Invalid base64 is rejected with 400 only after local bridge authentication.
    with requests.Session() as session:
        session.trust_env = False
        for _ in range(90):
            if backend.poll() is not None:
                raise SystemExit("Backend berhenti. Periksa error di atas.")
            try:
                result = session.post(URL, json={"pcm": "#"}, timeout=2, allow_redirects=False,
                                      headers={"X-Xeno-Bridge-Token": os.environ["XENO_WA_BRIDGE_TOKEN"]})
            except (requests.ConnectionError, requests.Timeout):
                time.sleep(0.5)
                continue
            if result.status_code != 400 or result.json().get("error") != "Audio panggilan tidak valid.":
                raise SystemExit("Periksa token bridge dan versi backend V1.9.3.")
            return
    raise SystemExit("Backend belum siap setelah menunggu.")


def main():
    if not shutil.which("ffmpeg"):
        raise SystemExit("Jalankan pkg install ffmpeg.")
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", 5000))
        except OSError:
            raise SystemExit("Port 5000 dipakai. Hentikan backend lama dengan Ctrl+C.") from None
    children = []
    wake = shutil.which("termux-wake-lock") and shutil.which("termux-wake-unlock")
    if wake:
        wake = subprocess.run(["termux-wake-lock"]).returncode == 0
    try:
        backend = subprocess.Popen([sys.executable, "-u", "webhook_xeno.py"])
        children.append(backend)
        wait_ready(backend)
        print("Backend dan autentikasi VoIP siap.", flush=True)
        if sys.argv[1:] == ["--check"]:
            subprocess.run(["node", "--test", "tests/test_whatsapp_calls.js"],
                           cwd=BRIDGE, env=bridge_env(), check=True)
            return
        children.append(subprocess.Popen(["node", str(BRIDGE / "XenoAi.js")], env=bridge_env()))
        failures = 0
        while True:
            time.sleep(5)
            try:
                with requests.Session() as session:
                    session.trust_env = False
                    ok = session.get("http://127.0.0.1:5000/healthz",timeout=4).ok
            except requests.RequestException:
                ok = False
            failures = 0 if ok else failures + 1
            if failures >= 3 and children[0].poll() is None:
                children[0].terminate()
                failures = 0
            for index, proc in enumerate(children):
                if proc.poll() is None:
                    continue
                print("Memulai ulang", "WhatsApp" if index else "backend", flush=True)
                time.sleep(5)
                children[index] = subprocess.Popen(proc.args, env=bridge_env() if index else None)
    finally:
        for proc in reversed(children):
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if wake:
            subprocess.run(["termux-wake-unlock"])


def stop(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    try:
        main()
    except KeyboardInterrupt:
        pass
