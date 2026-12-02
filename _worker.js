// Cloudflare Worker-first entitlement gate for static course assets.
// The browser session stays in Supabase; this short-lived HttpOnly cookie lets
// a normal top-level navigation carry the authenticated session to this Worker.
const COOKIE = "bt_course_session";
const SESSION_MAX_AGE = 3600;
const PRIVATE_CACHE = "private, no-store, max-age=0";

function json(body, status = 200, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": PRIVATE_CACHE, ...extra },
  });
}

function cookieValue(header, name) {
  for (const part of (header || "").split(";")) {
    const item = part.trim();
    const index = item.indexOf("=");
    if (index > 0 && item.slice(0, index) === name) return item.slice(index + 1);
  }
  return "";
}

function tokenExpiry(token) {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = payload + "=".repeat((4 - payload.length % 4) % 4);
    const claims = JSON.parse(atob(padded));
    return Number.isFinite(claims.exp) ? claims.exp : 0;
  } catch { return 0; }
}

function isProtectedCourseAsset(pathname) {
  let normalized = pathname;
  try { normalized = decodeURIComponent(pathname); } catch { /* malformed paths still checked below */ }
  normalized = normalized.replace(/\\/g, "/");
  const lessonFile = /(?:^|\/)lesson-(?:[1-9]|1[01])(?:[-./]|$)/i.test(normalized);
  const freePreviewPage = /^\/lesson-1\.html$/i.test(normalized);
  const courseDirectory = /^\/(?:lessons?|course-assets?|downloads?|pdf|pptx|videos?)\/.+$/i.test(normalized);
  return (lessonFile && !freePreviewPage) || courseDirectory;
}

function originAllowed(request) {
  const origin = request.headers.get("Origin");
  return !origin || origin === new URL(request.url).origin;
}

async function getVerifiedUserId(token, env) {
  const base = String(env.SUPABASE_URL || "").replace(/\/$/, "");
  const key = env.SUPABASE_PUBLISHABLE_KEY;
  if (!base || !key) throw new Error("Worker Supabase configuration is missing");

  const auth = await fetch(base + "/auth/v1/user", {
    headers: { apikey: key, Authorization: "Bearer " + token },
    cf: { cacheTtl: 0, cacheEverything: false },
  });
  if (!auth.ok) return null;
  const user = await auth.json();
  return typeof user?.id === "string" && user.id ? user.id : null;
}

async function getVerifiedEntitlement(userId, token, env) {
  const base = String(env.SUPABASE_URL || "").replace(/\/$/, "");
  const key = env.SUPABASE_PUBLISHABLE_KEY;
  const query = new URLSearchParams({
    select: "is_active,payment_verified,expires_at",
    user_id: "eq." + userId,
    limit: "2",
  });
  const accessResponse = await fetch(base + "/rest/v1/course_access?" + query.toString(), {
    headers: { apikey: key, Authorization: "Bearer " + token },
    cf: { cacheTtl: 0, cacheEverything: false },
  });
  if (!accessResponse.ok) throw new Error("Could not verify course entitlement");
  const rows = await accessResponse.json();
  // Fail closed if data integrity is unexpected; there must be one entitlement row per user.
  if (!Array.isArray(rows) || rows.length !== 1) return false;
  const access = rows[0];
  const expiry = access?.expires_at ? Date.parse(access.expires_at) : 0;
  return !!access?.is_active && !!access?.payment_verified && Number.isFinite(expiry) && expiry > Date.now();
}

async function getVerifiedAdmin(userId, token, env) {
  const base = String(env.SUPABASE_URL || "").replace(/\/$/, "");
  const key = env.SUPABASE_PUBLISHABLE_KEY;
  const query = new URLSearchParams({
    select: "is_admin",
    id: "eq." + userId,
    limit: "2",
  });
  const profileResponse = await fetch(base + "/rest/v1/profiles?" + query.toString(), {
    headers: { apikey: key, Authorization: "Bearer " + token },
    cf: { cacheTtl: 0, cacheEverything: false },
  });
  if (!profileResponse.ok) throw new Error("Could not verify administrator profile");
  const rows = await profileResponse.json();
  // Admin access is granted only by the server-owned profile flag used by public.is_admin().
  return Array.isArray(rows) && rows.length === 1 && rows[0]?.is_admin === true;
}

async function hasProtectedCourseAccess(token, env) {
  const userId = await getVerifiedUserId(token, env);
  if (!userId) return false;
  if (await getVerifiedEntitlement(userId, token, env)) return true;
  return await getVerifiedAdmin(userId, token, env);
}

async function setSession(request, env) {
  if (!originAllowed(request)) return json({ error: "Origin not allowed" }, 403);
  const authorization = request.headers.get("Authorization") || "";
  if (!authorization.startsWith("Bearer ")) return json({ error: "Sign-in required" }, 401);
  const token = authorization.slice(7).trim();
  const exp = tokenExpiry(token);
  if (!token || !exp || exp <= Math.floor(Date.now() / 1000)) {
    return json({ error: "Session expired" }, 401);
  }
  try {
    const active = await hasProtectedCourseAccess(token, env);
    if (!active) {
      return new Response(JSON.stringify({ active: false }), {
        status: 200,
        headers: {
          "Content-Type": "application/json; charset=utf-8",
          "Cache-Control": PRIVATE_CACHE,
          "Set-Cookie": COOKIE + "=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax",
        },
      });
    }
    const maxAge = Math.max(1, Math.min(SESSION_MAX_AGE, exp - Math.floor(Date.now() / 1000)));
    return json({ active: true }, 200, {
      "Set-Cookie": COOKIE + "=" + token + "; Path=/; Max-Age=" + maxAge + "; HttpOnly; Secure; SameSite=Lax",
    });
  } catch {
    return json({ error: "Could not verify course access" }, 503);
  }
}

