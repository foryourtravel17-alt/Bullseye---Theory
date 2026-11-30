#!/usr/bin/env python3
"""Build deterministic, watermarked draft course videos from the richest available lesson source.

No network calls, paid services, market feeds, or customer data are used.
Outputs are technical drafts, not owner-approved final course recordings.
"""
from __future__ import annotations

import html
import json
import re
import random
import shutil
import subprocess
import wave
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "course-media-output"
WIDTH, HEIGHT, FPS = 1920, 1080, 15
BG = (5, 11, 10)
PANEL = (10, 25, 21)
LINE = (33, 66, 56)
GREEN = (168, 255, 97)
GOLD = (228, 185, 87)
WHITE = (239, 248, 243)
MUTED = (145, 170, 161)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
IGNORE = {"bullseye theory", "back to dashboard", "mark lesson complete", "submit answer",
          "previous lesson", "next lesson", "logout", "login", "quiz", "check answer"}

# Canonical module titles prevent PDF body text or HTML subtitle fragments from
# being mistaken for the actual lesson title in generated media and manifests.
TITLE_BY_LESSON = {
    1: "What Is Trading?",
    2: "How Financial Markets Work",
    3: "Stocks, Forex & Crypto",
    4: "Market Structure & Price Action",
    5: "Candlestick Patterns",
    6: "Trend Structure & Market Reading",
    7: "Support & Resistance Zones",
    8: "Breakouts & Retests",
    9: "Risk Management",
    10: "Trading Psychology & Discipline",
    11: "Complete Course Revision",
}

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.hidden += 1
    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.hidden:
            self.hidden -= 1
        elif tag in {"p", "h1", "h2", "h3", "li", "blockquote", "section", "article", "br"}:
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.hidden:
            s = re.sub(r"\s+", " ", html.unescape(data)).strip()
            if s:
                self.parts.append(s)

def clean_lines(text: str) -> list[str]:
    out, seen = [], set()
    for raw in re.split(r"[\n\r]+", text):
        s = re.sub(r"\s+", " ", raw).strip(" •|—–-")
        if len(s) < 22 or len(s) > 1100:
            continue
        if s.lower() in IGNORE or s.lower() in seen:
            continue
        if re.fullmatch(r"[\W\d_]+", s):
            continue
        seen.add(s.lower())
        out.append(s)
    return out

def extract_lesson(n: int) -> tuple[str, list[str], str]:
    html_path = ROOT / f"lesson-{n}.html"
    source_map = {
        1: "lessons/what-is-trading.pdf",
        2: "lessons/lesson-2-how-financial-markets-work.pdf",
        3: "lessons/lesson-3-understanding-stocks-forex-and-crypto.pdf",
        4: "lessons/lesson-4-understanding-market-structure-and-price-action.pdf",
        5: "lessons/pdf/lesson_5_candlestick_patterns.pdf",
        6: "lessons/pdf/lesson_6_repaired_compatible.pdf",
        7: "lessons/pdf/lesson_7_support_resistance_complete.pdf",
        8: "lessons/pdf/lesson_8_breakouts_and_retests.pdf",
        9: "lessons/pdf/lesson_9_risk_management.pdf",
        10: "lessons/pdf/lesson_10_trading_psychology_and_discipline.pdf",
    }
    primary = ROOT / source_map[n] if n in source_map else html_path
    candidates = [p for p in (primary, html_path) if p.exists()]
    if not candidates:
        raise FileNotFoundError(f"Missing lesson source: {primary}")

    extracted = []
    for source in candidates:
        title = f"Lesson {n}"
        if source.suffix.lower() == ".pdf":
            reader = PdfReader(str(source))
            raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif source.suffix.lower() == ".pptx":
            deck = Presentation(str(source))
            raw_parts = []
            for slide in deck.slides:
                for shape in slide.shapes:
                    if getattr(shape, "has_text_frame", False):
                        raw_parts.append(shape.text)
                    if getattr(shape, "has_table", False):
                        for row in shape.table.rows:
                            raw_parts.append(" — ".join(cell.text for cell in row.cells))
            raw_text = "\n".join(raw_parts)
        else:
            raw = source.read_text(encoding="utf-8")
            title_match = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.I | re.S)
            if title_match:
                title_text = re.sub(r"<[^>]+>", " ", title_match.group(1))
                title = re.sub(r"\s+", " ", html.unescape(title_text)).strip()
            else:
                title_match = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
                title = re.sub(r"\s+", " ", html.unescape(title_match.group(1))).strip() if title_match else title
            parser = VisibleText()
            parser.feed(raw)
            raw_text = "\n".join(parser.parts)
        lines = clean_lines(raw_text)
        word_count = sum(len(line.split()) for line in lines)
        extracted.append((word_count, title, lines, source))

    # Prefer the richest available approved lesson source. The HTML lesson pages
    # often contain the full teaching sections while companion PDFs are summaries.
    word_count, title, lines, source = max(extracted, key=lambda item: item[0])
    if len(lines) < 3:
        raise RuntimeError(f"Not enough readable source text in {source}")
    if title == f"Lesson {n}":
        title = lines[0][:95]
    title = TITLE_BY_LESSON.get(n, title)
    return title, lines, source.relative_to(ROOT).as_posix()

