import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import {
  cookieValue,
  isProtectedCourseAsset,
  isInternalPath,
  normalizedPath,
  safeFilePath,
  tokenExpiry
} from "../server.mjs";

test("paid root lesson pages are protected", () => {
  for (const n of [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]) {
    assert.equal(isProtectedCourseAsset("/lesson-" + n + ".html"), true);
  }
});

test("free Lesson 1 remains public", () => {
  assert.equal(isProtectedCourseAsset("/lesson-1.html"), false);
});

test("protected directory paths are gated", () => {
  for (const p of ["/lessons/lesson-2.html", "/course-assets/chart.svg", "/downloads/guide.pdf", "/pdf/lesson-3.pdf", "/videos/lesson-4.mp4", "/lessons/what-is-trading.pdf", "/lessons/lesson-2-how-financial-markets-work.pdf", "/lessons/lesson_10_trading_psychology_and_discipline.pptx"]) {
    assert.equal(isProtectedCourseAsset(p), true, p);
  }
});

test("encoded and mixed-case paid lesson paths remain protected", () => {
  assert.equal(isProtectedCourseAsset("/%6cesson-2.html"), true);
  assert.equal(isProtectedCourseAsset("/LESSON-11.HTML"), true);
  assert.equal(isProtectedCourseAsset("/folder/../lesson-7.html"), true);
});

test("malformed encoded paths fail closed", () => {
  assert.equal(normalizedPath("/lesson-%ZZ.html"), null);
  assert.equal(isProtectedCourseAsset("/lesson-%ZZ.html"), true);
});

test("path traversal cannot escape the repository root", () => {
  assert.equal(safeFilePath("/../../../../etc/passwd"), null);
  assert.equal(safeFilePath("/%2e%2e/%2e%2e/etc/passwd"), null);
  assert.ok(safeFilePath("/index.html")?.endsWith("/index.html"));
});

test("cookie parser returns only the named cookie", () => {
  assert.equal(cookieValue("other=1; bt_course_session=abc.def.ghi; more=2"), "abc.def.ghi");
  assert.equal(cookieValue("other=1"), "");
});

test("JWT expiry is parsed and malformed tokens fail closed", () => {
  const payload = Buffer.from(JSON.stringify({ exp: 2000000000 })).toString("base64url");
  assert.equal(tokenExpiry("header." + payload + ".signature"), 2000000000);
  assert.equal(tokenExpiry("not-a-jwt"), 0);
});

test("repository internals are never publicly served", () => {
  for (const p of ["/.mcp.json", "/.github/workflows/deploy-cloudflare.yml", "/supabase/config.toml", "/docs/RENDER_SECURE_COURSE_RUNTIME.md", "/scripts/check_launch_pages.py", "/server.mjs", "/package.json"]) {
    assert.equal(isInternalPath(p), true, p);
  }
  assert.equal(isInternalPath("/"), false);
  assert.equal(isInternalPath("/assets/site.css"), false);
});

test("all 11 lesson quiz interfaces match the server-side answer-key contract", async () => {
  const { readFile } = await import("node:fs/promises");
  const { fileURLToPath } = await import("node:url");
  const { dirname, resolve } = await import("node:path");
  const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const grading = await readFile(resolve(root, "supabase/functions/grade-quiz/grading.ts"), "utf8");
  const answerKeys = new Map();
  // Parse the lesson-number keys and answer arrays from the server-owned grading map.
  for (const match of grading.matchAll(/^\s*(\d+):\s*\[([^\]]+)\]/gm)) {
    answerKeys.set(Number(match[1]), [...match[2].matchAll(/["']([^"']+)["']/g)].map((item) => item[1]));
  }
  assert.equal(answerKeys.size, 11, "the server must define one answer key for every lesson");

  for (let lesson = 1; lesson <= 11; lesson += 1) {
    const html = await readFile(resolve(root, `lesson-${lesson}.html`), "utf8");
    const groups = new Map();
    for (const match of html.matchAll(/<label[^>]*>\s*<input[^>]*name=["']([^"']+)["'][^>]*value=["']([^"']+)["'][^>]*>([\s\S]*?)<\/label>/gi)) {
      const name = match[1];
      const value = match[2];
      if (!groups.has(name)) groups.set(name, []);
      groups.get(name).push(value);
    }
    const usesLetters = lesson === 1 || lesson === 2 || lesson === 11;
    const expectedNames = Array.from({ length: 5 }, (_, index) => usesLetters ? `q${index + 1}` : `q${index}`);
    const actualNames = [...groups.keys()].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
    assert.deepEqual(actualNames, expectedNames, `lesson ${lesson} must render five quiz questions using the server contract`);
    const key = answerKeys.get(lesson);
    assert.equal(key.length, 5, `lesson ${lesson} must have five server-side answers`);
    for (let index = 0; index < expectedNames.length; index += 1) {
      const options = groups.get(expectedNames[index]);
      assert.ok(options.length >= 2, `lesson ${lesson} question ${index + 1} must have at least two options`);
      assert.ok(options.includes(key[index]), `lesson ${lesson} question ${index + 1} answer key must exist in the rendered options`);
    }
  }
});