async function getIndicatorAccess(request, env) {
  if (!originAllowed(request)) return json({ error: "Origin not allowed" }, 403);
  if (request.method !== "GET") return json({ error: "Method not allowed" }, 405, { Allow: "GET" });

  const authorization = request.headers.get("Authorization") || "";
  if (!authorization.startsWith("Bearer ")) return json({ error: "Sign-in required" }, 401);
  const token = authorization.slice(7).trim();
  const exp = tokenExpiry(token);
  if (!token || !exp || exp <= Math.floor(Date.now() / 1000)) {
    return json({ error: "Session expired" }, 401);
  }

  const base = String(env.SUPABASE_URL || "").replace(/\/$/, "");
  const key = env.SUPABASE_PUBLISHABLE_KEY;
  if (!base || !key) return json({ error: "Indicator access service is not configured" }, 503);

  try {
    const upstream = await fetch(base + "/functions/v1/get-indicator-access", {
      method: "GET",
      headers: { apikey: key, Authorization: "Bearer " + token },
      cf: { cacheTtl: 0, cacheEverything: false },
    });
    const payload = await upstream.json().catch(() => ({}));
    if (!upstream.ok) {
      const status = upstream.status === 401 || upstream.status === 403 ? upstream.status : 503;
      return json({ error: payload?.error || "Could not verify indicator access" }, status, { Vary: "Authorization" });
    }

    const expiry = payload?.expires_at ? Date.parse(payload.expires_at) : 0;
    const active = payload?.access_active === true &&
      Number.isFinite(expiry) && expiry > Date.now();
    return json({
      product: "bullseye-india-indicator",
      access_active: active,
      access_days: 365,
      expires_at: active ? payload.expires_at : null,
      delivery: "website_historical_analyzer",
      message: active
        ? "Verified 365-day website analyzer entitlement is active."
        : "No active verified website analyzer entitlement was found for this account.",
    }, 200, { Vary: "Authorization" });
  } catch {
    return json({ error: "Could not verify indicator access" }, 503, { Vary: "Authorization" });
  }
}

async function serveProtectedAsset(request, env) {
  const token = cookieValue(request.headers.get("Cookie"), COOKIE);
  if (!token) return Response.redirect(new URL("/auth.html", request.url), 302);
  const exp = tokenExpiry(token);
  if (!exp || exp <= Math.floor(Date.now() / 1000)) {
    return Response.redirect(new URL("/auth.html?session=expired", request.url), 302);
  }
  try {
    const active = await hasProtectedCourseAccess(token, env);
    if (!active) {
      return new Response("Course access is not active. Please sign in and contact support if you believe this is an error.", {
        status: 403,
        headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": PRIVATE_CACHE },
      });
    }
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Method not allowed", { status: 405, headers: { Allow: "GET, HEAD", "Cache-Control": PRIVATE_CACHE } });
    }
    const headers = new Headers(request.headers);
    headers.delete("Cookie");
    headers.delete("Authorization");
    const assetRequest = new Request(new URL(request.url), { method: request.method, headers });
    const asset = await env.ASSETS.fetch(assetRequest);
    const responseHeaders = new Headers(asset.headers);
    responseHeaders.set("Cache-Control", PRIVATE_CACHE);
    responseHeaders.set("Vary", "Cookie");
    return new Response(asset.body, { status: asset.status, statusText: asset.statusText, headers: responseHeaders });
  } catch {
    return new Response("Course access could not be verified. Please retry shortly.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": PRIVATE_CACHE },
    });
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // Serve environment-specific browser config through the Worker. Preview
    // builds therefore use Preview vars, never the production Supabase project.
    if (url.pathname === "/supabase-config.js") {
      const browserConfig =
        "window.BULLSEYE_SUPABASE_URL = " + JSON.stringify(env.SUPABASE_URL || "") + ";\n" +
        "window.BULLSEYE_SUPABASE_PUBLISHABLE_KEY = " + JSON.stringify(env.SUPABASE_PUBLISHABLE_KEY || "") + ";\n";
      return new Response(browserConfig, {
        headers: {
          "Content-Type": "application/javascript; charset=utf-8",
          "Cache-Control": "no-store, max-age=0",
        },
      });
    }
    if (url.pathname === "/api/access") return getIndicatorAccess(request, env);
    if (url.pathname === "/api/course-session" && request.method === "POST") {
      return setSession(request, env);
    }
    if (url.pathname === "/api/course-session/logout" && request.method === "POST") {
      if (!originAllowed(request)) return json({ error: "Origin not allowed" }, 403);
      return json({ success: true }, 200, {
        "Set-Cookie": COOKIE + "=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax",
      });
    }
    // Lesson 1 is the only public HTML preview. Bypass the paid-asset gate
    // explicitly so future matcher changes cannot accidentally lock it.
    if (url.pathname === "/lesson-1.html" && (request.method === "GET" || request.method === "HEAD")) {
      const previewHeaders = new Headers(request.headers);
      previewHeaders.delete("Cookie");
      previewHeaders.delete("Authorization");
      return env.ASSETS.fetch(new Request(request, { headers: previewHeaders }));
    }
    if (isProtectedCourseAsset(url.pathname)) return serveProtectedAsset(request, env);
    // Do not pass the HttpOnly session cookie or bearer token to the static asset binding.
    const publicHeaders = new Headers(request.headers);
    publicHeaders.delete("Cookie");
    publicHeaders.delete("Authorization");
    return env.ASSETS.fetch(new Request(request, { headers: publicHeaders }));
  },
};

export { cookieValue, isProtectedCourseAsset, tokenExpiry };
