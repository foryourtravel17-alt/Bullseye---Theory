#!/usr/bin/env python3
"""Validate generated Bullseye course media bundles and timing integrity."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "course-media-output"

def probe(path):
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height,duration,sample_rate", "-show_entries",
        "format=duration", "-of", "json", str(path)
    ], text=True)
    return json.loads(raw)

def srt_seconds(value):
    h, m, rest = value.split(":")
    sec, millis = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(millis) / 1000

def validate_captions(path, duration):
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("empty SRT captions")
    matches = re.findall(
        r"(?m)^(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})$",
        text,
    )
    if not matches:
        raise ValueError("invalid SRT timestamp structure")
    previous_end = -1.0
    for index, (start_text, end_text) in enumerate(matches, 1):
        start, end = srt_seconds(start_text), srt_seconds(end_text)
        if start < 0 or end <= start:
            raise ValueError(f"caption cue {index} has invalid start/end bounds")
        if start < previous_end - 0.02:
            raise ValueError(f"caption cue {index} overlaps the preceding cue")
        if end > duration + 1.25:
            raise ValueError(f"caption cue {index} ends after the video")
        previous_end = end
    return len(matches), previous_end

def main():
    manifest_path = OUT / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit("FAIL: manifest.json missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    lessons = manifest.get("lessons", [])
    if len(lessons) != 11:
        raise SystemExit(f"FAIL: expected 11 lesson records, found {len(lessons)}")
    rows, failures = [], []
    for item in lessons:
        n = item["lesson"]
        video, captions, narration = (OUT / item[k] for k in ("video", "captions", "narration_master"))
        for path in (video, captions, narration):
            if not path.exists() or path.stat().st_size < 100:
                failures.append(f"Lesson {n}: missing/empty {path.name}")
        if not video.exists() or not captions.exists() or not narration.exists():
            continue
        info = probe(video)
        streams = info.get("streams", [])
        v = next((s for s in streams if s.get("codec_type") == "video"), {})
        a = next((s for s in streams if s.get("codec_type") == "audio"), {})
        duration = float(info.get("format", {}).get("duration", 0))
        audio_duration = float(a.get("duration", duration))
        if v.get("codec_name") != "h264" or (v.get("width"), v.get("height")) != (1920, 1080):
            failures.append(f"Lesson {n}: unexpected video codec or dimensions")
        if a.get("codec_name") != "aac":
            failures.append(f"Lesson {n}: expected AAC audio")
        if abs(duration - audio_duration) > 1.25:
            failures.append(f"Lesson {n}: video/audio duration mismatch ({duration:.1f}s vs {audio_duration:.1f}s)")
        try:
            caption_count, last_caption = validate_captions(captions, duration)
            if last_caption <= 0:
                failures.append(f"Lesson {n}: caption timing outside video duration")
        except (ValueError, IndexError) as exc:
            failures.append(f"Lesson {n}: invalid captions ({exc})")
            caption_count = 0
            last_caption = 0
        if int(a.get("sample_rate", 0) or 0) < 22050:
            failures.append(f"Lesson {n}: AAC audio sample rate is below 22050 Hz")
        words = int(item.get("source_word_count", 0))
        spoken_words = int(item.get("spoken_word_count", words))
        speech_rate = spoken_words * 60 / max(duration, 1.0)
        target_status = "NATURAL" if 110 <= speech_rate <= 160 else "REVIEW RATE"
        if words < 600:
            editorial_status = "SHORT SOURCE — DEPTH REVIEW"
        elif words > 2200:
            editorial_status = "LONG SOURCE — PACING REVIEW"
        else:
            editorial_status = "EDITORIAL REVIEW"
        rows.append((n, item["title"], round(duration, 1), words, round(speech_rate, 1), caption_count, target_status, editorial_status))
    report = [
        "# Bullseye Theory Course Media QA", "",
        "**Overall:** TECHNICAL DRAFTS ONLY — NOT APPROVED FOR STUDENT RELEASE", "",
        "| Lesson | Title | Duration (sec) | Source words | Spoken WPM | Captions | Speech-rate check | Editorial status |",
        "|---:|---|---:|---:|---:|---:|---|---|",
    ]
    report.extend(f"| {n} | {title.replace('|', '/')} | {duration} | {words} | {rate} | {captions} | {target_status} | {status} |"
                  for n, title, duration, words, rate, captions, target_status, status in rows)
    report += [
        "", "## Release blockers",
        "- Synthetic eSpeak narration requires owner voice approval.",
        "- Synthetic OHLCV chart cards are static illustrative placeholders, not animated lesson-specific chart walkthroughs; instructional design review is required.",
        "- Short source modules need a learning-objective/example/practice completeness review; long modules need pacing and section-break review. Do not pad silence or artificially slow narration.",
        "- Content accuracy, captions, spelling, accessibility, audio mix, and Android/Chromebook playback require human QA.",
        "- A technical PASS confirms file integrity and timing only, not teaching completeness or owner approval.",
    ]
    if failures:
        report += ["", "## Technical failures"] + [f"- {x}" for x in failures]
    (OUT / "qa-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    if failures:
        raise SystemExit(f"FAIL: {len(failures)} media integrity issue(s)")
    print("PASS: 11 lesson media bundles structurally and temporally verified")

if __name__ == "__main__":
    main()
