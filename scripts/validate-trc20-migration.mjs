import { readFileSync } from "node:fs";

const read = (path) => readFileSync(new URL("../" + path, import.meta.url), "utf8");
const errors = [];
const migration = read("supabase/migrations/20261126101546_retire_automatic_trc20_settlement.sql");
const workflow = read(".github/workflows/trc20-payment-scan.yml");
const paymentPage = read("payment.html");
const checkoutScript = read("payment-checkout.js");
const membershipPage = read("membership.html");
const retiredIndicatorDraft = read("supabase/migrations/20261113140000_add_indicator_membership_365d.sql");
const manualIndicatorMigration = read("supabase/migrations/20261126110000_manual_indicator_entitlements.sql");
const verifiedActivationMigration = read("supabase/migrations/20261201120000_require_verified_payment_for_indicator_activation.sql");

// The historical automatic indicator migration must remain a no-op. The supported
// indicator model is separate, manual-only, and requires independently verified payment.
if (!/INTENTIONALLY NO-OP/.test(retiredIndicatorDraft)) errors.push("historical indicator payment migration must be retired as a no-op");
if (/^\s*(create|alter|drop|grant|revoke)\b/im.test(retiredIndicatorDraft)) errors.push("retired indicator migration must not contain executable SQL");
if (!/create table if not exists public\.indicator_access/.test(manualIndicatorMigration)) errors.push("manual indicator migration must define its separate entitlement table");
if (!/revoke all on table public\.indicator_access from public, anon, authenticated/.test(manualIndicatorMigration)) errors.push("manual indicator table must remain inaccessible to browser roles");
if (!/if make_active and verify_payment is distinct from true then/.test(verifiedActivationMigration)) errors.push("indicator activation must require explicit verified payment");
if (!/Independent payment verification is required before activation/.test(verifiedActivationMigration)) errors.push("verified indicator activation guard must explain the rejection");
for (const table of ["payment_orders", "payment_transactions", "payment_review_events"]) {
  const pattern = new RegExp("revoke all on table public\\." + table + " from public, anon, authenticated, service_role", "i");
  if (!pattern.test(migration)) errors.push(table + " must be inaccessible to all API roles");
}
if (!/revoke all on function public\.finalize_trc20_payment/i.test(migration)) {
  errors.push("the historical payment finalizer must be revoked from API roles");
}
if (/^\s{2}schedule:/m.test(workflow)) errors.push("the payment scanner workflow must not have a schedule");
if (/functions\/v1\/scan-trc20-payments/.test(workflow)) errors.push("the retired workflow must not call the payment scanner");
if (!/MANUAL ENROLMENT ONLY/.test(paymentPage)) errors.push("the public activation page must explain manual enrolment");
if (!/does not collect money or transaction details/i.test(paymentPage)) errors.push("the public activation page must not accept funds or transaction details");
if (/TF8aiK6Q8kboLBcaHtckapVpsEQyR3oWwV|TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t|createOrder|walletAddress/.test(paymentPage)) {
  errors.push("the public activation page must not expose payment rails, receiving addresses or order controls");
}
if (/\bfetch\s*\(|supabase|functions\.invoke|create-trc20-order|get-trc20-order-status|get-trc20-payment-config/i.test(checkoutScript)) {
  errors.push("the cached checkout script must remain a no-network stub");
}
if (!membershipPage.includes("₹999")) errors.push("membership page must display the ₹999 Complete Course price");
for (const pausedOffer of ["₹1,999", "₹9,999", "Premium Bundle", "Premium Telegram", "Bullseye India Indicator", "Website Analyzer"]) {
  if (membershipPage.toLowerCase().includes(pausedOffer.toLowerCase())) errors.push("membership page must not promote paused product " + pausedOffer);
}
if (!/MANUAL ENROLMENT ONLY/.test(membershipPage) || !/NO WEBSITE CHECKOUT/.test(membershipPage)) errors.push("membership page must describe manual-only enrolment");
if (!/enrollment closed/i.test(membershipPage)) errors.push("membership page must state that self-serve enrolment is closed");
if (!/administrator manually enables/i.test(membershipPage)) errors.push("membership page must describe administrator-controlled activation");
if (!/recorded video library is not included/i.test(membershipPage)) errors.push("membership page must disclose the current recorded-video gap");

for (const path of [
  "supabase/functions/create-trc20-order/index.ts",
  "supabase/functions/get-trc20-order-status/index.ts",
  "supabase/functions/get-trc20-payment-config/index.ts",
  "supabase/functions/scan-trc20-payments/index.ts"
]) {
  const source = read(path);
  if (!/status:\s*410/.test(source)) errors.push(path + " must return HTTP 410");
  if (!/Online payments are disabled/.test(source)) errors.push(path + " must explain that payments are disabled");
  if (/\bfetch\s*\(|createClient|payment_orders|payment_transactions|TRONGRID_API_KEY|TRC20_SCANNER_CRON_SECRET/i.test(source)) {
    errors.push(path + " must not execute payment logic");
  }
}

if (errors.length) {
  console.error("Manual enrolment / retired payment contract failed:");
  for (const error of errors) console.error("- " + error);
  process.exit(1);
}
console.log("Manual enrolment contract OK: prices only, no checkout, disabled payment APIs, no scanner and no API-role settlement access.");
