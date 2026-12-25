"""以模擬瀏覽器驗證批次下載的實際檔案、結束通知與清理順序。"""

import threading
from unittest.mock import Mock

import pytest

import downloader
from downloader import Downloader


@pytest.fixture
def driver(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(downloader, "time", Mock())
    browser = Mock(title="book", page_source="test")
    monkeypatch.setattr(Downloader, "get_driver", lambda self: setattr(self, "driver", browser))
    return browser


@pytest.mark.parametrize("viewer", [True, False], ids=["viewer", "list"])
@pytest.mark.parametrize("outcome", ["error", "success", "cancel", "prepare"])
def test_batch_outcome(tmp_path, driver, viewer, outcome):
    trace = []
    driver.quit.side_effect = lambda: trace.append("quit")
    stop = threading.Event()
    batch = Downloader(
        ["one", "two"], "x=y", ["book", "other"], (800, 600),
        viewer_ids=["1", "2"] if viewer else None,
        progress_reporter=lambda event: trace.append(event["type"]),
        cancel_event=stop,
    )
    batch.check_implementation = Mock()
    batch.login = Mock()
    actions = batch.actions_class = Mock()
    actions.get_sum_page_count.return_value = 2
    actions.get_now_page.return_value = 2
    actions.get_imgdata.return_value = b"page"
    if outcome == "error":
        actions.get_imgdata.side_effect = [b"first", TimeoutError("page")]
    elif outcome == "prepare":
        actions.before_download.side_effect = TimeoutError("prepare")
    elif outcome == "cancel":
        stop.set()

    if outcome in ("error", "prepare"):
        with pytest.raises(TimeoutError):
            batch.download()
        batch.check_implementation.assert_called_once()
        if outcome == "error":
            folder = tmp_path / "downloads" / "book" if viewer else tmp_path / "book"
            assert (folder / "000.png").read_bytes() == b"first"
    else:
        batch.download()
        if outcome == "success":
            assert trace.count("page_progress") == 4

    driver.quit.assert_called_once_with()
    expected = {"cancel": "run_cancelled", "success": "run_finished"}.get(outcome, "run_error")
    assert trace[-2:] == ["quit", expected]
    assert [x for x in trace if x in ("run_finished", "run_error", "run_cancelled")] == [expected]


def test_batch_mismatched_directories_fail(driver):
    events = []
    batch = Downloader(["one"], "x=y", [], (800, 600), progress_reporter=events.append)
    with pytest.raises(ValueError):
        batch.download()
    driver.quit.assert_called_once_with()
    assert [event["type"] for event in events] == ["run_started", "run_error"]


def test_setup_failure_releases_driver(monkeypatch):
    browser = Mock()

    def fail_setup(self):
        self.driver = browser
        raise RuntimeError("setup")

    monkeypatch.setattr(Downloader, "get_driver", fail_setup)
    with pytest.raises(RuntimeError, match="setup"):
        Downloader(["one"], "x=y", ["book"], (800, 600))
    browser.quit.assert_called_once_with()


def test_screenshot_failure_warns_without_masking_page_error(driver, caplog):
    batch = Downloader(["one"], "x=y", ["book"], (800, 600))
    batch.actions_class = Mock()
    error = TimeoutError("page")
    batch.actions_class.get_sum_page_count.side_effect = error
    driver.save_screenshot.return_value = False

    with pytest.raises(TimeoutError) as caught:
        batch.download_book("book")

    assert caught.value is error
    assert any(r.levelname == "WARNING" and "error.png" in r.message for r in caplog.records)
