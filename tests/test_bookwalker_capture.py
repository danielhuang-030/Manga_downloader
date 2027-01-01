"""以隔離的 Chrome 頁面檢查畫布來源、頁序及回退。"""
import io
import os
import shutil
from urllib.parse import quote

import pytest
from PIL import Image
from selenium import webdriver
from selenium.webdriver.chrome.service import Service


@pytest.fixture(scope="module")
def chrome():
    path = os.getenv("CHROMEDRIVER") or shutil.which("chromedriver")
    if not path:
        pytest.skip("需設定相容的 CHROMEDRIVER")
    options = webdriver.ChromeOptions()
    for arg in ("--headless=new", "--disable-dev-shm-usage", "--no-sandbox"):
        options.add_argument(arg)
    with webdriver.Chrome(service=Service(path), options=options) as driver:
        yield driver


HTML = """
<span id="pageSliderCounter">1/3</span>
<div class="currentScreen"><canvas id="out" width="320" height="480"></canvas></div>
<canvas hidden id="other"></canvas>
<script>
const src=document.createElement('canvas'), pen=out.getContext('2d');
function paint(color,w=1444,h=2048,target=out){
  src.width=w;src.height=h;
  const ctx=src.getContext('2d');ctx.fillStyle=color;ctx.fillRect(0,0,w,h);
  const scale=Math.min(320/w,480/h);
  target.getContext('2d').drawImage(src,0,0,w,h,0,0,w*scale,h*scale);
}
paint('red');
</script>
"""


@pytest.fixture
def scene(chrome, monkeypatch, request):
    from website_actions import bookwalker_capture as module
    monkeypatch.setattr(module, "_HOST_CHECK", "true")
    capture = module.BookwalkerCapture(chrome)
    capture.install()
    frame = getattr(request, "param", False)
    chrome.set_window_size(*((800, 600) if frame else (1445, 2048)))
    html = "<iframe srcdoc=\"" + HTML.replace('"', '&quot;') + "\"></iframe>" if frame else HTML
    chrome.get("data:text/html;charset=utf-8," + quote(html))
    if frame:
        chrome.switch_to.frame(0)
    try:
        yield capture
    finally:
        capture.close()
        assert chrome.execute_script("return !window.__mangaPage")
        chrome.switch_to.default_content()


def pixels(data):
    with Image.open(io.BytesIO(data)) as image:
        return image.size, image.convert("RGB").getpixel((0, 0))


@pytest.mark.parametrize("scene", [False, True], indirect=True)
def test_first_and_next(chrome, scene):
    from website_actions.bookwalker_capture import CaptureUnavailable

    js = chrome.execute_script
    scene.begin(1)
    js("paint('black',1444,2048,other)")
    assert pixels(scene.read(1)) == ((1444, 2048), (255, 0, 0))
    scene.begin(2)
    js("pageSliderCounter.textContent='2/3';paint('blue',1444,2048,other)")
    with pytest.raises(CaptureUnavailable):
        scene.read(2)
    js("paint('lime')")
    assert pixels(scene.read(2)) == ((1444, 2048), (0, 255, 0))
    scene.begin(3)
    js("pageSliderCounter.textContent='3/3';paint('yellow',1000,1600)")
    assert pixels(scene.read(3)) == ((1000, 1600), (255, 255, 0))


@pytest.mark.parametrize("action", [
    "pen.clearRect(0,0,320,480)",
    "out.width=320",
    "pen.drawImage(src,0,0,100,100,0,0,320,480)",
    "pen.drawImage(src,0,0,160,480)",
    "out.parentElement.appendChild(document.createElement('canvas'))",
    "out.hidden=true; paint('blue',1444,2048,other); other.hidden=false; out.after(other)",
    "HTMLCanvasElement.prototype.toDataURL=()=>{throw Error('secret')}",
])
def test_reject_ambiguous(chrome, scene, action):
    from website_actions.bookwalker_capture import CaptureUnavailable

    scene.begin(1)
    chrome.execute_script(action)
    with pytest.raises(CaptureUnavailable):
        scene.read(1)


def test_stale_fallback(chrome, scene):
    from website_actions import bookwalker_capture as module

    scene.begin(1)
    scene.begin(2)
    chrome.execute_script("pageSliderCounter.textContent='2/3'")
    with pytest.raises(module.CaptureUnavailable):
        module.visible_page_png(chrome, 2)
    chrome.execute_script("paint('blue')")
    assert pixels(module.visible_page_png(chrome, 2)) == ((320, 480), (0, 0, 255))


