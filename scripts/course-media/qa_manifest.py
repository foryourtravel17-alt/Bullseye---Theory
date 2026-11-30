#!/usr/bin/env python3
"""Validate generated Bullseye course media and write a review report."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "course-media-output"

def probe(path):
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height", "-show_entries",
        "format=duration", "-of", "json", str(path)
    ], text=True)
    return json.loads(raw)

def main():
    manifest_path = OUT / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit("FAIL: manifest.json missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    lessons = manifest.get("lessons", [])
    if len(lessons) != 11:
        raise SystemExit(f"FAIL: expected 11 lesson records, found {len(lessons)}")
    rows = []
    failures = []
    for item in lessons:
        n = item["lesson"]
        video, captions, narration = (OUT / item[k] for k in ("video", "captions", "narration_master"))
        for path in (video, captions, narration):
            if not path.exists() or path.stat().st_size < 100:
                failures.append(f"Lesson {n}: missing/empty {path.name}")
        if failures and not video.exists():
            continue
        info = probe(video)
        streams = info.get("streams", [])
        v = next((s for s in streams if s.get("codec_type") == "video"), {})
        a = next((s for s in streams if s.get("codec_type") == "audio"), {})
        duration = float(info.get("format", {}).get("duration", 0))
        minimum, maximum = (720, 900) if n <= 10 else (90, 150)
        duration_ok = minimum <= duration <= maximum
        duration_status = "PASS" if duration_ok else ("SHORT DRAFT" if duration < minimum else "OVER TARGET")
        if v.get("codec_name") != "h264" or (v.get("width"), v.get("height")) != (1920, 1080):
            failures.append(f"Lesson {n}: unexpected video codec or dimensions")
        if a.get("codec_name") != "aac":
            failures.append(f"Lesson {n}: expected AAC audio")
        if not captions.exists() or not captions.read_text(encoding="utf-8").strip():
            failures.append(f"Lesson {n}: captions empty")
        rows.append((n, item["title"], round(duration, 1), item.get("source_word_count", 0),
                     duration_status))
    report = [
        "# Bullseye Theory Course Media QA",
        "",
        "**Overall:** TECHNICAL DRAFTS ONLY — NOT APPROVED FOR STUDENT RELEASE",
        "",
        "| Lesson | Title | Duration (sec) | Source words | Duration check |",
        "|---:|---|---:|---:|---|",
    ]
    report.extend(f"| {n} | {title.replace('|', '/')} | {duration} | {words} | {status} |"
                  for n, title, duration, words, status in rows)
    report += ["", "## Release blockers",
               "- Synthetic eSpeak narration requires owner voice approval.",
               "- Static text-slide visuals require chart/animation and instructional design review.",
               "- Content accuracy, spelling, captions, mobile playback and accessibility require human QA.",
               "- Target ranges: Lessons 1–10 = 720–900 seconds; Lesson 11 = 90–150 seconds.\n               - A duration PASS is only a length check, not proof of teaching completeness or quality."]
    if failures:
        report += ["", "## Technical failures"] + [f"- {x}" for x in failures]
    (OUT / "qa-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    if failures:
        raise SystemExit(f"FAIL: {len(failures)} media integrity issue(s)")
    print("PASS: 11 lesson media bundles structurally verified")

if __name__ == "__main__":
    main()
