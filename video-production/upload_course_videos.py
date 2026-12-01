#!/usr/bin/env python3
"""Upload reviewed course MP4s to Bullseye's private Supabase Storage bucket."""
from __future__ import annotations
import argparse
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MAX_FILE_SIZE = 50 * 1024 * 1024
LESSON_COUNT = 11


def build_object_path(filename: str, review: bool) -> str:
    return f"review/{filename}" if review else filename


def main() -> int:
    base_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not base_url or not service_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be configured as repository Actions secrets.")

    parser = argparse.ArgumentParser(description="Upload all 11 reviewed course MP4s privately.")
    parser.add_argument("--review", action="store_true", help="Store under review/ for admin-only preview.")
    parser.add_argument("output_dir", nargs="?", default="dist/course-videos")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    files = [output_dir / f"lesson-{number:02d}.mp4" for number in range(1, LESSON_COUNT + 1)]
    missing = [path.name for path in files if not path.is_file()]
    if missing:
        raise RuntimeError("Refusing partial upload; missing: " + ", ".join(missing))
    oversized = [(path.name, path.stat().st_size) for path in files if path.stat().st_size > MAX_FILE_SIZE]
    if oversized:
        detail = ", ".join(f"{name} ({size / 1024 / 1024:.1f} MB)" for name, size in oversized)
        raise RuntimeError("Refusing upload; free-tier 50 MB per-file limit exceeded: " + detail)

    for path in files:
        object_path = build_object_path(path.name, args.review)
        endpoint = f"{base_url}/storage/v1/object/COURSE_VIDEOS/{object_path}"
        request = Request(
            endpoint,
            data=path.read_bytes(),
            method="POST",
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Content-Type": "video/mp4",
                "x-upsert": "true",
                "Cache-Control": "private, max-age=0, no-store",
            },
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=120) as response:
                    if response.status not in (200, 201):
                        raise RuntimeError(f"{path.name}: Storage returned HTTP {response.status}.")
                    print(f"UPLOADED {object_path}: {path.stat().st_size / 1024 / 1024:.1f} MB (private bucket)")
                break
            except HTTPError as exc:
                if exc.code in (408, 429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"{path.name}: Supabase Storage rejected upload (HTTP {exc.code}); response redacted.") from None
            except URLError:
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"{path.name}: network upload failed after 3 attempts; response redacted.") from None
    destination = "review/ (admin preview only)" if args.review else "student course root (entitled students)"
    print(f"SUCCESS: {LESSON_COUNT} MP4 files are stored privately in COURSE_VIDEOS/{destination}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"COURSE VIDEO UPLOAD ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
