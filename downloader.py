'''
Main downloader, XU Zhengyi, 2020/05/05
'''
import base64
import logging
import os
import random
import re
import subprocess
import time
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from PIL import ImageOps

import PIL.Image as pil_image
import undetected_chromedriver as uc
from selenium.webdriver.support.ui import WebDriverWait

# DO NOT REMOVE THIS LINE. Used for __subclasses__()
from website_actions import *
from website_actions.abstract_website_actions import WebsiteActions

from manga_env import AUTO_WINDOW, DEFAULT_VIEWER_URL_TEMPLATE, sanitize_download_folder_name
from progress_support import emit_progress
from website_actions.bookwalker_capture import CaptureUnavailable, visible_page_png

CAPTURE_TIMEOUT = 2.0

logging.basicConfig(format='[%(levelname)s](%(name)s) %(asctime)s : %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S', level=logging.INFO)


class DownloadCancelled(Exception):
    """Cooperative cancel requested (e.g. Web UI stop)."""


def detect_chrome_major_version():
    """
    Chrome major version for undetected_chromedriver's version_main.

    When omitted, uc may fetch a driver for the newest Chrome while apt's
    google-chrome-stable is one major behind (e.g. driver 147 vs browser 146),
    causing SessionNotCreatedException.
    """
    for binary in (
        'google-chrome-stable',
        'google-chrome',
        'chromium',
        'chromium-browser',
    ):
        try:
            out = subprocess.check_output(
                [binary, '--version'],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )
        except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            continue
        m = re.search(r'(\d+)\.', out)
        if m:
            major = int(m.group(1))
            logging.info('Detected Chrome major version %s (%s)', major, binary)
            return major

    logging.warning(
        'Could not detect Chrome major version (no chrome/chromium in PATH). '
        'If WebDriver fails with a version mismatch, set uc.Chrome(version_main=...).'
    )
    return None


def _ensure_writable_home_for_uc():
    """
    undetected_chromedriver writes under ~/.local/...; expanduser('~') can be '/' when
    Docker runs as numeric USER without a passwd entry, causing PermissionError on '/.local'.
    """
    try:
        home = Path.home().resolve()
    except (RuntimeError, OSError):
        home = None
    if home is not None and str(home) not in ("", "/") and home.is_dir() and os.access(home, os.W_OK):
        return
    override = (os.environ.get("MANGA_RUNTIME_HOME") or "").strip()
    if override:
        base = Path(override).expanduser().resolve()
    else:
        base = Path.cwd() / ".manga-runtime"
    base.mkdir(parents=True, exist_ok=True)
    os.environ["HOME"] = str(base)


def get_cookie_dict(cookies):
    cookies_split = cookies.split('; ')
    if len(cookies_split) == 1:
        cookies_split = cookies.split(';')
    cookies_dict = {}
    for i in cookies_split:
        if i == '':
            continue
        kv = i.split('=')
        cookies_dict[kv[0]] = '='.join(kv[1:])
    return cookies_dict


def add_cookies(driver, cookies, domain=None, path='/'):
    """
    Inject cookies on the current page. For Bookwalker TW, pass domain='.bookwalker.com.tw'
    so session cookies are visible on pcreader.bookwalker.com.tw (not only www).
    """
    for i in cookies:
        payload = {'name': i, 'value': cookies[i], 'path': path}
        if domain:
            payload['domain'] = domain
        driver.add_cookie(payload)


