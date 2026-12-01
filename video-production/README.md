# Bullseye Theory — instructor video production

Free-first local rendering for the 11 existing course lessons.

## Outputs
- 1920×1080, 30 fps MP4, hard maximum 300 seconds per lesson
- Supplied voice recording, or a local eSpeak NG draft voice
- Burned-in subtitles and a separate SRT
- Branded thumbnail and course-video index
- Institutional obsidian / lime / gold slide visuals

This is a narrated instructor presentation, not a talking-head avatar. It uses original course narration and illustrative chart graphics. The confirmed course language is English (India): narration, subtitles, slide text, labels and examples remain in English throughout all 11 lessons. No trading outcome is promised.

## Run locally
Requirements: Python 3.11+, FFmpeg with libx264 and subtitles/libass support, eSpeak NG, and Pillow.

~~~bash
python -m pip install -r video-production/requirements.txt
python video-production/render_course_videos.py --dry-run
python video-production/render_course_videos.py --lessons all --voice en-in
~~~

Outputs go to dist/course-videos/. Use --lessons lesson-01,lesson-02 for a sample. For a more natural instructor voice, place a recording at video-production/voiceovers/lesson-01.wav (MP3 and M4A are also accepted). A matching recording replaces draft TTS for that lesson.

## Hybrid source support and rights gate
Optional supplementary footage can be placed at video-production/approved-media/lesson-01.mp4. It is only used when a matching lesson-01.license.json is present and declares:

~~~json
{
  "rights_holder": "Creator or rights holder",
  "source_url": "https://example.com/source",
  "license_name": "Commercial redistribution permission",
  "permission_reference": "Written permission / licence reference",
  "redistribution_allowed": true
}
~~~

This declaration is a required gate, not legal verification. Keep the actual written permission. Do not use a paid course video merely because you own a copy or have access to it. If redistribution rights are absent or unclear, use it only as a private study reference and create original narration and visuals. These ignored local input folders are not sent to GitHub; to use your own voice tracks or licensed B-roll, run the renderer on the computer that holds those files. The hosted GitHub workflow intentionally renders only the original scripts with its free local draft voice.

## GitHub Actions
Changes to the approved lesson manifest or renderer on `main` automatically trigger **Render Bullseye Course Videos**. It renders all 11 lessons by default. You can also open Actions → Render Bullseye Course Videos → Run workflow to select lessons or override the voice. Review artifacts are uploaded only when the GitHub repository is private; for this public repository, the upload is deliberately skipped so paid course videos are not exposed. Local runs save the MP4s under dist/course-videos/. The workflow never commits binaries. The live website only displays student-approved videos from the private course root; administrator review drafts use a separate private prefix.

## Important release boundary
The repository is public, so MP4s, voice tracks, third-party footage and model files must never be committed here. The current course Worker protects the /videos/ URL namespace, but that does not make a public GitHub file private. Renders remain build artifacts until transferred to a private course-storage bucket and delivered through authenticated, short-lived URLs. Do not advertise recorded videos as included until the private delivery path has been tested and all 11 final videos pass review.

## Review checklist
- Listen to the full narration; check Indian market terms and numbers.
- Confirm each slide matches the spoken section and examples are hypothetical.
- Check captions, spelling, clipping, black frames and opening/closing.
- Confirm no live-data implication, profit promise, external watermark or unlicensed source.
- Approve every MP4 before private upload.


## Five-minute lesson limit
The manifest is checked against a conservative 110-words-per-minute estimate before rendering. The renderer then checks both the selected voiceover and the final MP4 duration; any lesson over 300 seconds fails the build rather than being silently cut off. The expanded instructor scripts contain approximately 331–523 spoken words per lesson. The renderer checks the conservative 110-words-per-minute estimate, then validates the actual voiceover and MP4 duration against the five-minute ceiling. A short duration is not a substitute for instructor review or adequate teaching depth.


## Private course delivery
The live Supabase project has a private `COURSE_VIDEOS` bucket restricted to MP4 files and 50 MB per file. The `get-course-video-url` Edge Function verifies the caller's Supabase session and active, payment-verified course entitlement (or server-owned admin flag), then returns a 15-minute signed URL. The Edge Function is JWT-protected and the signed URL is not written into the database or source repository. The shared lesson client asks for an admin-only review URL first, then falls back to the student-approved course video. Non-admin users cannot access the review/ prefix. The client never exposes the service-role key.

To enable automatic private staging, add the server-only service-role key as the GitHub Actions secret `SUPABASE_SERVICE_ROLE_KEY` in this repository. The workflow checks that this secret exists before spending time rendering. The project URL is already configured in the workflow. Never put the service-role key in source code, browser configuration, or chat. A script/renderer update on `main` automatically renders all 11 lessons and stages them under the private `review/` prefix. The default `publish_approved=false` uploads all 11 MP4s under `review/` for admin-only preview. Sign in as the site administrator and open each lesson page to review the draft video. Only after approving every MP4, run the workflow again with `publish_approved=true`; that uploads the same lesson files to the private bucket root where active, payment-verified students can access them. The uploader preflights all 11 files and enforces the Free project's 50 MB per-file limit before sending anything to the private bucket. The private bucket has a 1 GB total Free quota; actual available space depends on existing project storage usage.
