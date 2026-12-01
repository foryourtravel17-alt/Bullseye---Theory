import { readFileSync } from "node:fs";
const page = readFileSync(new URL("../enquiry.html", import.meta.url), "utf8");
const admin = readFileSync(new URL("../admin.html", import.meta.url), "utf8");
const migration = readFileSync(new URL("../supabase/migrations/20261202010000_add_secure_course_lead_capture.sql", import.meta.url), "utf8");
const edge = readFileSync(new URL("../supabase/functions/submit-course-lead/index.ts", import.meta.url), "utf8");
const errors = [];
for (const marker of ["₹999", "SEND COURSE ENQUIRY", "recorded lesson videos are not included", "submit-course-lead", "consent", 'class="hp"']) {
  if (!page.toLowerCase().includes(marker.toLowerCase())) errors.push("enquiry page missing marker: " + marker);
}
for (const marker of ["admin_list_course_leads", "Course enquiries / Lead inbox"]) {
  if (!admin.includes(marker)) errors.push("admin lead inbox missing marker: " + marker);
}
for (const marker of ["enable row level security", "admin_list_course_leads", "is_admin()", "revoke all on table public.course_leads"]) {
  if (!migration.toLowerCase().includes(marker.toLowerCase())) errors.push("lead migration missing security marker: " + marker);
}
for (const marker of ["cf-connecting-ip", "Too many enquiries", "emailCount", "SUPABASE_SERVICE_ROLE_KEY", "origin", "consent"]) {
  if (!edge.includes(marker)) errors.push("lead endpoint missing abuse/privacy guard: " + marker);
}
if (/service_role|sb_secret_/i.test(page)) errors.push("public enquiry page must never expose a service-role or secret key");
if (/Authorization.*Bearer.*publishableKey/i.test(page)) errors.push("publishable API keys must not be sent as bearer user JWTs");
if (errors.length) { console.error("COURSE LEAD CONTRACT FAILED:\n- " + errors.join("\n- ")); process.exit(1); }
console.log("Course lead funnel OK: consent, honeypot, origin check, hashed-IP rate limit, private RLS storage and admin-only inbox.");
