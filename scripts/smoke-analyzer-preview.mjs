const base = (process.env.RENDER_PREVIEW_URL || "https://bullseye-india-analyzer-preview.onrender.com").replace(/\/+$/, "");
function assert(condition, message) {
  if (!condition) throw new Error(message);
  console.log("PASS " + message);
}
async function request(path, options = {}) {
  return fetch(new URL(path, base), { ...options, redirect: "manual", signal: AbortSignal.timeout(30000) });
}
let health;
let lastError;
for (let attempt = 1; attempt <= 5; attempt += 1) {
  try {
    health = await request("/health");
    if (health.status === 200) break;
    lastError = new Error("health returned HTTP " + health.status);
  } catch (error) { lastError = error; }
  if (attempt < 5) await new Promise(resolve => setTimeout(resolve, 5000));
}
if (!health || health.status !== 200) throw new Error("Analyzer preview health check failed: " + (lastError?.message || "no response"));
const healthBody = await health.json();
assert(healthBody.ok === true, "Render analyzer health endpoint returns ok=true");
const home = await request("/");
const html = await home.text();
assert(home.status === 200, "analyzer dashboard route responds HTTP 200");
assert(/PREVIEW ONLY/i.test(html), "analyzer page clearly identifies itself as preview only");
assert(/historical CSV/i.test(html) && /Pine\/Node runtime parity has not been verified/i.test(html), "analyzer explains historical CSV-only scope and unverified runtime parity");
const access = await request("/api/access");
assert(access.status === 401, "indicator access API denies requests without a bearer token");
const analyze = await request("/api/analyze-csv?timeframe=15m", {
  method: "POST",
  headers: { "content-type": "text/csv" },
  body: "time,open,high,low,close,volume\n2026-01-01T09:15:00Z,1,2,0,1,100"
});
assert(analyze.status === 401, "CSV analysis API denies uploads without a bearer token");
const unknown = await request("/not-a-real-route");
assert(unknown.status === 404, "unknown analyzer routes return HTTP 404");
console.log("Bullseye India analyzer preview smoke tests passed.");
