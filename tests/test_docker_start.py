from app import docker_start


def test_ensure_indexed_skips_when_chroma_populated(tmp_path, monkeypatch):
    (tmp_path / "chroma.sqlite3").write_text("ok", encoding="utf-8")
    calls = []
    monkeypatch.setattr(docker_start.subprocess, "run", lambda cmd, check: calls.append(cmd))

    docker_start.ensure_indexed(str(tmp_path))
    assert calls == []


def test_ensure_indexed_runs_scraper_and_indexer_when_empty(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(docker_start.subprocess, "run", lambda cmd, check: calls.append(cmd))

    docker_start.ensure_indexed(str(tmp_path))
    assert len(calls) == 2
    assert calls[0][-2:] == ["-m", "app.scraper.scraper"]
    assert calls[1][-2:] == ["-m", "app.ingestion.indexer"]


def test_run_services_starts_api_and_ui(monkeypatch):
    started = []

    class FakeProc:
        def __init__(self, cmd):
            self.cmd = cmd
            self.terminated = False

        def poll(self):
            return 0

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            return 0

    def fake_popen(cmd, env=None):
        proc = FakeProc(cmd)
        started.append((cmd, env))
        return proc

    monkeypatch.delenv("API_URL", raising=False)
    monkeypatch.setattr(docker_start, "ensure_indexed", lambda: None)
    monkeypatch.setattr(docker_start.subprocess, "Popen", fake_popen)

    code = docker_start.run_services()
    assert code == 0
    assert len(started) == 2
    assert "uvicorn" in started[0][0]
    assert "streamlit" in started[1][0]
    assert started[1][1]["API_URL"] == "http://127.0.0.1:8000"
