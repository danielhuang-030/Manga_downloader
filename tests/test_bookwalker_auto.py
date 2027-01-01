"""以替身驗證兩種下載入口、觀測器生命週期及逐頁回退。"""
import threading
from unittest.mock import Mock, call

import pytest

import downloader
from downloader import Downloader
from website_actions.bookwalker_capture import BookwalkerCapture


@pytest.fixture
def batch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    driver = Mock(title="book", page_source="html")
    monkeypatch.setattr(downloader, "time", Mock(monotonic=lambda: 0))
    monkeypatch.setattr(Downloader, "get_driver", lambda self: setattr(self, "driver", driver))
    observer = Mock()
    observer.read.side_effect = lambda n: bytes([n])
    for name in ("install", "begin", "read", "close"):
        monkeypatch.setattr(BookwalkerCapture, name, getattr(observer, name))

    def create(host="bookwalker.com.tw", viewer=False, res="auto", **kwargs):
        events = []
        url = "https://" + host + "/{id}"
        dl = Downloader([url.format(id=1)], "a=b", ["book"], res,
                        viewer_ids=["1"] if viewer else None, viewer_url_template=url,
                        cancel_event=threading.Event(), progress_reporter=events.append, **kwargs)
        dl.login = Mock()
        dl.check_implementation(url)
        site = dl.actions_class
        dl.check_implementation = Mock()
        site.get_sum_page_count = Mock(return_value=3)
        site.before_download = Mock()
        site.wait_loading = Mock()
        site.move_to_page = Mock(side_effect=lambda d, i: setattr(d, "page", i + 1))
        site.get_now_page = lambda d: d.page
        site.get_imgdata = Mock(return_value=b"legacy")
        return dl, observer, tmp_path / ("downloads/book" if viewer else "book"), events
    return create


@pytest.mark.parametrize("host", ["bookwalker.com.tw", "bookwalker.jp"])
@pytest.mark.parametrize("viewer", [False, True])
def test_book_scope(batch, host, viewer):
    dl, observer, folder, events = batch(host, viewer)
    trace = Mock()
    trace.attach_mock(dl.login, "login")
    trace.attach_mock(observer, "observer")
    trace.attach_mock(dl.driver.get, "get")
    trace.attach_mock(dl.actions_class.before_download, "before")
    dl.download()
    assert [c[0] for c in trace.mock_calls[:4]] == ["login", "observer.install", "get", "before"]
    assert observer.begin.call_args_list == observer.read.call_args_list == [call(1), call(2), call(3)]
    observer.close.assert_called_once()
    assert [p.read_bytes() for p in sorted(folder.glob("*.png"))] == [b"\x01", b"\x02", b"\x03"]


def test_partial(batch):
    dl, observer, folder, _ = batch(start_page=3, end_page=3)
    dl.download()
    observer.read.assert_called_once_with(3)
    assert (folder / "002.png").exists()


@pytest.mark.parametrize("host", ["cmoa.jp/bib/speedreader", "takeshobo.co.jp/manga/", "bookwalker.jp", "bookwalker.com.tw"])
def test_legacy(batch, host):
    for res in ([(800, 600)] if host.startswith("bookwalker") else ["auto", (800, 600)]):
        dl, observer, folder, _ = batch(host, res=res)
        dl.download()
        observer.install.assert_not_called()
        assert (folder / "000.png").read_bytes() == b"legacy"


@pytest.mark.parametrize("stage", ["install", "begin", "read"])
def test_page_recovery(batch, monkeypatch, caplog, stage):
    from website_actions.bookwalker_capture import CaptureUnavailable

    dl, obs, folder, events = batch()
    failure = CaptureUnavailable("無完整頁面")
    if stage == "install":
        obs.install.side_effect = failure
    elif stage == "begin":
        obs.begin.side_effect = [None, failure, None]
    else:
        obs.read.side_effect = [bytes([1]), failure, bytes([3])]
    monkeypatch.setattr(downloader, "CAPTURE_TIMEOUT", 0)
    fallback = Mock(return_value=b"fallback")
    monkeypatch.setattr(downloader, "visible_page_png", fallback)
    dl.download()
    assert (folder / "001.png").read_bytes() == b"fallback"
    assert (folder / "002.png").read_bytes() == (b"fallback" if stage == "install" else b"\x03")
    assert [e["type"] for e in events].count("page_progress") == 3
    assert caplog.text.count("無完整頁面") == (3 if stage == "install" else 1)
    assert events[-1]["type"] == "run_finished"


