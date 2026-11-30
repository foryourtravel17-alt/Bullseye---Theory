#!/usr/bin/env python3
"""Dependency-free source checks for Bullseye Theory launch pages."""
from html.parser import HTMLParser
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    "index.html", "auth.html", "privacy.html", "legal.html",
    "disclaimer.html", "payment.html", "membership.html", "terms.html",
    "refund.html", "gateway.html",
]
SUPPORT = "eyetheorybulls@gmail.com"
PLACEHOLDERS = (
    "replace this section with your final customer-support email",
    "your support email here",
    "lorem ipsum",
)

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title_depth = 0
        self.title = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.title_depth += 1
        if tag in ("a", "link", "script", "img"):
            target = attrs.get("href") or attrs.get("src")
            if target:
                self.links.append((tag, target))
    def handle_endtag(self, tag):
        if tag == "title" and self.title_depth:
            self.title_depth -= 1
    def handle_data(self, data):
        if self.title_depth:
            self.title.append(data)

errors = []
pages_workflow = ROOT / ".github/workflows/deploy-pages.yml"
if pages_workflow.exists():
    errors.append("deploy-pages.yml must remain absent: public static publishing bypasses the Worker entitlement gate")
titles = {}
for rel in PAGES:
    path = ROOT / rel
    if not path.is_file():
        errors.append(f"Missing required page: {rel}")
        continue
    source = path.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(source)
    title = "".join(parser.title).strip()
    if not title:
        errors.append(f"{rel}: missing <title>")
    elif title in titles:
        errors.append(f"{rel}: duplicate title also used by {titles[title]}")
    else:
        titles[title] = rel
    lower = source.lower()
    for marker in PLACEHOLDERS:
        if marker in lower:
            errors.append(f"{rel}: unresolved placeholder: {marker}")
    if rel in ("privacy.html", "payment.html", "membership.html", "terms.html", "refund.html"):
        if SUPPORT not in source:
            errors.append(f"{rel}: support email missing")
    for tag, target in parser.links:
        target = target.strip()
        if not target or target.startswith(("#", "/", "http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
            continue
        target_path = target.split("#", 1)[0].split("?", 1)[0]
        if not target_path:
            continue
        if not (ROOT / target_path).exists():
            errors.append(f"{rel}: broken local {tag} target: {target}")

membership = ROOT / "membership.html"
if membership.is_file():
    text = membership.read_text(encoding="utf-8").lower()
    for phrase in ("enrollment closed", "payment methods", "do not send money"):
        if phrase not in text:
            errors.append(f"membership.html: missing launch safety phrase: {phrase}")



index = ROOT / "index.html"
if index.is_file():
    source = index.read_text(encoding="utf-8")
    if 'href="https://bullseye-theory.foryourtravel17.workers.dev/"' not in source:
        errors.append("index.html: canonical URL must use the Cloudflare production origin, not a preview URL")
    if "bullseye-theory-secure-preview.onrender.com" in source:
        errors.append("index.html: canonical URL must never point to the Render preview")
    for phrase in ("MANUAL ENROLMENT", "NO ONLINE CHECKOUT", "₹999", "VIEW COURSE ACCESS", "11 LESSONS"):
        if phrase not in source:
            errors.append(f"index.html: missing closed-enrollment marker: {phrase}")
    if "START THE COURSE" in source or "ENROLL NOW" in source:
        errors.append("index.html: active enrollment CTA is not allowed while checkout is closed")
    if 'bullseye-v3.css?v=20261116-1' not in source:
        errors.append("index.html: terminal HUD CSS cache-busting version must be updated")
    if 'bullseye-v3.css?v=20261002-7' in source:
        errors.append("index.html: stale CSS cache-busting version remains")

styles = ROOT / "bullseye-v3.css"
if styles.is_file():
    css = styles.read_text(encoding="utf-8")
    if "\\n." in css or "\\n\\n" in css:
        errors.append("bullseye-v3.css: literal backslash-n sequences break appended visual rules")
    for selector in (".bt-footer-brand", ".bt-status-strip", ".bt-closed-price"):
        if selector not in css:
            errors.append(f"bullseye-v3.css: missing launch design selector: {selector}")

payment = ROOT / "payment.html"
if payment.is_file():
    source = payment.read_text(encoding="utf-8")
    lower = source.lower()
    if r"\n<section" in source:
        errors.append("payment.html: literal escaped newline is present before the indicator plan")
    if "website-based historical analyzer" not in lower or "<h2>website analyzer</h2>" not in lower:
        errors.append("payment.html: indicator description must match the website analyzer v1 product")
    for phrase in ("premium telegram", "website analyzer", "bullseye india indicator", "₹1,999", "₹9,999"):
        if phrase in lower:
            errors.append(f"payment.html: non-course product must not appear in the public course activation page: {phrase}")
    if "<h2>bullseye theory complete course</h2>" not in lower or "₹999" not in source:
        errors.append("payment.html: the ₹999 Complete Course must be the only public activation offer")

membership_source = (ROOT / "membership.html").read_text(encoding="utf-8").lower()
for phrase in ("premium bundle", "bullseye india indicator", "₹1,999", "₹9,999"):
    if phrase in membership_source:
        errors.append(f"membership.html: non-course product must not be promoted in the course-first release: {phrase}")
if "complete course" not in membership_source or "₹999" not in membership_source:
    errors.append("membership.html: the ₹999 Complete Course must be the only public offer")
if "recorded video library is not included" not in membership_source:
    errors.append("membership.html: disclose that recorded videos are not included in the current release candidate")

for rel in ("privacy.html", "legal.html"):
    path = ROOT / rel
    if path.is_file():
        lower = path.read_text(encoding="utf-8").lower()
        if "cloudflare" not in lower:
            errors.append(f"{rel}: current website hosting provider Cloudflare is missing")


# Gateway social destinations are owner-confirmed; keep browser-safe links (no app-only deep links).
gateway = ROOT / "gateway.html"
if gateway.is_file():
    source = gateway.read_text(encoding="utf-8")
    for target in (
        "https://www.instagram.com/bullseye_theory/",
        "https://wa.me/918503863566",
    ):
        if target not in source:
            errors.append("gateway.html: missing official social destination: " + target)
    telegram_destinations = (
        "https://t.me/bullseye_theory",
        "https://web.telegram.org/k/#@bullseye_theory",
    )
    if not any(target in source for target in telegram_destinations):
        errors.append("gateway.html: missing official browser-safe Telegram destination")
    if "tg://" in source.lower():
        errors.append("gateway.html: remove Telegram app-only deep links; retain a browser-safe Telegram link")

indicator = ROOT / "indicator/indicator.html"
if indicator.is_file():
    source = indicator.read_text(encoding="utf-8")
    if "PREVIEW ONLY" not in source or "Pine/Node runtime parity has not been verified" not in source:
        errors.append("indicator/indicator.html: explicit preview and parity disclaimer is required")


if errors:
    print("LAUNCH PAGE CHECKS FAILED")
    for err in errors:
        print(f"- {err}")
    sys.exit(1)
print(f"PASS: checked {len(PAGES)} launch pages; {len(titles)} unique titles; local targets and safety copy verified.")
