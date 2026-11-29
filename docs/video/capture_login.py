# -*- coding: utf-8 -*-
"""用本机 Edge 截取企业端登录页，供录屏首个画面使用。"""
import http.server
import functools
import socketserver
import threading
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "frontend" / "dist"
OUT = ROOT / "docs" / "demo-shots" / "01-login.png"
PORT = 8399


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=str(DIST))
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    httpd = serve()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1600, "height": 1100})
        page.goto(f"http://127.0.0.1:{PORT}/#/login", wait_until="networkidle")
        page.wait_for_timeout(2500)

        for ph, val in (
            ("请输入统一社会信用代码/注册号", "91431000MA4L1ABC2K"),
            ("请输入联络员证件号码", "431002199001011234"),
            ("请输入企业（个体、农专）名称", "郴州鑫盛电子有限公司"),
            ("请输入联络员姓名", "陈志远"),
            ("请输入联络员手机号码", "13800001234"),
            ("请输入验证码", "123456"),
        ):
            try:
                page.get_by_placeholder(ph).first.fill(val, timeout=3000)
            except Exception as e:  # noqa: BLE001
                print("skip:", ph, e.__class__.__name__)

        page.wait_for_timeout(800)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(OUT))
        print("saved", OUT)
        browser.close()
    httpd.shutdown()


if __name__ == "__main__":
    sys.exit(main())