test("public course pages are course-first, manual-only, and disclose the current media gap", async () => {
  const { readFile } = await import("node:fs/promises");
  const { fileURLToPath } = await import("node:url");
  const { dirname, resolve } = await import("node:path");
  const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const membership = await readFile(resolve(root, "membership.html"), "utf8");
  const payment = await readFile(resolve(root, "payment.html"), "utf8");
  const terms = await readFile(resolve(root, "terms.html"), "utf8");
  for (const page of [membership, payment, terms]) {
    assert.match(page, /Complete Course/);
    assert.match(page, /₹999/);
    assert.doesNotMatch(page, /₹1,999|₹9,999|Premium Bundle|Premium Telegram|Bullseye India Indicator|Website Analyzer/);
  }
  assert.match(membership, /11 interactive lesson pages/);
  assert.match(membership, /85-day access/);
  assert.match(membership, /recorded video library is not included/i);
  assert.match(membership, /Do not send money/i);
  assert.match(membership, /Payment methods are inactive/i);
  assert.match(payment, /does not collect money or transaction details/i);
  assert.match(terms, /Only the Complete Course is offered in this release/);
});

test("course dashboard exposes only existing, entitlement-protected study downloads", async () => {
  const { readFile, stat } = await import("node:fs/promises");
  const { fileURLToPath } = await import("node:url");
  const { dirname, resolve } = await import("node:path");
  const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const dashboard = await readFile(resolve(root, "dashboard.html"), "utf8");
  const assets = [...dashboard.matchAll(/["'](lessons\/[^"']+\.(?:pdf|pptx))["']/g)].map((item) => item[1]);
  assert.equal(assets.length, 16, "10 lesson PDFs and 6 slide decks should be linked");
  assert.match(dashboard, /const resources=active/);
  for (const asset of assets) {
    assert.ok(isProtectedCourseAsset("/" + asset), asset + " must require active course entitlement");
    const info = await stat(resolve(root, asset));
    assert.ok(info.isFile() && info.size > 0, asset + " must exist and be non-empty");
  }
});

test("homepage and membership page do not advertise a recorded video library", async () => {
  const { readFile } = await import("node:fs/promises");
  const { fileURLToPath } = await import("node:url");
  const { dirname, resolve } = await import("node:path");
  const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const home = await readFile(resolve(root, "index.html"), "utf8");
  const membership = await readFile(resolve(root, "membership.html"), "utf8");
  for (const page of [home, membership]) {
    assert.doesNotMatch(page, /recorded video breakdowns|video breakdowns|VIDEO BREAKDOWNS|PDF \\+ VIDEO/i);
  }
  assert.match(home, /PRACTICE EXERCISES/);
  assert.match(home, /A recorded video library is not included in the current release candidate/);
});


test("course resource library links only existing protected study files", async () => {
  const page = await readFile(new URL("../lessons/resources.html", import.meta.url), "utf8");
  const pdfLinks = [...page.matchAll(/href="([^"]+\.pdf)"/g)].map((match) => match[1]);
  const slideLinks = [...page.matchAll(/href="([^"]+\.pptx)"/g)].map((match) => match[1]);
  assert.equal(pdfLinks.length, 10, "all ten current PDF modules must be linked");
  assert.equal(slideLinks.length, 6, "all six current slide decks must be linked");
  for (const link of [...pdfLinks, ...slideLinks]) {
    assert.ok(existsSync(new URL("../lessons/" + link, import.meta.url)), "missing study asset: " + link);
  }
  assert.match(page, /Lesson 11[\s\S]*online revision lesson/i);
  assert.match(page, /recorded video[\s\S]*not included yet/i);
});

test("chart drills page contains eleven hypothetical, printable exercises with answer reviews", async () => {
  const page = await readFile(new URL("../lessons/chart-drills.html", import.meta.url), "utf8");
  assert.equal((page.match(/class="drill"/g) || []).length, 11);
  assert.equal((page.match(/<svg\b/g) || []).length, 11);
  assert.equal((page.match(/<details\b/g) || []).length, 11);
  assert.match(page, /hypothetical|illustrative/i);
  assert.match(page, /not live market data/i);
  assert.match(page, /window\.print\(\)/);
});

test("dashboard links the protected resources and chart drills pages", async () => {
  const page = await readFile(new URL("../dashboard.html", import.meta.url), "utf8");
  assert.ok(page.includes('href="lessons/resources.html"'));
  assert.ok(page.includes('href="lessons/chart-drills.html"'));
  assert.equal(isProtectedCourseAsset("/lessons/resources.html"), true);
  assert.equal(isProtectedCourseAsset("/lessons/chart-drills.html"), true);
});

