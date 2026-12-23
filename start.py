"""Start the app on this computer and open it in the browser.

Uses the local Ollama model if Ollama is installed; without it the app still
runs on the written rules and shows the briefs written in advance.
"""
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

PORT = 8100
URL = f"http://localhost:{PORT}"


def up(url):
    try:
        urllib.request.urlopen(url, timeout=2)
        return True
    except OSError:
        return False


def open_when_ready():
    for _ in range(60):
        if up(URL + "/api/config"):
            webbrowser.open(URL + "/staff?sample=1")
            return
        time.sleep(0.5)


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    if up(URL + "/api/config"):
        print(f"Already running at {URL}")
        webbrowser.open(URL + "/staff?sample=1")
        return
    try:
        import fastapi, uvicorn  # noqa: F401
    except ImportError:
        print("Installing what the app needs (first run only)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    env = {**os.environ, "DEMO_MODE": os.getenv("DEMO_MODE", "1")}
    ollama = shutil.which("ollama")
    if ollama:
        if not up("http://127.0.0.1:11434"):
            subprocess.Popen([ollama, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        env.setdefault("INTAKE_LLM", "ollama")
        env.setdefault("BRIEF_LLM", "ollama")
    print(f"Starting at {URL} - close this window to stop.")
    threading.Thread(target=open_when_ready, daemon=True).start()
    subprocess.call([sys.executable, "-m", "uvicorn", "app:app", "--port", str(PORT)], env=env)


if __name__ == "__main__":
    main()
