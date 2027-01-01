// 每個閱讀器文件只保留一份完整頁面的快照。
(() => {
    if (!(__HOST_CHECK__)) return;
    const token = "__TOKEN__";
    const proto = CanvasRenderingContext2D.prototype;
    const draw = proto.drawImage;
    const clear = proto.clearRect;
    const page = () => Number(document.querySelector("#pageSliderCounter")?.textContent.split("/")[0]);
    const visible = canvas => canvas.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})
        && canvas.clientWidth && canvas.clientHeight;
    const current = () => {
        const list = Array.from(document.querySelectorAll(".currentScreen canvas")).filter(visible);
        return list.length === 1 ? list[0] : null;
    };
    let expected, shot, revision = 0;
    let painted = new WeakSet();
    const invalidate = () => { shot = null; revision++; };
    function reset() {
        painted = new WeakSet();
        resized.disconnect();
        invalidate();
    }
    const resized = new MutationObserver(reset);

    function observe(target, source, args) {
        if (!target.matches(".currentScreen canvas") || !target.checkVisibility()) return;
        const [sx, sy, sw, sh, x, y, w, h] = args.length === 8 ? args :
            [0, 0, source.width, source.height, ...args];
        const width = w ?? sw, height = h ?? sh;
        // 頁面邊界外的裝飾線不會改變漫畫內容。
        if (shot?.target === target && sh === 1 && height === 1 &&
            (y >= shot.bottom || y + height <= shot.top)) return;
        if (resized.takeRecords().length) reset();
        const previous = shot;
        const repeated = painted.has(target);
        painted.add(target);
        invalidate();
        // 只有同位置且像素完全相同的重繪可以沿用；其他多次繪製可能是拼頁或疊圖。
        if (repeated && (previous?.target !== target || previous.x !== x ||
            previous.top !== y || previous.width !== width || previous.bottom !== y + height ||
            previous.copy.width !== sw || previous.copy.height !== sh)) return;
        const number = page();
        if (!(source instanceof HTMLCanvasElement || source instanceof ImageBitmap) || !number || (expected && expected !== number)
            || sx || sy || sw !== source.width || sh !== source.height || !sw || !sh
            || x < 0 || y < 0 || x + width > target.width + 1 || y + height > target.height + 1
            || Math.abs(width / sw - height / sh) > 4 / Math.min(sw, sh)
            || (width < target.width - 5 && height < target.height - 5)) return;
        const copy = document.createElement("canvas");
        copy.width = sw;
        copy.height = sh;
        draw.call(copy.getContext("2d"), source, 0, 0);
        if (repeated && previous.copy.toDataURL() !== copy.toDataURL()) return;
        resized.disconnect();
        resized.observe(target, {attributes: true, attributeFilter: ["width", "height"]});
        shot = {target, number, copy, x, width, top: y, bottom: y + height};
    }

    function observedDraw(source, ...args) {
        const result = draw.call(this, source, ...args);
        try { observe(this.canvas, source, args); } catch { invalidate(); }
        return result;
    }
    function observedClear(...args) {
        const result = clear.apply(this, args);
        if (painted.has(this.canvas)) {
            const [x, y, width, height] = args;
            if (x === 0 && y === 0 && width >= this.canvas.width && height >= this.canvas.height) {
                painted.delete(this.canvas);
            }
            invalidate();
        }
        return result;
    }
    proto.drawImage = observedDraw;
    proto.clearRect = observedClear;
    window.__mangaPage = {
        token,
        begin(n) {
            if (expected || page() !== n) reset();
            expected = n;
        },
        repainted(n, target) {
            return expected === n && painted.has(target);
        },
        async read(n) {
            const version = revision;
            if (!shot) return null;
            // 背景頁面可能暫停動畫，避免單次讀取阻塞到 Selenium 逾時。
            const stable = await new Promise(resolve => {
                const timer = setTimeout(() => resolve(false), 250);
                requestAnimationFrame(() => requestAnimationFrame(() => {
                    clearTimeout(timer);
                    resolve(true);
                }));
            });
            if (!stable) return null;
            if (!shot || revision !== version || n !== expected || page() !== n ||
                shot.number !== n || shot.target !== current()) return null;
            const {copy} = shot;
            return [copy.width, copy.height, copy.toDataURL("image/png")];
        },
        close() {
            resized.disconnect();
            invalidate();
            if (proto.drawImage === observedDraw) proto.drawImage = draw;
            if (proto.clearRect === observedClear) proto.clearRect = clear;
            delete window.__mangaPrevious;
            delete window.__mangaPage;
        }
    };
})();