test("indicator entitlement administration stays owner-only and payment verification is explicit", async () => {
  const { readFile } = await import("node:fs/promises");
  const { fileURLToPath } = await import("node:url");
  const { dirname, resolve } = await import("node:path");
  const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const admin = await readFile(resolve(root, "admin.html"), "utf8");
  const retiredMigration = await readFile(resolve(root, "supabase/migrations/20261113140000_add_indicator_membership_365d.sql"), "utf8");
  const manualMigration = await readFile(resolve(root, "supabase/migrations/20261126110000_manual_indicator_entitlements.sql"), "utf8");
  const hardeningMigration = await readFile(resolve(root, "supabase/migrations/20261201120000_require_verified_payment_for_indicator_activation.sql"), "utf8");
  assert.match(admin, /admin_list_indicator_members/);
  assert.match(admin, /admin_set_indicator_access/);
  assert.match(admin, /id="indicatorVerified" type="checkbox"/);
  assert.match(admin, /verify&&!existing\?\.payment_verified&&!confirm\(/);
  assert.match(admin, /!verify&&existing\?\.payment_verified&&!confirm\(/);
  assert.match(admin, /indicatorMembers\.forEach\(member=>select\.add/);
  assert.match(admin, /No analyzer access is granted until payment_verified is true/);
  assert.doesNotMatch(admin, /SERVICE_ROLE_KEY|service_role/i);
  // The historical automatic-payment migration must remain an executable no-op.
  assert.match(retiredMigration, /INTENTIONALLY NO-OP/);
  assert.doesNotMatch(retiredMigration, /^\s*(create|alter|drop|grant|revoke)\b/im);
  // Manual entitlement setup is the only supported table/admin-RPC path.
  assert.match(manualMigration, /create table if not exists public\.indicator_access/);
  assert.match(manualMigration, /if not public\.is_admin\(\)/);
  assert.match(manualMigration, /enable row level security/);
  assert.match(manualMigration, /revoke all on table public\.indicator_access from public, anon, authenticated/);
  // New admin RPC hardening rejects an activation without explicit verified payment.
  assert.match(hardeningMigration, /if make_active and verify_payment is distinct from true then/);
  assert.match(hardeningMigration, /Independent payment verification is required before activation/);
});


test("Market Lab offline cache is limited to the public educational demo shell", async () => {
  const { readFile } = await import("node:fs/promises");
  const { fileURLToPath } = await import("node:url");
  const { dirname, resolve } = await import("node:path");
  const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const page = await readFile(resolve(root, "terminal.html"), "utf8");
  const worker = await readFile(resolve(root, "terminal-sw.js"), "utf8");
  assert.match(page, /navigator\.serviceWorker\.register\(["']\/terminal-sw\.js["']\)/);
  assert.match(page, /id="offlineStatus"/);
  assert.match(worker, /const CACHE_NAME = "bullseye-terminal-shell-v1"/);
  assert.match(worker, /const SHELL_URLS = \["\/terminal\.html", "\/market-briefs\.json"\]/);
  assert.match(worker, /url\.pathname === ["']\/terminal\.html["']/);
  assert.match(worker, /url\.pathname === ["']\/market-briefs\.json["']/);
  assert.doesNotMatch(worker, /lesson-[0-9]|course-assets|\/auth\.html|\/dashboard\.html|\/payment\.html/);
  assert.match(worker, /Explicit allow-list: for every other path, do not intercept or cache/);
});


test("signed-in admins route to the protected admin panel while students use the dashboard", async () => {
  const { readFile } = await import("node:fs/promises");
  const auth = await readFile(new URL("../auth.js", import.meta.url), "utf8");
  const dashboard = await readFile(new URL("../dashboard.html", import.meta.url), "utf8");
  assert.match(auth, /async function authenticatedRedirectTarget\(session\)/);
  assert.match(auth, /profile\?\.is_admin === true \|\| profile\?\.role === "admin"/);
  assert.match(auth, /new URL\("admin\.html", window\.location\.href\)/);
  assert.match(auth, /return redirectTarget\(\);/);
  assert.match(dashboard, /adminLink\.href=["']admin\.html["']/);
  assert.match(dashboard, /adminLink\.textContent=["']ADMIN PANEL["']/);
});


test("Cloudflare bundles protected lessons pages so the Worker can entitlement-gate them", async () => {
  const ignore = await readFile(new URL("../.assetsignore", import.meta.url), "utf8");
  const rules = ignore.split(/\\r?\\n/).map(line => line.trim());
  assert.ok(!rules.some(rule => ["lessons/", "/lessons/", "lessons/**", "/lessons/**"].includes(rule)),
    "the entire lessons directory must not be excluded from the Worker asset bundle");
  for (const path of ["../lessons/chart-drills.html", "../lessons/resources.html"]) {
    const page = await readFile(new URL(path, import.meta.url), "utf8");
    assert.match(page, /Bullseye|Chart Drills|study library/i);
  }
});
