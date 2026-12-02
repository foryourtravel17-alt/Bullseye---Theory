# Bullseye Theory — zero-cost course media draft pipeline

This pipeline produces a first-pass, reviewable video and subtitle draft for each of Lessons 1–11.

## What it does
- Reads the existing lesson HTML pages as the source of truth.
- Creates branded 1920×1080 scene cards with deterministic synthetic OHLCV chart panels, support/resistance context, volume bars, and an explicit not-live-data label. These remain static illustrative placeholders, not fully animated lesson-specific chart walkthroughs.
- Generates a temporary synthetic English narration locally with eSpeak NG.
- Produces one H.264/AAC MP4, one SRT caption file, and one combined MP3 narration master per lesson.
- Verifies MP4 codecs/dimensions, audio-video duration alignment, SRT timestamp bounds, and non-empty media files. Reports source-depth flags without padding videos.
- Writes a manifest recording source, duration, codecs, narration master, duration-target status, and approval state.
- Uploads the output folder as a GitHub Actions artifact; no public website upload.

## Run
The GitHub Actions workflow runs on a push to this pipeline branch or via manual workflow dispatch. It installs only free Ubuntu packages and Python libraries. No API key, paid AI service, market feed, customer record, payment, or external storage is used.

For local use:
`python3 -m pip install pillow pypdf python-pptx
sudo apt-get install ffmpeg espeak-ng
python3 scripts/course-media/render_lessons.py`

## Important quality status
These are **technical drafts, not final course videos**. eSpeak NG is a robotic placeholder voice; visuals are source-derived static text slides, not the premium animated chart lessons originally envisioned. The subtitles are generated from the exact narration text and require human timing/readability review. The manifest explicitly keeps every lesson unapproved.

Before student release, separately approve:
1. Narration voice and pronunciation.
2. Accuracy against the full lesson PDF/PPTX and quiz.
3. Chart/animation quality and all illustrative examples.
4. Captions, spelling, timing, and accessibility.
5. Audio mix and mobile playback on Android and Chromebook.

Do not publish these draft artifacts, add them to a public course page, or treat them as completed final lessons. A future pass can replace the draft voice and slide scenes with approved narration and custom chart animations without changing the build contract.


## Duration and editorial QA
The renderer preserves all extracted source narration and derives a spoken-word rate for each output. The technical speech-rate check is 110–160 spoken words per minute; it is a timing sanity check, not a teaching-quality score. There is no fixed 12–15 minute target for every module, and the build never pads silence or slows speech merely to hit a runtime. Very short source text is flagged for learning-objective/example/practice review; unusually long source text is flagged for pacing and section-break review. A natural speech-rate pass is not content approval.
