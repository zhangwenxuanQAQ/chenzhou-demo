# -*- coding: utf-8 -*-
"""用 Playwright 驱动真实浏览器操作本地 demo 服务，录制操作视频。

输出：
    _work/clips/full.webm     连续录屏
    _work/clips/timeline.json 每个 shot 段的起止时间（秒，相对录制起点）
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from segments import BASE, SEGMENTS

WORK = Path(__file__).parent / "_work"
CLIPS = WORK / "clips"

CURSOR = """
(() => {
  if (window.__demoCursor) return;
  const d = document.createElement('div');
  d.style.cssText = 'position:fixed;left:0;top:0;width:26px;height:26px;margin:-13px 0 0 -13px;'
    + 'border-radius:50%;border:2px solid rgba(255,255,255,.95);'
    + 'background:radial-gradient(circle,rgba(255,246,224,.9),rgba(206,158,80,.45));'
    + 'box-shadow:0 2px 10px rgba(0,0,0,.35),0 0 22px rgba(240,198,110,.55);'
    + 'pointer-events:none;z-index:2147483647;transition:transform .07s linear;';
  document.documentElement.appendChild(d);
  window.__demoCursor = d;
  let x = 0, y = 0;
  const set = (s) => { d.style.transform = `translate(${x}px,${y}px) scale(${s})`; };
  document.addEventListener('mousemove', (e) => { x = e.clientX; y = e.clientY; set(1); }, true);
  document.addEventListener('mousedown', () => set(0.7), true);
  document.addEventListener('mouseup', () => set(1), true);
})();
"""


def load_times() -> list[float]:
    p = WORK / "times.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def find(page: Page, name: str, exact: bool = False):
    for maker in (
        lambda: page.get_by_role("button", name=name, exact=exact),
        lambda: page.get_by_role("link", name=name, exact=exact),
        lambda: page.get_by_role("tab", name=name, exact=exact),
        lambda: page.get_by_text(name, exact=exact),
    ):
        try:
            loc = maker()
            if loc.count() > 0:
                return loc.first
        except Exception:  # noqa: BLE001
            continue
    return None


def glide(page: Page, x: float, y: float, steps: int = 10) -> None:
    try:
        cx, cy = page.evaluate("() => [window.__cx || 0, window.__cy || 0]")
    except Exception:  # noqa: BLE001
        cx, cy = 960, 540
    for i in range(1, steps + 1):
        page.mouse.move(cx + (x - cx) * i / steps, cy + (y - cy) * i / steps)
        page.wait_for_timeout(12)
    page.evaluate("([x, y]) => { window.__cx = x; window.__cy = y; }", [x, y])


def tap(page: Page, loc) -> None:
    box = loc.bounding_box()
    if box:
        glide(page, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_timeout(140)
    loc.click(timeout=8000)


def run_action(page: Page, act) -> None:
    kind = act[0]
    if kind == "pause":
        page.wait_for_timeout(act[1])
    elif kind == "goto":
        page.goto(f"{BASE}/#{act[1]}", wait_until="domcontentloaded")
        page.wait_for_timeout(600)
    elif kind in ("click", "click_text", "hover"):
        loc = find(page, act[1])
        if loc is None:
            print(f"    ! 未找到 {act[1]}")
            return
        if kind == "hover":
            box = loc.bounding_box()
            if box:
                glide(page, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        else:
            tap(page, loc)
    elif kind == "fill":
        cands = act[1].split("|")
        for ph in cands:
            try:
                el = page.get_by_placeholder(ph).first
                el.wait_for(timeout=6000)
                el.click(timeout=3000)
                page.keyboard.type(act[2], delay=28)
                return
            except Exception:  # noqa: BLE001
                continue
        print(f"    ! 未找到输入框 {act[1]}")
    elif kind == "upload":
        # 通过 antd Upload 按钮的隐藏 input 选择本地文件：("upload", 按钮文本, 文件路径)
        holder = page.locator(".ant-upload").filter(
            has=page.get_by_text(act[1], exact=True)).first
        try:
            holder.locator("input[type=file]").set_input_files(act[2], timeout=6000)
        except Exception:  # noqa: BLE001
            print(f"    ! 上传失败 {act[1]}")
    elif kind == "click_select":
        # 点击 antd Select 控件（按内部 placeholder 文本定位）
        loc = page.locator(".ant-select").filter(
            has=page.get_by_text(act[1], exact=True)).first
        if loc.count() == 0:
            print(f"    ! 未找到下拉框 {act[1]}")
            return
        tap(page, loc)
    elif kind == "click_selector":
        loc = page.locator(act[1]).first
        if loc.count() == 0:
            print(f"    ! 未找到选择器 {act[1]}")
            return
        try:
            tap(page, loc)
        except Exception:  # noqa: BLE001
            page.locator(act[1]).first.click(force=True, timeout=3000)
    elif kind == "wheel":
        page.mouse.wheel(0, act[1])
    elif kind == "key":
        page.keyboard.press(act[1])
    elif kind == "wait_text":
        try:
            page.get_by_text(act[1], exact=False).first.wait_for(timeout=act[2] if len(act) > 2 else 8000)
        except Exception:  # noqa: BLE001
            print(f"    ! 等待超时 {act[1]}")
    elif kind == "wait_input":
        try:
            page.get_by_placeholder(act[1]).first.wait_for(timeout=act[2] if len(act) > 2 else 12000)
        except Exception:  # noqa: BLE001
            print(f"    ! 等待输入框超时 {act[1]}")
    elif kind == "clear_auth":
        page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
        if len(act) > 1 and act[1]:
            page.evaluate("(h) => { location.hash = '#' + h; }", act[1])
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(1600)
    else:
        print(f"    ! 未知动作 {kind}")


def main() -> int:
    CLIPS.mkdir(parents=True, exist_ok=True)
    for f in CLIPS.glob("*.webm"):
        f.unlink()
    times = load_times()
    shots = [i for i, s in enumerate(SEGMENTS) if s["kind"] == "shot"]
    print(f"共 {len(shots)} 个操作镜头")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True,
                                    args=["--force-device-scale-factor=1", "--hide-scrollbars"])
        ctx = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(CLIPS),
            record_video_size={"width": 1920, "height": 1080},
            locale="zh-CN", timezone_id="Asia/Shanghai",
            device_scale_factor=1,
        )
        ctx.add_init_script(CURSOR)
        page = ctx.new_page()
        page.goto("about:blank")

        timeline = []
        t0 = time.monotonic()
        for idx, seg in enumerate(SEGMENTS):
            if seg["kind"] != "shot":
                continue
            target = times[idx] + 0.9 if idx < len(times) else 18.0
            start = time.monotonic() - t0
            print(f"[{idx:02d}] 录制 {seg['narration'][:18]}… 目标 {target:.1f}s")
            for act in seg["actions"]:
                try:
                    run_action(page, act)
                except Exception as exc:  # noqa: BLE001
                    print(f"    ! 动作失败 {act[0]} {act[1] if len(act) > 1 else ''}: {type(exc).__name__}")
                page.wait_for_timeout(320)
            spent = time.monotonic() - t0 - start
            if spent < target:
                page.wait_for_timeout(int((target - spent) * 1000))
            end = time.monotonic() - t0
            timeline.append({"idx": idx, "start": round(start, 3), "end": round(end, 3),
                             "dur": round(end - start, 3)})
            print(f"      实际 {end - start:.1f}s")

        page.wait_for_timeout(300)
        video = page.video
        ctx.close()
        path = Path(video.path()) if video else None
        final = CLIPS / "full.webm"
        if path and path.exists():
            if final.exists():
                final.unlink()
            path.replace(final)
        browser.close()

    (CLIPS / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    print(f"完成：{final}  时长 {timeline[-1]['end']:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
