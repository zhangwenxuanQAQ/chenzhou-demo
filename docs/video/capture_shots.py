# -*- coding: utf-8 -*-
"""按录屏镜头顺序，把每个镜头的关键画面截成静态图（docs/demo-shots）。

与 record_demo.py 共用同一套动作解释器，保证截图里的页面状态、滚动位置、
弹窗与最终录屏一致。镜头内的截断点用 CAPTURES 指定：只执行 actions[:cut]
就截图，然后继续跑完该镜头剩余动作，供后续镜头使用。
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from record_demo import run_action
from segments import BASE, SEGMENTS

OUT = Path(__file__).resolve().parents[1] / "demo-shots"

# 镜头索引 -> [(截断动作数, 文件名, 画面应出现的关键字)]
CAPTURES: dict[int, list[tuple[int, str, str]]] = {
    2: [(14, "01-enterprise-login", "统一社会信用代码")],
    3: [(8, "02-notice-gate", "我已阅读并知悉")],
    4: [(4, "03-enterprise-home", "核心服务")],
    6: [(7, "04-annual-report-list", "创建报告")],
    7: [(9, "05-history-reuse", "可复用的历史填报数据")],
    8: [(8, "06-filling-form", "股东及出资信息")],
    9: [(4, "07-report-assistant", "当前报告")],
    11: [(7, "08-ai-qa", "哪些必填项还没有填写")],
    12: [(5, "09-knowledge-base", "知识库建设与维护")],
    13: [(11, "10-multimodal-qa", "营业执照")],
    14: [(8, "11-fusion-fill", "边问边填")],
    16: [(6, "12-gov-home", "与企业端的边界")],
    17: [(4, "13-supervision-list", "综合得分"), (14, "14-supervision-profile", "命中规则明细")],
    18: [(4, "15-supervision-board", "监管分级分布")],
    19: [(10, "16-supervision-model", "三维评分"), (22, "17-supervision-tasks", "生成核查任务")],
    21: [(8, "18-report-center", "本期洞察")],
    22: [(6, "19-report-generated", "年度经营分析报告")],
    24: [(4, "20-bigscreen-overview", "市场主体总量")],
    25: [(10, "21-bigscreen-risk", "数据接口同步"), (19, "22-bigscreen-dept", "跨部门协同监管"),
         (23, "23-bigscreen-duty", "值班告警与待办")],
    27: [(6, "24-group-progress", "集团完成率")],
    28: [(8, "25-group-members", "一键批量申报"), (14, "26-group-analysis", "集团合并指标")],
    30: [(6, "27-mobile-messages", "精准化提醒推送")],
    31: [(8, "28-mobile-mechanism", "五级倒计时提醒")],
    33: [(5, "29-ext-intake", "清洗记录")],
    34: [(5, "30-ext-anomaly", "异常归因报告")],
    35: [(5, "31-ext-templates", "优化建议")],
    36: [(5, "32-ext-content", "监管端文书")],
    37: [(5, "33-ext-analysis", "核查任务智能分配")],
    39: [(10, "34-admin-login", "css:input[placeholder='请输入用户名']")],
    40: [(5, "35-admin-workbench", "月度填报趋势")],
    41: [(5, "36-admin-users", "超级管理员")],
    42: [(5, "37-admin-filling", "市监年报")],
    43: [(10, "38-admin-logs", "日志采集与审计")],
    44: [(7, "39-admin-config", "信用维度权重")],
    45: [(7, "40-admin-security", "跨部门数据共享授权")],
}


def report_assistant(page: Page) -> None:
    """表单页的保存与快捷提问被浮层拦截普通点击，改用 DOM click 并等回答落屏。"""
    page.evaluate("""() => {
        const save = [...document.querySelectorAll('button')]
            .find(b => b.textContent.trim() === '保存');
        if (save) save.click();
        const q = [...document.querySelectorAll('.af-quick-card')]
            .find(b => b.textContent.includes('填到哪一步'));
        if (q) q.click();
    }""")
    page.wait_for_timeout(9000)
    page.evaluate("""() => {
        const box = document.querySelector('.af-chat-messages');
        if (box) box.scrollTop = box.scrollHeight;
    }""")
    page.wait_for_timeout(700)


# 需要绕开 segments 原始动作、单独摆拍的镜头（文件名 -> 函数）
CUSTOM = {"07-report-assistant": report_assistant}


def snap(page: Page, name: str, expect: str) -> bool:
    page.wait_for_timeout(900)
    if expect.startswith("css:"):
        hit = page.locator(expect[4:]).count() > 0
    else:
        hit = page.get_by_text(expect, exact=False).count() > 0
    dst = OUT / f"{name}.png"
    page.screenshot(path=str(dst))
    print(f"    [{'ok ' if hit else 'MISS'}] {name}.png  {dst.stat().st_size // 1024} KB"
          f"{'' if hit else '  期望：' + expect}")
    return hit


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    miss = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True,
                                    args=["--force-device-scale-factor=1", "--hide-scrollbars"])
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080},
                                  locale="zh-CN", timezone_id="Asia/Shanghai",
                                  device_scale_factor=1)
        page = ctx.new_page()
        page.goto(BASE, wait_until="domcontentloaded")
        page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
        page.goto(f"{BASE}/#/login", wait_until="domcontentloaded")
        page.wait_for_timeout(1200)

        for idx, seg in enumerate(SEGMENTS):
            if seg["kind"] != "shot":
                continue
            caps = sorted(CAPTURES.get(idx, []))
            done = 0
            for cut, name, expect in caps:
                if name in CUSTOM:
                    try:
                        CUSTOM[name](page)
                    except Exception as exc:  # noqa: BLE001
                        print(f"    ! 摆拍失败 {name}: {type(exc).__name__}")
                    done = len(seg["actions"])
                    if not snap(page, name, expect):
                        miss += 1
                    continue
                for act in seg["actions"][done:cut]:
                    try:
                        run_action(page, act)
                    except Exception as exc:  # noqa: BLE001
                        print(f"    ! 动作失败 {act[0]}: {type(exc).__name__}")
                    page.wait_for_timeout(300)
                if not snap(page, name, expect):
                    miss += 1
                done = cut
            for act in seg["actions"][done:]:
                try:
                    run_action(page, act)
                except Exception as exc:  # noqa: BLE001
                    print(f"    ! 动作失败 {act[0]}: {type(exc).__name__}")
                page.wait_for_timeout(300)

        ctx.close()
        browser.close()

    total = sum(len(v) for v in CAPTURES.values())
    print(f"完成：{total} 张，关键字未命中 {miss} 张")
    return 1 if miss else 0


if __name__ == "__main__":
    sys.exit(main())
