#!/usr/bin/env python3
"""Build deterministic, watermarked draft course videos from the lesson HTML.

No network calls, paid services, market feeds, or customer data are used.
Outputs are technical drafts, not owner-approved final course recordings.
"""
from __future__ import annotations

import html
import json
import re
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
WIDTH, HEIGHT, FPS = 1920, 1080, 30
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
        if len(s) < 35 or len(s) > 1100:
            continue
        if s.lower() in IGNORE or s.lower() in seen:
            continue
        if re.fullmatch(r"[\W\d_]+", s):
            continue
        seen.add(s.lower())
        out.append(s)
    return out

def extract_lesson(n: int) -> tuple[str, list[str], str]:
    path = ROOT / f"lesson-{n}.html"
    if not path.exists():
        raise FileNotFoundError(f"Missing lesson source: {path}")
    raw = path.read_text(encoding="utf-8")
    title_match = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
    title = re.sub(r"\s+", " ", html.unescape(title_match.group(1))).strip() if title_match else f"Lesson {n}"
    parser = VisibleText()
    parser.feed(raw)
    lines = clean_lines("\n".join(parser.parts))
    if len(lines) < 3:
        raise RuntimeError(f"Not enough readable lesson text in {path}")
    # Keep the first six meaningful source paragraphs/headings for a concise draft.
    chosen = lines[:6]
    return title, chosen, path.relative_to(ROOT).as_posix()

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
    d.text((130, 250), title[:95], font=ImageFont.truetype(BOLD, 38), fill=WHITE)
    d.line((130, 330, WIDTH-130, 330), fill=LINE, width=3)
    heading_font = ImageFont.truetype(BOLD, 54)
    body_font = ImageFont.truetype(FONT, 38)
    y = 395
    for line in wrap_text(d, heading, heading_font, WIDTH-300)[:2]:
        d.text((130, y), line, font=heading_font, fill=GREEN)
        y += 70
    y += 25
    for line in wrap_text(d, body, body_font, WIDTH-300)[:7]:
        d.text((130, y), line, font=body_font, fill=WHITE)
        y += 58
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
        for i, line in enumerate(source_lines, 1):
            beats.append((f"KEY IDEA {i:02d}", line))
        beats.append(("PRACTICE BEFORE YOU TRADE", "Treat every chart example as educational. There are no guaranteed outcomes. Define risk first, wait for confirmed evidence, and review decisions without hindsight bias."))
        total = len(beats)
        concat_file = lesson_dir / "segments.txt"
        srt = []
        elapsed = 0.0
        segment_files = []
        for i, (heading, narration) in enumerate(beats, 1):
            audio = lesson_dir / f"audio-{i:02d}.wav"
            slide = lesson_dir / f"slide-{i:02d}.png"
            segment = lesson_dir / f"segment-{i:02d}.mp4"
            run(["espeak-ng", "-v", "en-us", "-s", "142", "-p", "38", "-a", "165", "-w", str(audio), narration])
            duration = audio_duration(audio)
            make_slide(n, title, heading, narration, i, total, slide)
            # Slow, subtle push-in keeps the slide from feeling entirely static.
            vf = f"scale={WIDTH}:{HEIGHT},zoompan=z='min(zoom+0.00025,1.035)':d=1:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(slide), "-i", str(audio),
                 "-vf", vf, "-t", f"{duration:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "24", "-c:a", "aac", "-b:a", "128k", "-shortest", str(segment)])
            segment_files.append(segment)
            srt.extend(caption_entries(narration, elapsed, duration))
            elapsed += duration
        with concat_file.open("w", encoding="utf-8") as f:
            for seg in segment_files:
                f.write(f"file '{seg.resolve().as_posix()}'\n")
        video = OUT / f"Bullseye-Lesson-{n:02d}-DRAFT.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
             "-c", "copy", "-movflags", "+faststart", str(video)])
        captions = OUT / f"Bullseye-Lesson-{n:02d}-DRAFT.srt"
        with captions.open("w", encoding="utf-8") as f:
            for i, (start, end, text) in enumerate(srt, 1):
                f.write(f"{i}\n{srt_time(start)} --> {srt_time(end)}\n{text}\n\n")
        # Verify output metadata and non-empty caption/video files.
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=noprint_wrappers=1:nokey=1", str(video)],
                               check=True, capture_output=True, text=True)
        duration = float(probe.stdout.strip())
        if duration < 20 or not captions.stat().st_size:
            raise RuntimeError(f"Output verification failed for lesson {n}")
        manifest["lessons"].append({
            "lesson": n, "source": source_path, "title": title,
            "video": video.name, "captions": captions.name,
            "duration_seconds": round(duration, 2), "resolution": "1920x1080",
            "video_codec": "h264", "audio_codec": "aac",
            "narration": "espeak-ng synthetic draft voice; requires human voice approval",
            "visuals": "generated educational text slides with slow zoom; requires visual review",
            "approval": "NOT APPROVED FOR STUDENT RELEASE"
        })
        print(f"PASS lesson {n:02d}: {video.name} ({duration:.1f}s)")
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Built {len(manifest['lessons'])} draft videos in {OUT}")

if __name__ == "__main__":
    main()