@pytest.mark.parametrize("cancel", [False, True])
def test_abort(batch, monkeypatch, cancel):
    from website_actions.bookwalker_capture import CaptureUnavailable

    dl, obs, folder, events = batch()
    monkeypatch.setattr(downloader, "CAPTURE_TIMEOUT", 0)
    monkeypatch.setattr(downloader, "visible_page_png", Mock(side_effect=ValueError("錯頁")))

    def read(n):
        if n == 1:
            return b"first"
        if cancel:
            dl._cancel_event.set()
        raise CaptureUnavailable("逾時")
    obs.read.side_effect = read
    if cancel:
        dl.download()
    else:
        with pytest.raises(ValueError, match="錯頁"):
            dl.download()
    assert [p.name for p in folder.glob("*.png")] == ["000.png"]
    assert events[-1]["type"] == ("run_cancelled" if cancel else "run_error")
    obs.close.assert_called_once()
    dl.driver.quit.assert_called_once()


def test_book_cleanup_and_site_change(batch):
    dl, observer, folder, _ = batch()
    dl.manga_url.extend(["https://bookwalker.jp/2", "https://www.cmoa.jp/bib/speedreader/1"])
    dl.imgdir.extend(["book2", "book3"])
    legacy = Mock(spec=["before_download", "get_sum_page_count", "wait_loading", "get_imgdata", "move_to_page"])
    legacy.get_sum_page_count.return_value = 1
    legacy.get_imgdata.return_value = b"legacy"
    dl.check_implementation.side_effect = lambda url: (
        setattr(dl, "actions_class", legacy) if "cmoa" in url else None
    )
    dl.download()
    assert [c[0] for c in observer.mock_calls if c[0] in ("install", "close")] == [
        "install", "close", "install", "close"
    ]
    assert (folder.parent / "book3" / "000.png").read_bytes() == b"legacy"


@pytest.mark.parametrize("crop", ["dynamic", (1, 1, 1, 1)])
def test_crop_compat(batch, crop):
    import io
    from PIL import Image

    dl, obs, folder, _ = batch(cut_image=crop, file_name_prefix="book")
    img = Image.new("RGB", (10, 10), "white")
    img.paste("red", (1, 1, 9, 9))
    png = io.BytesIO()
    img.save(png, format="PNG")
    obs.read.side_effect = lambda page: png.getvalue()
    dl.download()
    for i in range(3):
        with Image.open(folder / f"book_{i:03}.png") as output:
            assert output.size == (8, 8)
            assert output.getpixel((0, 0)) == (255, 0, 0)


def test_late_fallback(batch, monkeypatch):
    from website_actions.bookwalker_capture import CaptureUnavailable

    dl, obs, folder, _ = batch(end_page=1)
    obs.install.side_effect = CaptureUnavailable("未安裝")
    fallback = Mock(side_effect=[CaptureUnavailable("尚未換頁"), b"new"])
    monkeypatch.setattr(downloader, "visible_page_png", fallback)
    dl.download()
    assert (folder / "000.png").read_bytes() == b"new"


def test_mixed_crop(batch):
    import io
    from PIL import Image

    dl, obs, folder, _ = batch(cut_image="dynamic")
    sizes = [(100, 160), (144, 204), (80, 120)]
    def read(n):
        out = io.BytesIO()
        Image.new("RGB", sizes[n-1], "red").save(out, "PNG")
        return out.getvalue()
    obs.read.side_effect = read
    dl.download()
    for i, size in enumerate(sizes):
        with Image.open(folder / f"{i:03}.png") as image:
            assert image.size == size


def test_cleanup_does_not_mask_cancel(batch):
    dl, obs, _, events = batch()
    obs.read.side_effect = downloader.DownloadCancelled()
    obs.close.side_effect = ConnectionError()
    dl.download()
    assert events[-1]["type"] == "run_cancelled"