class Downloader:
    '''
    Main download class
    '''

    def __init__(
            self, manga_url, cookies, imgdir, res, sleep_time=2, loading_wait_time=20,
            cut_image=None, file_name_prefix='', number_of_digits=3, start_page=None,
            end_page=None, viewer_ids=None, viewer_url_template=None,
            progress_reporter=None,
            cancel_event=None,
    ):
        self._viewer_ids = None
        self._viewer_url_template = DEFAULT_VIEWER_URL_TEMPLATE
        if viewer_ids is not None and len(viewer_ids) > 0:
            cleaned = [str(x).strip() for x in viewer_ids if str(x).strip()]
            if not cleaned:
                raise ValueError("viewer_ids must contain at least one id")
            self._viewer_ids = cleaned
            self.manga_url = []
            self.imgdir = []
            if viewer_url_template:
                self._viewer_url_template = viewer_url_template
        else:
            self.manga_url = manga_url
            self.imgdir = imgdir

        self.cookies = get_cookie_dict(cookies)
        self._capture = None
        self.auto_resolution = res == "auto"
        self.res = AUTO_WINDOW if self.auto_resolution else res
        self.sleep_time = sleep_time
        self.loading_wait_time = loading_wait_time
        self.cut_image = cut_image
        self.file_name_model = '/'
        if len(file_name_prefix) != 0:
            self.file_name_model += file_name_prefix + '_'

        self.file_name_model += '%%0%dd.png' % number_of_digits
        self.start_page = start_page - 1 if start_page and start_page > 0 else 0
        self.end_page = end_page
        self.image_box = None
        self._progress_reporter = progress_reporter
        self._cancel_event = cancel_event

        try:
            self.init_function()
        except BaseException:
            self._quit_after_failure()
            raise

    def _check_cancel(self):
        if self._cancel_event and self._cancel_event.is_set():
            raise DownloadCancelled()

    def check_implementation(self, this_manga_url):
        is_implemented_website = False
        for temp_actions_class in WebsiteActions.__subclasses__():
            if temp_actions_class.check_url(this_manga_url):
                is_implemented_website = True
                self.actions_class = temp_actions_class()
                logging.info('Find action class, use %s class.',
                             self.actions_class.get_class_name())
                break

        if not is_implemented_website:
            logging.error('This website has not been added...')
            raise NotImplementedError

    def str_to_data_uri(self, str):
        return ("data:text/plain;charset=utf-8;base64,%s" %
                base64.b64encode(bytes(str, 'utf-8')).decode('ascii'))

    def get_driver(self):
        _ensure_writable_home_for_uc()
        option = uc.ChromeOptions()
        option.set_capability('unhandledPromptBehavior', 'accept')
        option.add_argument('--high-dpi-support=1')
        option.add_argument('--device-scale-factor=1')
        option.add_argument('--force-device-scale-factor=1')
        chrome_major = detect_chrome_major_version()
        # Align UA major with installed Chrome; mismatches (e.g. UA 122 vs browser 146) may break reader JS.
        ua_major = chrome_major if chrome_major is not None else 122
        option.add_argument(
            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/%d.0.0.0 Safari/537.36' % ua_major
        )
        option.add_argument("--app=%s" % self.str_to_data_uri('Manga_downloader'))
        # Classic --headless is easy to fingerprint; Chrome 109+ supports --headless=new (closer to real).
        headless_env = os.environ.get('MANGA_HEADLESS', 'new').strip().lower()
        if headless_env in ('0', 'false', 'no', 'off'):
            logging.info('Headless disabled (MANGA_HEADLESS=%s); requires a display (e.g. local, or xvfb).', headless_env)
        elif headless_env == 'old':
            option.add_argument('--headless')
            logging.info('Using legacy --headless (MANGA_HEADLESS=old)')
        else:
            option.add_argument('--headless=new')
            logging.info('Using --headless=new (set MANGA_HEADLESS=old or 0 to change)')
        # Docker / Linux: default /dev/shm is tiny; Chrome tab crashes without these.
        option.add_argument('--no-sandbox')
        option.add_argument('--disable-dev-shm-usage')
        option.add_argument('--disable-gpu')
        if chrome_major is not None:
            self.driver = uc.Chrome(options=option, version_main=chrome_major)
        else:
            self.driver = uc.Chrome(options=option)
        self.driver.set_window_size(self.res[0], self.res[1])
        viewport_dimensions = self.driver.execute_script("return [window.innerWidth, window.innerHeight];")
        logging.info('Viewport dimensions %s', viewport_dimensions)
        self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
              Object.defineProperty(navigator, 'webdriver', {
                get: () => false
              })
              window.navigator.chrome = undefined;
              Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en'],
              });
              Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5],
              });
              const originalQuery = window.navigator.permissions.query;
              window.navigator.permissions.query = (parameters) => (
                parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
              );
            """
        })

    def init_function(self):
        if self.cut_image is not None and self.cut_image != 'dynamic':
            self.left, self.upper, self.right, self.lower = self.cut_image
        self.get_driver()
        random.seed()

    def login(self):
        logging.info('Login...')
        driver = self.driver
        driver.get(self.actions_class.login_url)
        driver.delete_all_cookies()
        cookie_domain = getattr(self.actions_class, 'cookie_domain', None)
        if cookie_domain:
            logging.info(
                'Using cookie domain %s (reader may load on another subdomain).',
                cookie_domain,
            )
        add_cookies(driver, self.cookies, domain=cookie_domain)
        logging.info('Login finished...')

    def prepare_download(self, this_image_dir, this_manga_url):
        if not os.path.isdir(this_image_dir):
            os.mkdir(this_image_dir)
        logging.info('Loading Book page...')
        driver = self.driver
        driver.get(this_manga_url)
        logging.info('Book page Loaded...')
        logging.info('Preparing for downloading...')
        time.sleep(self.loading_wait_time)

    @contextmanager
    def _book_capture(self):
        factory = getattr(type(self.actions_class), "capture_factory", None)
        if not self.auto_resolution or not factory:
            yield
            return
        self._capture = factory(self.driver)
        try:
            self._install_error = None
            try:
                self._capture.install()
            except CaptureUnavailable as error:
                self._install_error = error.reason
            yield
        finally:
            capture, self._capture = self._capture, None
            try:
                capture.close()
            except Exception:
                logging.warning("清理閱讀器觀測器失敗")

    def _move_to_page(self, index):
        if self._capture:
            self._page_error = self._install_error
            try:
                self._capture.begin(index + 1)
            except CaptureUnavailable as error:
                self._page_error = error.reason
        self.actions_class.move_to_page(self.driver, index)

    def _page_bytes(self, page):
        if not self._capture:
            return self.actions_class.get_imgdata(self.driver, page)

        def on_page(driver):
            self._check_cancel()
            return self.actions_class.get_now_page(driver) == page

        WebDriverWait(self.driver, 300).until(on_page)
        deadline = time.monotonic() + CAPTURE_TIMEOUT
        while True:
            self._check_cancel()
            if not self._page_error:
                try:
                    return self._capture.read(page)
                except CaptureUnavailable as error:
                    reason = error.reason
            else:
                reason = self._page_error

            self._check_cancel()
            if self._page_error or time.monotonic() >= deadline:
                try:
                    data = visible_page_png(self.driver, page)
                except CaptureUnavailable:
                    if time.monotonic() >= deadline:
                        raise
                else:
                    logging.warning("第 %d 頁自動擷取失敗（%s），改用可見畫布", page, reason)
                    return data
            time.sleep(0.1)

    def download_book(self, this_image_dir, skip_before_download=False, progress_book_id=None):
        driver = self.driver
        logging.info('Run before downloading...')
        if not skip_before_download:
            self.actions_class.before_download(driver)
        logging.info('Start download...')
        try:
            page_count = self.actions_class.get_sum_page_count(driver)
            logging.info('Has %d pages.', page_count)
            end_page = page_count
            if self.end_page and self.end_page <= page_count:
                end_page = self.end_page
            self._move_to_page(self.start_page)

            time.sleep(self.sleep_time)

            for i in range(self.start_page, end_page):
                self._check_cancel()
                self.actions_class.wait_loading(driver)
                image_data = self._page_bytes(i + 1)
                self._check_cancel()
                with open(this_image_dir + self.file_name_model % i, 'wb') as img_file:
                    if self.cut_image is None:
                        img_file.write(image_data)
                    elif self.cut_image == "dynamic":
                        org_img = pil_image.open(BytesIO(image_data))
                        if self._capture or self.image_box is None:
                            org_img.load()
                            invert_im = org_img.convert("RGB")
                            invert_im = ImageOps.invert(invert_im)
                            self.image_box = invert_im.getbbox()
                        org_img.crop(self.image_box).save(img_file, format='PNG')
                    else:
                        org_img = pil_image.open(BytesIO(image_data))
                        width, height = org_img.size
                        org_img.crop(
                            (self.left, self.upper, width - self.right, height - self.lower)).save(img_file, format='PNG')

                logging.info('Page %d Downloaded', i + 1)
                emit_progress(
                    self._progress_reporter,
                    {
                        "type": "page_progress",
                        "viewer_id": progress_book_id if progress_book_id is not None else "",
                        "page": i + 1,
                        "total_pages": page_count,
                    },
                )
                if i == page_count - 1:
                    logging.info('Finished.')
                    self.image_box = None
                    return

                self._move_to_page(i + 1)

                WebDriverWait(driver, 300).until_not(
                    lambda x: self.actions_class.get_now_page(x) == i + 1)

                time.sleep(self.sleep_time + random.random() * 2)
        except DownloadCancelled:
            raise
        except Exception:
            logging.error("下載頁面失敗，請檢查 error.html 與 error.png")
            try:
                with open("error.html", "w", encoding="utf-8") as err_source:
                    err_source.write(driver.page_source)
            except Exception:
                logging.warning("無法儲存 error.html")
            try:
                saved = driver.save_screenshot("./error.png")
            except Exception:
                saved = False
            if not saved:
                logging.warning("無法儲存 error.png")
            self.image_box = None
            raise

    def _download_one_viewer_id(self, book_index, viewer_id):
        """Open viewer URL from template, resolve title folder, then download pages."""
        url = self._viewer_url_template.format(id=viewer_id)
        self.check_implementation(url)
        if book_index == 0:
            self.login()

        with self._book_capture():
            self._download_viewer_pages(book_index, viewer_id, url)

    def _download_viewer_pages(self, book_index, viewer_id, url):
        driver = self.driver
        logging.info("Starting viewer id %s", viewer_id)
        driver.get(url)
        logging.info('Book page Loaded...')
        logging.info('Preparing for downloading...')
        time.sleep(self.loading_wait_time)

        self.actions_class.before_download(driver)

        raw_title = driver.title
        if not (raw_title or "").strip():
            raw_title = driver.execute_script("return document.title") or ""

        folder_name = sanitize_download_folder_name(raw_title, viewer_id)
        this_image_dir = os.path.join("downloads", folder_name)
        if not os.path.isdir(this_image_dir):
            os.makedirs(this_image_dir)

        logging.info("Resolved download dir: %s", this_image_dir)
        emit_progress(
            self._progress_reporter,
            {
                "type": "book_started",
                "viewer_id": str(viewer_id),
                "index": book_index,
                "title": (raw_title or "").strip() or None,
            },
        )
        self.download_book(
            this_image_dir,
            skip_before_download=True,
            progress_book_id=str(viewer_id),
        )

    def _quit_after_failure(self):
        """清理失敗時保留原本的下載例外或取消結果。"""
        driver = getattr(self, "driver", None)
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                logging.warning("清理瀏覽器失敗")

    def download(self):
        try:
            try:
                self._download_batch()
            except BaseException:
                self._quit_after_failure()
                raise
            else:
                self.driver.quit()
        except DownloadCancelled:
            emit_progress(self._progress_reporter, {"type": "run_cancelled", "ok": False})
        except Exception as err:
            emit_progress(self._progress_reporter, {"type": "run_error", "message": str(err)[:500]})
            raise
        else:
            emit_progress(self._progress_reporter, {"type": "run_finished", "ok": True})

    def _download_batch(self):
        total_books = (
            len(self._viewer_ids)
            if self._viewer_ids
            else len(self.manga_url)
        )
        emit_progress(
            self._progress_reporter,
            {"type": "run_started", "total_books": max(1, total_books)},
        )
        self._check_cancel()
        if self._viewer_ids:
            for i, vid in enumerate(self._viewer_ids):
                self._check_cancel()
                self._download_one_viewer_id(i, vid)
                logging.info("Finished download manga %d, viewer id: %s", i + 1, vid)
                time.sleep(2)
            return

        total_manga = len(self.manga_url)
        if total_manga != len(self.imgdir):
            raise ValueError("漫畫網址與輸出目錄的數量不符")

        for i in range(total_manga):
            self._check_cancel()
            t_manga_url = self.manga_url[i]
            t_img_dir = self.imgdir[i]
            self.check_implementation(t_manga_url)
            if i == 0:
                self.login()
            logging.info("Starting download manga %d, imgdir: %s",
                         i + 1, t_img_dir)
            emit_progress(
                self._progress_reporter,
                {
                    "type": "book_started",
                    "viewer_id": "",
                    "index": i,
                    "title": t_img_dir,
                },
            )
            with self._book_capture():
                self.prepare_download(t_img_dir, t_manga_url)
                self.download_book(t_img_dir, progress_book_id=t_img_dir)
            logging.info("Finished download manga %d, imgdir: %s",
                         i + 1, t_img_dir)
            time.sleep(2)
