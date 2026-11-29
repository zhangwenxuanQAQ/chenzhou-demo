# -*- coding: utf-8 -*-
"""把真实操作录屏 + 卡片 + 旁白合成最终视频（字幕烧录、进度条、段落淡入淡出）。"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

from cards import H, W, card_image, subtitle_band
from segments import SEGMENTS

WORK = Path(__file__).parent / "_work"
CLIPS = WORK / "clips"
TTS = WORK / "tts"
FPS = 25
RATE = 44100
LEAD = 0.5
FADE = 0.26
FINAL = Path(__file__).resolve().parents[1] / "郴州AI年报平台演示录屏.mp4"
SRT = Path(__file__).parent / "字幕.srt"


def ffprobe_dur(path: Path) -> float:
    """用 ffmpeg -i 的 stderr 解析时长（环境里通常只有 ffmpeg，没有 ffprobe）。"""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    out = subprocess.run([ff, "-hide_banner", "-i", str(path)],
                         capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", out.stderr)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def cut_shots(ffmpeg: str, timeline: list[dict]) -> dict[int, Path]:
    total_plan = timeline[-1]["end"] if timeline else 1.0
    real = ffprobe_dur(CLIPS / "full.webm")
    scale = (real / total_plan) if real > 0 else 1.0
    print(f"  录屏实际 {real:.1f}s / 计划 {total_plan:.1f}s（比例 {scale:.4f}）")
    out: dict[int, Path] = {}
    for item in timeline:
        s, e = item["start"] * scale, item["end"] * scale
        dst = CLIPS / f"shot_{item['idx']:02d}.mp4"
        subprocess.run([ffmpeg, "-y", "-loglevel", "error",
                        "-ss", f"{s:.3f}", "-t", f"{max(e - s, 0.4):.3f}",
                        "-i", str(CLIPS / "full.webm"),
                        "-an", "-vf", f"fps={FPS},scale={W}:{H},setsar=1",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                        "-pix_fmt", "yuv420p", str(dst)], check=True)
        out[item["idx"]] = dst
    return out


def frame_count(ffmpeg: str, path: Path) -> int:
    return max(int(round(ffprobe_dur(path) * FPS)), 1)


def build_plan(times: list[float], shots: dict[int, Path], ffmpeg: str) -> list[dict]:
    plan = []
    for i, seg in enumerate(SEGMENTS):
        narr = times[i]
        if seg["kind"] == "shot":
            frames = frame_count(ffmpeg, shots[i])
            dur = frames / FPS
            need = narr + 0.9
            pad = 0
            if dur < need:
                pad = int(math.ceil((need - dur) * FPS))
                dur = (frames + pad) / FPS
            plan.append(dict(idx=i, kind="shot", dur=dur, frames=frames, pad=pad,
                             src=shots[i], narr=narr))
        else:
            dur = max(7.0, narr + 2.2)
            plan.append(dict(idx=i, kind="card", dur=dur, narr=narr))
    t = 0.0
    for p in plan:
        p["start"] = t
        t += p["dur"]
    return plan


def cues_for(seg: dict, narr: float) -> list[tuple[str, float, float]]:
    import re
    text = seg["narration"]
    parts = [p for p in re.split(r"(?<=[。！？；])", text) if p.strip()]
    chunks: list[str] = []
    for part in parts:
        if len(part) <= 26:
            chunks.append(part)
            continue
        buf = ""
        for piece in re.split(r"(?<=[，、：])", part):
            if len(buf) + len(piece) <= 26:
                buf += piece
            else:
                if buf:
                    chunks.append(buf)
                buf = piece
        if buf:
            chunks.append(buf)
    merged: list[str] = []
    for c in chunks:
        if merged and len(merged[-1]) < 12:
            merged[-1] += c
        else:
            merged.append(c)
    total = sum(len(c) for c in merged) or 1
    out, t = [], LEAD
    for c in merged:
        d = narr * len(c) / total
        out.append((c, t, t + d))
        t += d
    if out:
        out[-1] = (out[-1][0], out[-1][1], LEAD + narr + 0.55)
    return out


def build_audio(plan: list[dict]) -> tuple[Path, list[tuple[str, float, float]]]:
    master = WORK / "narration.wav"
    cues_global: list[tuple[str, float, float]] = []
    with wave.open(str(master), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        for p in plan:
            with wave.open(str(TTS / f"{p['idx']:02d}.wav"), "rb") as w:
                pcm = w.readframes(w.getnframes())
            lead = b"\x00" * int(LEAD * RATE) * 4
            seg_frames = int(round(p["dur"] * RATE)) * 4
            pad = max(seg_frames - len(lead) - len(pcm), 0)
            out.writeframes(lead)
            out.writeframes(pcm)
            out.writeframes(b"\x00" * pad)
            for txt, a, b in cues_for(SEGMENTS[p["idx"]], p["narr"]):
                cues_global.append((txt, p["start"] + a, p["start"] + min(b, p["dur"] - 0.15)))
    return master, cues_global


def write_srt(cues: list[tuple[str, float, float]]) -> None:
    def ts(t: float) -> str:
        h, rem = divmod(max(t, 0.0), 3600)
        m, s = divmod(rem, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"

    lines: list[str] = []
    for i, (txt, a, b) in enumerate(cues, 1):
        lines += [str(i), f"{ts(a)} --> {ts(b)}", txt, ""]
    SRT.write_text("\n".join(lines), encoding="utf-8")


def render(plan: list[dict], master: Path, cues: list[tuple[str, float, float]],
           ffmpeg: str) -> None:
    total = plan[-1]["start"] + plan[-1]["dur"]
    out_tmp = WORK / "final.mp4"
    cmd = [ffmpeg, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
           "-i", str(master),
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out_tmp)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    # 字幕预渲染
    subs = [(subtitle_band(t), a, b) for t, a, b in cues]
    fade_frames = max(int(FADE * FPS), 1)
    black = Image.new("RGB", (W, H), (0, 0, 0))
    done = 0
    t0 = time.time()

    for p in plan:
        seg = SEGMENTS[p["idx"]]
        frames = int(round(p["dur"] * FPS))
        prog = ImageDraw.Draw
        if p["kind"] == "card":
            card = card_image(seg)
            for f in range(frames):
                t = f / max(frames - 1, 1)
                z = 1.0 + 0.035 * t
                cw, ch = W / z, H / z
                x0, y0 = (W - cw) / 2, (H - ch) / 2
                base = card.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BICUBIC)
                enc.stdin.write(apply_overlays(base, f, frames, p, prog, subs, total,
                                               plan, done, fade_frames, black).tobytes())
                done += 1
            continue

        dec = subprocess.Popen([ffmpeg, "-v", "error", "-i", str(p["src"]),
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               stdout=subprocess.PIPE)
        last = None
        for f in range(p["frames"]):
            buf = dec.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                break
            last = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1)
            enc.stdin.write(apply_overlays(last.copy(), f, p["frames"] + p["pad"], p, prog, subs,
                                           total, plan, done, fade_frames, black).tobytes())
            done += 1
        for _ in range(p["pad"]):
            if last is None:
                break
            f = p["frames"] + _
            enc.stdin.write(apply_overlays(last.copy(), f, p["frames"] + p["pad"], p, prog, subs,
                                           total, plan, done, fade_frames, black).tobytes())
            done += 1
        dec.stdout.close()
        dec.wait()
        print(f"  [{p['idx']:02d}] {seg['kind']:7s} {p['dur']:5.1f}s  {seg['narration'][:16]}…")

    enc.stdin.close()
    enc.wait()
    if enc.returncode != 0:
        raise RuntimeError("编码失败")
    FINAL.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(out_tmp), str(FINAL))
    print(f"输出 {FINAL}  {FINAL.stat().st_size / 1048576:.1f} MB  用时 {time.time() - t0:.0f}s")


def apply_overlays(base: Image.Image, f: int, frames: int, p: dict, prog,
                   subs, total: float, plan, done: int, fade_frames: int,
                   black: Image.Image) -> Image.Image:
    t = done / FPS
    for simg, a, b in subs:
        if a <= t <= b:
            base.paste(simg, ((W - simg.width) // 2, H - 56 - simg.height), simg)
            break
    d = ImageDraw.Draw(base)
    d.rectangle([0, H - 6, int(W * min(t / total, 1.0)), H], fill=(196, 158, 88))
    k = 1.0
    if f < fade_frames:
        k = f / fade_frames
    elif f > frames - fade_frames:
        k = (frames - f) / fade_frames
    if k < 1.0:
        base = Image.blend(black, base, max(k, 0.10))
    return base


def main() -> int:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    times = json.loads((WORK / "times.json").read_text(encoding="utf-8"))
    timeline = json.loads((CLIPS / "timeline.json").read_text(encoding="utf-8"))
    print("切分操作镜头 …")
    shots = cut_shots(ffmpeg, timeline)
    print("编排时间轴 …")
    plan = build_plan(times, shots, ffmpeg)
    print(f"  总时长 {plan[-1]['start'] + plan[-1]['dur']:.1f}s")
    print("拼接音轨与字幕 …")
    master, cues = build_audio(plan)
    write_srt(cues)
    print(f"  字幕 {len(cues)} 条")
    print("渲染合成 …")
    render(plan, master, cues, ffmpeg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