def wrap_text(draw, text, font, max_width):
    words, lines, current = text.split(), [], ""
    for word in words:
        test = (current + " " + word).strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines

def draw_illustrative_chart(draw, lesson_no: int, index: int, total: int):
    """Render a deterministic synthetic OHLCV chart; never represents live market data."""
    x0, y0, x1, y1 = 1120, 380, 1750, 830
    draw.rounded_rectangle((x0, y0, x1, y1), radius=22,
                           fill=(7, 18, 16), outline=LINE, width=3)
    draw.text((x0 + 28, y0 + 22), "ILLUSTRATIVE CHART  /  SYNTHETIC OHLCV",
              font=ImageFont.truetype(BOLD, 18), fill=GOLD)
    left, top, right, bottom = x0 + 38, y0 + 82, x1 - 35, y1 - 110
    plot_h = bottom - top
    plot_w = right - left
    for k in range(1, 5):
        gy = top + int(plot_h * k / 5)
        draw.line((left, gy, right, gy), fill=(24, 48, 41), width=1)
    for k in range(1, 7):
        gx = left + int(plot_w * k / 7)
        draw.line((gx, top, gx, bottom), fill=(19, 39, 34), width=1)

    rng = random.Random(10000 + lesson_no * 101 + index * 13)
    prices = [100.0]
    for _ in range(36):
        prices.append(prices[-1] + rng.uniform(-1.45, 1.45))
    lo, hi = min(prices) - 2.2, max(prices) + 2.2
    def py(price):
        return int(bottom - (price - lo) / (hi - lo) * plot_h)
    gap = plot_w / 36
    candle_w = max(7, int(gap * 0.48))
    visible = max(12, min(36, 12 + int((index - 1) / max(1, total - 1) * 24)))
    for i in range(visible):
        op = prices[i]
        cl = prices[i + 1]
        wick_hi = max(op, cl) + rng.uniform(0.1, 1.0)
        wick_lo = min(op, cl) - rng.uniform(0.1, 1.0)
        cx = int(left + (i + 0.5) * gap)
        rising = cl >= op
        candle_color = GREEN if rising else GOLD
        draw.line((cx, py(wick_hi), cx, py(wick_lo)), fill=candle_color, width=2)
        ya, yb = sorted((py(op), py(cl)))
        if yb - ya < 4:
            yb = ya + 4
        draw.rectangle((cx - candle_w // 2, ya, cx + candle_w // 2, yb),
                       fill=candle_color, outline=candle_color)
        volume_h = rng.randint(12, 42)
        draw.rectangle((cx - candle_w // 2, bottom + 12,
                        cx + candle_w // 2, bottom + 12 + volume_h),
                       fill=(53, 94, 76) if rising else (111, 82, 52))
    # Illustrative horizontal context levels only; deliberately no entry/exit marker.
    for level, label, color in [
        (lo + (hi - lo) * 0.72, "RESISTANCE", GOLD),
        (lo + (hi - lo) * 0.30, "SUPPORT", GREEN),
    ]:
        yy = py(level)
        draw.line((left, yy, right, yy), fill=color, width=2)
        draw.rounded_rectangle((right - 126, yy - 16, right - 8, yy + 14),
                               radius=6, fill=(16, 32, 26), outline=color, width=1)
        draw.text((right - 117, yy - 12), label, font=ImageFont.truetype(BOLD, 12), fill=color)
    draw.text((left, y1 - 43), "PRICE ACTION  •  VOLUME CONTEXT  •  NO SIGNAL",
              font=ImageFont.truetype(BOLD, 15), fill=MUTED)
    draw.text((x0 + 28, y1 + 16), "SYNTHETIC EXAMPLE — NOT LIVE MARKET DATA",
              font=ImageFont.truetype(BOLD, 15), fill=GOLD)


def make_slide(lesson_no: int, title: str, heading: str, body: str, index: int, total: int, dest: Path):
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(image)
    # Terminal-like grid and restrained brand treatment.
    for x in range(0, WIDTH, 80):
        d.line((x, 0, x, HEIGHT), fill=(12, 27, 23), width=1)
    for y in range(0, HEIGHT, 80):
        d.line((0, y, WIDTH, y), fill=(12, 27, 23), width=1)
    d.rounded_rectangle((78, 70, WIDTH-78, HEIGHT-70), radius=34, fill=PANEL, outline=LINE, width=3)
    d.text((130, 120), "BULLSEYE THEORY  /  LEARN  •  TRADE  •  GROW", font=ImageFont.truetype(BOLD, 24), fill=GREEN)
    d.text((130, 190), f"LESSON {lesson_no:02d}   /   STUDY MODULE", font=ImageFont.truetype(BOLD, 21), fill=GOLD)
    title_font = ImageFont.truetype(BOLD, 34)
    title_lines = wrap_text(d, title, title_font, 900)[:2]
    ty = 245
    for line in title_lines:
        d.text((130, ty), line, font=title_font, fill=WHITE)
        ty += 44
    d.line((130, 340, WIDTH-130, 340), fill=LINE, width=3)
    heading_font = ImageFont.truetype(BOLD, 42)
    body_font = ImageFont.truetype(FONT, 29)
    y = 395
    for line in wrap_text(d, heading, heading_font, 900)[:2]:
        d.text((130, y), line, font=heading_font, fill=GREEN)
        y += 58
    y += 20
    for line in wrap_text(d, body, body_font, 900)[:8]:
        d.text((130, y), line, font=body_font, fill=WHITE)
        y += 43
    draw_illustrative_chart(d, lesson_no, index, total)
    d.rounded_rectangle((130, HEIGHT-180, WIDTH-130, HEIGHT-130), radius=12, fill=(17, 34, 28), outline=LINE, width=2)
    d.text((155, HEIGHT-169), "DRAFT VOICEOVER + VISUALS  •  EDUCATIONAL ONLY  •  NOT A LIVE SIGNAL", font=ImageFont.truetype(BOLD, 18), fill=GOLD)
    d.text((WIDTH-270, HEIGHT-112), f"{index:02d} / {total:02d}", font=ImageFont.truetype(BOLD, 20), fill=MUTED)
    image.save(dest, quality=94)

def audio_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())

def srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def caption_entries(text: str, start: float, duration: float):
    words = text.split()
    groups = [words[i:i+10] for i in range(0, len(words), 10)]
    total_words = max(1, len(words))
    result, cursor = [], start
    for group in groups:
        span = duration * len(group) / total_words
        result.append((cursor, cursor + span, " ".join(group)))
        cursor += span
    return result

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def main():
    for tool in ("ffmpeg", "espeak-ng"):
        if not shutil.which(tool):
            raise RuntimeError(f"Required free local tool missing: {tool}")
    OUT.mkdir(exist_ok=True)
    manifest = {"status": "TECHNICAL_DRAFT_NOT_OWNER_APPROVED", "lessons": []}
    for n in range(1, 12):
        title, source_lines, source_path = extract_lesson(n)
        lesson_dir = OUT / f"lesson-{n:02d}"
        lesson_dir.mkdir(parents=True, exist_ok=True)
        # Title plus up to six source-derived content beats and a consistent safety close.
        beats = [(title, f"Welcome to {title}. This module is for structured learning. Study each idea carefully and use the original lesson material for full context.")]
        # Group the entire extracted source stream, not each PDF line independently.
        # Many PDF parsers emit one short fragment per line; chunking each line
        # separately created hundreds of needless slide/TTS segments. Keep the
        # spoken source intact while targeting readable ~35-word teaching beats.
        source_words = " ".join(source_lines).split()
        for beat_index, offset in enumerate(range(0, len(source_words), 35), 1):
            chunk = " ".join(source_words[offset:offset + 35])
            heading = f"KEY IDEA {beat_index:02d}"
            beats.append((heading, chunk))
        beats.append(("PRACTICE BEFORE YOU TRADE", "Treat every chart example as educational. There are no guaranteed outcomes. Define risk first, wait for confirmed evidence, and review decisions without hindsight bias."))
        total = len(beats)
        # Render all slide images and narration first, then encode the entire lesson once.
        # This avoids one expensive H.264 encode per source paragraph.
        slide_list = lesson_dir / "slides.txt"
        audio_list = lesson_dir / "audio-segments.txt"
        srt = []
        elapsed = 0.0
        audio_files = []
        slide_files = []
        for i, (heading, narration) in enumerate(beats, 1):
            audio = lesson_dir / f"audio-{i:02d}.wav"
            slide = lesson_dir / f"slide-{i:02d}.png"
            run(["espeak-ng", "-v", "en-us", "-s", "142", "-p", "38", "-a", "165", "-w", str(audio), narration])
            duration = audio_duration(audio)
            audio_files.append(audio)
            slide_files.append(slide)
            make_slide(n, title, heading, narration, i, total, slide)
            srt.extend(caption_entries(narration, elapsed, duration))
            elapsed += duration
        with audio_list.open("w", encoding="utf-8") as f:
            for audio_path in audio_files:
                f.write(f"file '{audio_path.resolve().as_posix()}'\n")
        narration_wav = lesson_dir / "narration.wav"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(audio_list),
             "-c:a", "pcm_s16le", str(narration_wav)])
        with slide_list.open("w", encoding="utf-8") as f:
            for slide_path, audio_path in zip(slide_files, audio_files):
                f.write(f"file '{slide_path.resolve().as_posix()}'\n")
                f.write(f"duration {audio_duration(audio_path):.3f}\n")
            f.write(f"file '{slide_files[-1].resolve().as_posix()}'\n")
        video = OUT / f"Bullseye-Lesson-{n:02d}-DRAFT.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(slide_list),
             "-i", str(narration_wav), "-t", f"{elapsed:.3f}", "-r", str(FPS),
             "-vf", f"scale={WIDTH}:{HEIGHT},format=yuv420p",
             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25",
             "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(video)])
        narration_master = OUT / f"Bullseye-Lesson-{n:02d}-Narration-DRAFT.mp3"
        run(["ffmpeg", "-y", "-i", str(narration_wav), "-c:a", "libmp3lame", "-b:a", "128k", str(narration_master)])
        captions = OUT / f"Bullseye-Lesson-{n:02d}-DRAFT.srt"
        # FFmpeg's concat demuxer quantizes still-image durations to the video
        # time base. Rescale subtitle timestamps to the final encoded duration
        # so the last caption cannot extend beyond the MP4 timeline.
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(video)],
            check=True, capture_output=True, text=True,
        )
        video_duration = float(probe.stdout.strip())
        caption_scale = video_duration / elapsed if elapsed > 0 else 1.0
        with captions.open("w", encoding="utf-8") as f:
            for i, (start, end, caption_text) in enumerate(srt, 1):
                f.write(f"{i}\n{srt_time(start * caption_scale)} --> {srt_time(end * caption_scale)}\n{caption_text}\n\n")
        if video_duration < 20 or not captions.stat().st_size or not narration_master.stat().st_size:
            raise RuntimeError(f"Output verification failed for lesson {n}")
        source_word_count = sum(len(x.split()) for x in source_lines)
        spoken_word_count = sum(len(text.split()) for _, text in beats)
        speech_rate_wpm = spoken_word_count * 60 / max(video_duration, 1.0)
        # Derive duration expectations from the actual source narration; never
        # pad a short lesson or stretch speech to hit an arbitrary per-lesson target.
        natural_rate = 110 <= speech_rate_wpm <= 160
        manifest["lessons"].append({
            "lesson": n, "source": source_path, "title": title,
            "video": video.name, "captions": captions.name, "narration_master": narration_master.name,
            "duration_seconds": round(video_duration, 2), "source_word_count": source_word_count,
            "spoken_word_count": spoken_word_count, "speech_rate_wpm": round(speech_rate_wpm, 1),
            "target_duration": "source-derived natural narration at 110–160 spoken words/minute; no padding",
            "duration_target_met": natural_rate, "resolution": "1920x1080",
            "video_codec": "h264", "audio_codec": "aac",
            "narration": "espeak-ng synthetic draft voice; requires human voice approval",
            "visuals": "branded slides with deterministic synthetic OHLCV chart cards and support/resistance context; static visuals are placeholders, not animated lesson-specific chart walkthroughs",
            "approval": "NOT APPROVED FOR STUDENT RELEASE"
        })
        shutil.rmtree(lesson_dir)
        target_status = "NATURAL SPEECH RATE" if natural_rate else "REVIEW SPEECH RATE"
        print(f"{target_status} lesson {n:02d}: {video.name} + {captions.name} + {narration_master.name} ({video_duration:.1f}s; spoken words={spoken_word_count}; {speech_rate_wpm:.1f} wpm)", flush=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Built {len(manifest['lessons'])} draft videos in {OUT}")

if __name__ == "__main__":
    main()
