"""web_app — FastAPI TestClient（需已安裝 fastapi）。"""

import json
import os
import threading
import time
import uuid
from unittest.mock import patch

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient


def _write_minimal_env(path):
    path.write_text(
        "MANGA_COOKIES=a=b\n"
        "MANGA_RES=1445x2048\n"
        "MANGA_SLEEP_TIME=1\n"
        "MANGA_IDS=1\n",
        encoding="utf-8",
    )


def test_get_root_serves_index(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    client = TestClient(web_app.app)
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")
    assert b"Manga_downloader" in r.content
    assert b"/static/i18n.js" in r.content
    assert b"data-i18n" in r.content


def test_api_get_env_masks_cookie(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")

    client = TestClient(web_app.app)
    r = client.get("/api/env")
    assert r.status_code == 200
    assert r.json()["MANGA_COOKIES"] == "***masked***"


def test_api_put_env_updates_and_validates(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")

    client = TestClient(web_app.app)
    r = client.put(
        "/api/env",
        json={"MANGA_RES": "800x600", "MANGA_SLEEP_TIME": "1.5"},
    )
    assert r.status_code == 200
    text = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "MANGA_RES=800x600" in text
    assert "MANGA_SLEEP_TIME=1.5" in text


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    import web_app

    path = tmp_path / ".env"
    monkeypatch.setattr(web_app, "ENV_PATH", path)
    with patch.dict(os.environ, clear=True):
        yield path


@pytest.mark.parametrize("existing", [True, False], ids=["existing", "first"])
def test_invalid_save_preserves_state(env_file, existing):
    import web_app

    body = {"MANGA_IDS": "2"}
    if existing:
        _write_minimal_env(env_file)
        old = web_app.load_manga_config(str(env_file))
        original = env_file.read_bytes()
        body["MANGA_RES"] = "bad"

    before = dict(os.environ)
    with TestClient(web_app.app) as client:
        result = client.put("/api/env", json=body)

    assert result.status_code == 400
    assert set(env_file.parent.iterdir()) == ({env_file} if existing else set())
    assert dict(os.environ) == before
    if existing:
        assert env_file.read_bytes() == original
        assert web_app.load_manga_config(str(env_file)) == old


def test_valid_partial_save_preserves_cookie_and_comments(env_file):
    import web_app

    _write_minimal_env(env_file)
    with env_file.open("a", encoding="utf-8") as f:
        f.write("# keep\nEXTRA_TEST_KEY=kept\n")
    os.environ["MANGA_IDS"] = "old"
    os.environ["ONLY_IN_PROCESS"] = "local"
    body = {
        "MANGA_IDS": "2,3",
        "MANGA_COOKIES": "***masked***",
        "MANGA_HEADLESS": "old",
    }
    with TestClient(web_app.app) as client:
        result = client.put("/api/env", json=body)
        assert result.status_code == 200
        assert result.json() == {"ok": True}
        assert client.get("/api/env").json()["MANGA_COOKIES"] == "***masked***"

    text = env_file.read_text(encoding="utf-8")
    assert "# keep\nEXTRA_TEST_KEY=kept" in text
    assert "MANGA_COOKIES=a=b" in text
    assert "ONLY_IN_PROCESS" not in text
    assert os.environ["MANGA_IDS"] == "2,3"
    assert os.environ["MANGA_HEADLESS"] == "old"
    assert web_app.load_manga_config(str(env_file)).viewer_ids == ["2", "3"]


def test_save_uses_process_cookie_without_writing_it(env_file):
    import web_app

    os.environ["MANGA_COOKIES"] = "session=example"
    body = {"MANGA_IDS": "2", "MANGA_RES": "800x600", "MANGA_SLEEP_TIME": "1"}
    with TestClient(web_app.app) as client:
        result = client.put("/api/env", json=body)

    assert result.status_code == 200
    assert "MANGA_COOKIES" not in env_file.read_text(encoding="utf-8")
    assert web_app.load_manga_config(str(env_file)).cookies == "session=example"


def test_replace_failure_preserves_state(env_file, monkeypatch):
    import web_app

    _write_minimal_env(env_file)
    web_app.load_manga_config(str(env_file))
    original = env_file.read_bytes()
    before = dict(os.environ)

    def fail_replace(src, dst):
        raise OSError("模擬檔案替換失敗")

    monkeypatch.setattr("env_store.os.replace", fail_replace)
    with TestClient(web_app.app, raise_server_exceptions=False) as client:
        result = client.put("/api/env", json={"MANGA_IDS": "2"})

    assert result.status_code == 500
    assert env_file.read_bytes() == original
    assert dict(os.environ) == before
    assert set(env_file.parent.iterdir()) == {env_file}


def test_api_download_start_conflict(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")
    monkeypatch.setattr(web_app, "_active_job_id", "existing")

    client = TestClient(web_app.app)
    r = client.post("/api/download/start")
    assert r.status_code == 409


def test_manga_id_from_url_appended(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")
    client = TestClient(web_app.app)
    body = {
        "url": "https://www.bookwalker.com.tw/browserViewer/999/read",
        "MANGA_IDS": "1",
        "MANGA_VIEWER_URL_TEMPLATE": "",
    }
    r = client.post("/api/env/manga-id-from-url", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["result"] == "appended"
    assert data["manga_ids"] == "1,999"
    assert data["parsed_id"] == "999"


def test_manga_id_from_url_duplicate(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")
    client = TestClient(web_app.app)
    body = {
        "url": "https://www.bookwalker.com.tw/browserViewer/1/read",
        "MANGA_IDS": "1",
        "MANGA_VIEWER_URL_TEMPLATE": "",
    }
    r = client.post("/api/env/manga-id-from-url", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["result"] == "duplicate"
    assert data["manga_ids"] == "1"


def test_manga_id_from_url_bad_url(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")
    client = TestClient(web_app.app)
    r = client.post(
        "/api/env/manga-id-from-url",
        json={"url": "https://wrong.example/nope", "MANGA_IDS": "1", "MANGA_VIEWER_URL_TEMPLATE": ""},
    )
    assert r.status_code == 400


def test_api_download_stop_unknown_job(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")
    monkeypatch.setattr(web_app, "_active_job_id", None)

    client = TestClient(web_app.app)
    r = client.post("/api/download/stop", json={"job_id": str(uuid.uuid4())})
    assert r.status_code == 404


def test_api_download_stop_triggers_cancel_and_releases_active(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")

    holder = {}
    started = threading.Event()

    def fake_run(dotenv_path, progress_reporter=None, cancel_event=None):
        assert cancel_event is not None
        holder["ev"] = cancel_event
        progress_reporter({"type": "run_started", "total_books": 1})
        started.set()
        cancel_event.wait(timeout=5)
        progress_reporter({"type": "run_cancelled", "ok": False})

    monkeypatch.setattr("download_runner.run_download_from_dotenv", fake_run)

    client = TestClient(web_app.app)
    r = client.post("/api/download/start")
    assert r.status_code == 200
    job_id = r.json()["job_id"]
    assert started.wait(timeout=2)

    r2 = client.post("/api/download/stop", json={"job_id": job_id})
    assert r2.status_code == 200
    assert r2.json() == {"ok": True}
    assert holder["ev"].is_set()

    for _ in range(100):
        if web_app._active_job_id is None:
            break
        time.sleep(0.05)
    assert web_app._active_job_id is None


def test_sse_stream_ends_on_run_cancelled(tmp_path, monkeypatch):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(tmp_path / ".env")

    started = threading.Event()

    def fake_run(dotenv_path, progress_reporter=None, cancel_event=None):
        progress_reporter({"type": "run_started", "total_books": 1})
        started.set()
        cancel_event.wait(timeout=5)
        progress_reporter({"type": "run_cancelled", "ok": False})

    monkeypatch.setattr("download_runner.run_download_from_dotenv", fake_run)

    client = TestClient(web_app.app)
    r = client.post("/api/download/start")
    assert r.status_code == 200
    job_id = r.json()["job_id"]
    assert started.wait(timeout=2)

    saw_cancelled = threading.Event()

    def consume():
        with client.stream("GET", "/api/download/stream/%s" % job_id) as resp:
            assert resp.status_code == 200
            for line in resp.iter_lines():
                if not line:
                    continue
                if isinstance(line, (bytes, bytearray)):
                    line = line.decode("utf-8")
                if line.startswith("data: "):
                    payload = json.loads(line[6:])
                    if payload.get("type") == "run_cancelled":
                        saw_cancelled.set()
                        break

    th = threading.Thread(target=consume, daemon=True)
    th.start()
    time.sleep(0.1)
    rstop = client.post("/api/download/stop", json={"job_id": job_id})
    assert rstop.status_code == 200
    th.join(timeout=5)
    assert saw_cancelled.is_set()


@pytest.mark.parametrize("terminal", [
    {"type": "run_error", "message": "first"},
    {"type": "run_finished", "ok": True},
    {"type": "run_cancelled", "ok": False},
])
def test_terminal_after_release(tmp_path, monkeypatch, terminal):
    import web_app

    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(web_app.ENV_PATH)
    ready, finish = threading.Event(), threading.Event()

    def run(path, progress_reporter, cancel_event):
        progress_reporter({"type": "run_started", "total_books": 1})
        progress_reporter(terminal)
        ready.set()
        assert finish.wait(5)
        if terminal["type"] == "run_error":
            raise RuntimeError("first")

    monkeypatch.setattr("download_runner.run_download_from_dotenv", run)
    with TestClient(web_app.app) as client:
        job = client.post("/api/download/start").json()["job_id"]
        q = web_app._job_queues[job]
        try:
            assert ready.wait(3)
            assert q.get(timeout=2)["type"] == "run_started"
            # 工作尚未返回，只有一般進度可見。
            premature = not q.empty()
            assert client.post("/api/download/start").status_code == 409
        finally:
            finish.set()

        response = client.get("/api/download/stream/" + job)
        events = [json.loads(s[6:]) for s in response.text.splitlines() if s.startswith("data: ")]
        assert not premature
        assert events == [{"job_id": job, **terminal}]
        assert q.empty()
        assert job not in web_app._job_cancel_events

        retry = client.post("/api/download/start")
        assert retry.status_code == 200
        new_job = retry.json()["job_id"]
        assert new_job != job
        client.get("/api/download/stream/" + new_job)


def test_auto_resolution_roundtrip(tmp_path, monkeypatch):
    import web_app

    path = tmp_path / ".env"
    monkeypatch.setattr(web_app, "ENV_PATH", path)
    _write_minimal_env(path)
    client = TestClient(web_app.app)
    assert client.put("/api/env", json={"MANGA_RES": "auto"}).status_code == 200
    assert client.get("/api/env").json()["MANGA_RES"] == "auto"
    saved = path.read_bytes()
    assert client.put("/api/env", json={"MANGA_RES": "autoX"}).status_code == 400
    assert path.read_bytes() == saved


def test_resolution_help():
    import web_app

    client = TestClient(web_app.app)
    html = client.get("/").text
    assert 'name="MANGA_RES"' in html
    assert "auto" in html.split('data-i18n="env.res">')[1].split("<")[0]
    labels = [line for line in client.get("/static/i18n.js").text.splitlines() if '"env.res"' in line]
    assert len(labels) == 2
    assert all("auto" in label and "BookWalker" in label for label in labels)
