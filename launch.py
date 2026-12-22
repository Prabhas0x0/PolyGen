"""Local-only launcher. Reuses a running server and opens a browser once."""

from pathlib import Path
import os, subprocess, time, webbrowser, shutil, threading
import requests

os.chdir(Path(__file__).resolve().parent)
from dotenv import load_dotenv

load_dotenv()


def ready(url):
    try:
        return requests.get(url, timeout=2).ok
    except requests.RequestException:
        return False


def main():
    base = "http://127.0.0.1:" + os.getenv("POLYGEN_PORT", "7860")
    if ready(base + "/api/models"):
        webbrowser.open(base)
        return
    from setup_models import files, fetch

    for name, (_, size, _) in files.items():
        f = Path("models") / name
        if not f.exists() or f.stat().st_size != size:
            try:
                fetch(name)
            except Exception:
                print("Download unavailable:", name, " Run setup.cmd to retry.")
    if not ready("http://127.0.0.1:11434/api/tags") and shutil.which("ollama"):
        env = dict(
            os.environ,
            OLLAMA_MAX_LOADED_MODELS="3",
            OLLAMA_NUM_PARALLEL="1",
            OLLAMA_NO_CLOUD="1",
        )
        subprocess.Popen(
            ["ollama", "serve"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for _ in range(12):
            if ready("http://127.0.0.1:11434/api/tags"):
                break
            time.sleep(1)
    if not ready("http://127.0.0.1:11434/api/tags"):
        print(
            "Ollama unavailable. Text generation requires Ollama or a configured provider."
        )
    from app import app

    def show():
        for _ in range(20):
            if ready(base):
                webbrowser.open(base)
                return
            time.sleep(0.5)

    threading.Thread(target=show, daemon=True).start()
    app.run(
        host="127.0.0.1",
        port=int(os.getenv("POLYGEN_PORT", "7860")),
        threaded=True,
        use_reloader=False,
    )


if __name__ == "__main__":
    main()
