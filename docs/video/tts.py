# -*- coding: utf-8 -*-
"""为每个分镜合成旁白语音，输出 wav 与时长表 times.json。"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg

from segments import SEGMENTS

WORK = Path(__file__).parent / "_work"
TTS = WORK / "tts"
VOICE = "zh-CN-YunyangNeural"
RATE = "+6%"
RATE_HZ = 44100


async def _synth(text: str, path: Path) -> None:
    for attempt in range(4):
        try:
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(path))
            if path.exists() and path.stat().st_size > 2000:
                return
        except Exception as exc:  # noqa: BLE001
            print(f"    tts retry {attempt + 1}: {type(exc).__name__}")
        await asyncio.sleep(1.5 + attempt)
    raise RuntimeError(f"TTS 失败：{text[:24]}")


def main() -> int:
    TTS.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    times: list[float] = []
    for i, seg in enumerate(SEGMENTS):
        mp3 = TTS / f"{i:02d}.mp3"
        wav = TTS / f"{i:02d}.wav"
        txt = TTS / f"{i:02d}.txt"
        cached = txt.exists() and txt.read_text(encoding="utf-8") == seg["narration"]
        if not (cached and wav.exists() and wav.stat().st_size > 4000):
            print(f"[{i + 1}/{len(SEGMENTS)}] 合成 {seg['narration'][:22]}…")
            asyncio.run(_synth(seg["narration"], mp3))
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3),
                            "-ar", str(RATE_HZ), "-ac", "2", str(wav)], check=True)
            txt.write_text(seg["narration"], encoding="utf-8")
        with wave.open(str(wav), "rb") as w:
            dur = w.getnframes() / w.getframerate()
        times.append(round(dur, 3))
        print(f"    {dur:5.2f}s")
    (WORK / "times.json").write_text(json.dumps(times, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
    total = sum(times)
    print(f"旁白总时长 {total / 60:.1f} 分钟")
    return 0


if __name__ == "__main__":
    sys.exit(main())