def test_bitmap_and_decoration(chrome, scene):
    scene.begin(2)
    chrome.execute_script("""
        pageSliderCounter.textContent='2/3';
        src.width=1411;src.height=2048;
        const ctx=src.getContext('2d');
        ctx.fillStyle='blue';ctx.fillRect(0,0,1411,2048);
        out.width=1445;out.height=1909;
        return createImageBitmap(src).then(bitmap=>{
            pen.drawImage(bitmap,0,0,1411,2048,65,0,1316,1909);
            bitmap.close();
        });
    """)
    assert pixels(scene.read(2)) == ((1411, 2048), (0, 0, 255))
    scene.begin(3)
    chrome.execute_script("""
        pageSliderCounter.textContent='3/3';
        src.width=1444;src.height=2048;
        pen.drawImage(src,0,0,1444,2048,50,0,1346,1907);
        other.width=400;other.height=1;
        pen.drawImage(other,0,1908);
    """)
    assert pixels(scene.read(3))[0] == (1444, 2048)


def test_page_fades_in(chrome, scene):
    scene.begin(2)
    chrome.execute_script("""
        pageSliderCounter.textContent='2/3';
        out.style.opacity='0';
        paint('blue');
        out.style.opacity='1';
    """)
    assert pixels(scene.read(2)) == ((1444, 2048), (0, 0, 255))


def test_no_animation_frame(chrome, scene):
    from website_actions.bookwalker_capture import CaptureUnavailable

    scene.begin(1)
    chrome.execute_script("window.requestAnimationFrame=()=>0")
    chrome.set_script_timeout(1)
    try:
        with pytest.raises(CaptureUnavailable, match="無完整頁面"):
            scene.read(1)
    finally:
        chrome.set_script_timeout(30)


@pytest.mark.parametrize("data", [[10, 10, "data:image/png;base64,broken"], [1], [1, 1, None]])
def test_invalid_canvas_payload(data):
    from website_actions.bookwalker_capture import CaptureUnavailable, _png

    with pytest.raises(CaptureUnavailable):
        _png(data)


@pytest.mark.parametrize("draw", [
    """src.width=1280;src.height=480;
       for(let y=0;y<480;y+=120) pen.drawImage(src,0,y,320,120);""",
    """out.width=640;src.width=960;src.height=1440;
       pen.drawImage(src,0,0,320,480);pen.drawImage(src,320,0,320,480);""",
    """paint('red');src.width=320;src.height=480;pen.drawImage(src,0,0);""",
])
def test_composite_falls_back(chrome, scene, draw):
    from website_actions.bookwalker_capture import CaptureUnavailable, visible_page_png

    scene.begin(2)
    chrome.execute_script("pageSliderCounter.textContent='2/3';pen.clearRect(0,0,320,480);" + draw)
    with pytest.raises(CaptureUnavailable):
        scene.read(2)
    assert pixels(visible_page_png(chrome, 2))[0] == tuple(chrome.execute_script("return [out.width,out.height]"))


def test_repaint_old_page(chrome, scene):
    from website_actions.bookwalker_capture import CaptureUnavailable, visible_page_png

    scene.begin(1)
    scene.read(1)
    scene.begin(2)
    chrome.execute_script("pageSliderCounter.textContent='2/3';paint('red')")
    with pytest.raises(CaptureUnavailable):
        scene.read(2)
    assert pixels(visible_page_png(chrome, 2)) == ((320, 480), (255, 0, 0))
    chrome.execute_script("pen.clearRect(0,0,320,480);paint('blue')")
    assert pixels(scene.read(2))[1] == (0, 0, 255)


def test_real_fallback_cycle(chrome, scene, monkeypatch, tmp_path):
    from unittest.mock import Mock
    import downloader

    monkeypatch.setattr(downloader.Downloader, "get_driver", lambda dl: setattr(dl, "driver", chrome))
    monkeypatch.setattr(downloader, "CAPTURE_TIMEOUT", 0)
    monkeypatch.setattr(downloader, "random", Mock(random=lambda: 0))
    dl = downloader.Downloader([], "a=b", [], "auto", sleep_time=0)
    dl._capture = scene
    dl._install_error = None
    site = dl.actions_class = Mock()
    site.get_sum_page_count.return_value = 3
    site.get_now_page.side_effect = lambda driver: int(driver.execute_script("return pageSliderCounter.textContent[0]"))

    def move(driver, index):
        if index == 1:
            driver.execute_script("""
                pageSliderCounter.textContent='2/3';
                paint('blue');
                pen.drawImage(src,0,0,320,240);
            """)
        elif index == 2:
            driver.execute_script("pageSliderCounter.textContent='3/3';paint('lime',1000,1600)")
    site.move_to_page.side_effect = move
    dl.download_book(str(tmp_path))
    assert [pixels(p.read_bytes()) for p in sorted(tmp_path.glob("*.png"))] == [
        ((1444, 2048), (255, 0, 0)), ((320, 480), (0, 0, 255)), ((1000, 1600), (0, 255, 0))
    ]


def test_identical_first_page_redraw(chrome, scene):
    scene.begin(1)
    chrome.execute_script("paint('red')")
    assert pixels(scene.read(1)) == ((1444, 2048), (255, 0, 0))
