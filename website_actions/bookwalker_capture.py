"""BookWalker 自動模式的單書觀測與頁面驗證。"""
import base64
import hashlib
import logging
import secrets
from io import BytesIO
from pathlib import Path

from PIL import Image
from selenium.common.exceptions import WebDriverException

_HOST_CHECK = r"/(^|\.)bookwalker\.(com\.tw|jp)$/.test(location.hostname)"
_SCRIPT = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")


class CaptureUnavailable(Exception):
    """可安全回退的擷取錯誤。"""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def _png(data):
    if not data:
        raise CaptureUnavailable("無完整頁面")
    if not isinstance(data, list) or len(data) != 3 or not isinstance(data[2], str):
        raise CaptureUnavailable("無效的畫布資料")
    width, height, url = data
    try:
        raw = base64.b64decode(url.split(",", 1)[1], validate=True)
        with Image.open(BytesIO(raw)) as image:
            if image.format != "PNG" or image.size != (width, height):
                raise CaptureUnavailable("畫布尺寸不符")
            image.load()
        return raw
    except (ValueError, IndexError, OSError):
        raise CaptureUnavailable("無效的 PNG") from None


# 只保留翻頁前的內容摘要。觀測器安裝失敗時也能檢查回退畫布。
_VISIBLE = """
    const page = Number(document.querySelector("#pageSliderCounter")?.textContent.split("/")[0]);
    const targets = Array.from(document.querySelectorAll(".currentScreen canvas"))
        .filter(c => c.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})
            && c.clientWidth && c.clientHeight);
    const canvas = targets.length === 1 ? targets[0] : null;
    const [requested, before] = arguments;
    if (before) window.__mangaPrevious = {requested};
    if (before && page === requested) {
        window.__mangaPrevious.initial = true;
        return;
    }
    if (!canvas || (!before && page !== requested)) return null;
    const url = canvas.toDataURL("image/png");
    let signature = 0;
    for (let i=0; i<url.length; i++)
        signature = (Math.imul(31, signature) + url.charCodeAt(i)) | 0;
    if (before) {
        window.__mangaPrevious.signature = signature;
        return;
    }
    const previous = window.__mangaPrevious;
    if (previous?.requested !== requested) return null;
    const changed = previous.signature !== undefined && previous.signature !== signature;
    if (!previous.initial && !changed && !window.__mangaPage?.repainted(requested, canvas))
        return null;
    return [canvas.width, canvas.height, url];
"""


def visible_page_png(driver, page):
    """回退時重新核對當頁，拒絕尚未換圖的畫布。"""
    try:
        return _png(driver.execute_script(_VISIBLE, page, False))
    except WebDriverException:
        raise CaptureUnavailable("無法讀取當頁畫布") from None


class BookwalkerCapture:
    """在導覽前註冊，並於當前閱讀器框架讀取。"""

    def __init__(self, driver):
        self.driver = driver
        self.token = secrets.token_hex(16)
        self.registration = None
        self.last_source = None

    def install(self):
        script = _SCRIPT.replace("__HOST_CHECK__", _HOST_CHECK).replace("__TOKEN__", self.token)
        try:
            self.registration = self.driver.execute_cdp_cmd(
                "Page.addScriptToEvaluateOnNewDocument", {"source": script}
            )["identifier"]
        except WebDriverException:
            raise CaptureUnavailable("無法安裝觀測器") from None

    def _call(self, method, page=None):
        try:
            return self.driver.execute_script("""
                const observer = window.__mangaPage;
                if (observer?.token !== arguments[0]) return null;
                return observer[arguments[1]](arguments[2]);
            """, self.token, method, page)
        except WebDriverException:
            raise CaptureUnavailable("畫布不可讀") from None

    def begin(self, page):
        try:
            self.driver.execute_script(_VISIBLE, page, True)
        except WebDriverException:
            raise CaptureUnavailable("無法確認翻頁前畫布") from None
        self._call("begin", page)

    def read(self, page):
        data = _png(self._call("read", page))
        digest = hashlib.sha256(data).digest()
        if self.last_source and self.last_source[0] != page and self.last_source[1] == digest:
            raise CaptureUnavailable("來源與前頁相同")
        self.last_source = (page, digest)
        return data

    def close(self):
        if self.registration is None:
            return
        try:
            self._call("close")
        except CaptureUnavailable:
            logging.warning("無法清除本頁觀測器")
        try:
            self.driver.execute_cdp_cmd("Page.removeScriptToEvaluateOnNewDocument",
                                        {"identifier": self.registration})
        except WebDriverException:
            logging.warning("無法移除閱讀器觀測器")
