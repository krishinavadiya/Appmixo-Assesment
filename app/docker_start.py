import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from app.config import CHROMA_PATH


def ensure_indexed(chroma_path: str = CHROMA_PATH) -> None:
    """Scrape and index documentation if the local vector store is missing or empty."""
    path = Path(chroma_path)
    if path.exists() and any(path.iterdir()):
        return
    subprocess.run([sys.executable, "-m", "app.scraper.scraper"], check=True)
    subprocess.run([sys.executable, "-m", "app.ingestion.indexer"], check=True)


def run_services() -> int:
    """Launch FastAPI (uvicorn) and Streamlit UI together inside one container."""
    ensure_indexed()
    api_port = os.getenv("API_PORT", "8000")
    ui_port = os.getenv("UI_PORT", "8501")
    env = os.environ.copy()
    env.setdefault("API_URL", f"http://127.0.0.1:{api_port}")

    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", api_port],
        env=env,
    )
    ui = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", "frontend/streamlit_app.py",
            "--server.address", "0.0.0.0", "--server.port", ui_port, "--server.headless", "true",
        ],
        env=env,
    )
    procs = [api, ui]

    def shutdown(*_args):
        for p in procs:
            if p.poll() is None:
                p.terminate()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    try:
        while True:
            for p in procs:
                code = p.poll()
                if code is not None:
                    shutdown()
                    return code
            time.sleep(0.5)
    finally:
        shutdown()
        for p in procs:
            if p.poll() is None:
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()


if __name__ == "__main__":
    raise SystemExit(run_services())
