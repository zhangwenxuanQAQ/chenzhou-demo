# -*- coding: utf-8 -*-
"""演示录屏流水线编排。

    python build_video.py            # 全流程：旁白 → 真实操作录制 → 合成
    python build_video.py tts        # 只重合成旁白（改文案后）
    python build_video.py record     # 只重录操作（需先有 times.json）
    python build_video.py compose    # 只重新合成（已有录屏与旁白）

前置：本地 demo 服务需在 http://127.0.0.1:8300 运行（见项目 README 的本地启动方式）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def stage(name: str) -> None:
    print(f"\n===== {name} =====")
    subprocess.run([sys.executable, str(HERE / f"{name}.py")], check=True)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    what = args[0] if args else "all"
    if what in ("all", "tts"):
        stage("tts")
    if what in ("all", "record"):
        stage("record_demo")
    if what in ("all", "compose"):
        stage("compose")
    return 0


if __name__ == "__main__":
    sys.exit(main())
