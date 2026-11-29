# -*- coding: utf-8 -*-
"""录制前重置演示数据：清空企业端的年度报告，只创建一份「有限责任公司年报模板（2025年度）」。

录制会反复打开、保存、复用历史数据，进度会累加；每次录制前跑一次本脚本即可回到干净的初始状态。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from playwright.sync_api import sync_playwright

from segments import BASE

DB = Path(__file__).resolve().parents[2] / "deploy" / "data" / "app.db"


def reset_generated_reports() -> None:
    """清掉报告中心里的乱码历史记录，以及上次录制生成的分析报告（保证每次录制只多一条）。"""
    if not DB.exists():
        return
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    cur.execute("delete from generated_reports where instr(level, '?') > 0 or instr(title, '?') > 0")
    cur.execute("delete from generated_reports where title = '年度经营分析报告'")
    conn.commit()
    print(f"  清理报告中心记录 {cur.rowcount if cur.rowcount > 0 else 0} 条")
    conn.close()

ACCOUNT = dict(credit="91431000MA4L1ABC2K", name="郴州鑫盛电子有限公司", phone="13873520001")


def login(page) -> None:
    page.goto(f"{BASE}/#/login")
    page.wait_for_timeout(1600)
    page.get_by_placeholder("请输入统一社会信用代码/注册号").fill(ACCOUNT["credit"])
    page.get_by_placeholder("请输入企业（个体、农专）名称").fill(ACCOUNT["name"])
    page.get_by_placeholder("请输入联络员手机号码").fill(ACCOUNT["phone"])
    page.get_by_role("button", name="获取验证码").click()
    page.wait_for_timeout(500)
    page.get_by_role("button", name="登 录").first.click()
    page.wait_for_timeout(2600)
    try:
        page.get_by_role("button", name="一键阅读至文末").click(timeout=5000)
        page.wait_for_timeout(500)
        page.get_by_text("我已阅读并知悉上述须知").click()
        page.wait_for_timeout(400)
        page.get_by_role("button", name="确认并继续").click()
        page.wait_for_timeout(2000)
    except Exception:  # noqa: BLE001
        pass


def clear_reports(page) -> None:
    page.goto(f"{BASE}/#/u/reports")
    page.wait_for_timeout(2000)
    for _ in range(12):
        row = page.locator("tbody tr.ant-table-row").first
        if not row.count():
            break
        row.locator("button").last.click()
        page.wait_for_timeout(800)
        page.locator(".ant-popover:visible").first.get_by_role("button", name="确认删除").click()
        page.wait_for_timeout(1400)
    print("  清空报告完成")


def create_report(page) -> None:
    page.get_by_role("button", name="创建报告").click()
    page.wait_for_timeout(1800)
    modal = page.locator(".ant-modal:visible").first
    modal.locator(".ant-select").first.click()
    page.wait_for_selector(".ant-select-item-option:visible", timeout=10000)
    page.wait_for_timeout(600)
    opts = page.locator(".ant-select-item-option:visible")
    for i in range(opts.count()):
        print("   模板选项:", opts.nth(i).inner_text())
    tpl = page.locator(".ant-select-item-option:visible", has_text="市监年报（企业数据填报一件事）").first
    if tpl.count() == 0:
        tpl = opts.first
    tpl.click()
    page.wait_for_timeout(900)
    modal.locator(".ant-select").nth(1).click()
    page.wait_for_timeout(800)
    page.locator(".ant-select-item-option:visible", has_text="2025").first.click()
    page.wait_for_timeout(600)
    page.locator(".ant-modal:visible .ant-btn-primary").first.click()
    page.wait_for_timeout(2600)
    rows = page.locator("tbody tr.ant-table-row")
    for i in range(rows.count()):
        print("  ", rows.nth(i).inner_text().replace("\n", " | ")[:120])


def main() -> int:
    reset_generated_reports()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080}, locale="zh-CN")
        page = ctx.new_page()
        login(page)
        clear_reports(page)
        create_report(page)
        ctx.close()
        browser.close()
    print("数据就绪")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
