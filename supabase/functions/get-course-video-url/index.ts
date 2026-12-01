import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const DEFAULT_ORIGIN = "https://bullseye-theory.foryourtravel17.workers.dev";

function corsHeaders(req: Request): Record<string, string> | null {
  const configured = [
    Deno.env.get("ALLOWED_SITE_ORIGIN") || "",
    Deno.env.get("ALLOWED_SITE_ORIGINS") || "",
  ].flatMap((value) => value.split(",").map((origin) => origin.trim()).filter(Boolean));
  const allowed = new Set([DEFAULT_ORIGIN, "https://bullseye-theory-secure-preview.onrender.com", ...configured]);
  const origin = req.headers.get("Origin");
  if (origin && !allowed.has(origin)) return null;
  return {
    "Access-Control-Allow-Origin": origin || DEFAULT_ORIGIN,
    "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Vary": "Origin",
    "Cache-Control": "no-store",
  };
}

function respond(req: Request, body: Record<string, unknown>, status = 200): Response {
  const cors = corsHeaders(req);
  if (!cors) return new Response(JSON.stringify({ error: "Origin not allowed" }), {
    status: 403,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "Vary": "Origin" },
  });
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...cors, "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

Deno.serve(async (req: Request) => {
  const cors = corsHeaders(req);
  if (!cors) return new Response("Origin not allowed", { status: 403, headers: { "Cache-Control": "no-store", "Vary": "Origin" } });
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return respond(req, { error: "Method not allowed" }, 405);

  const url = Deno.env.get("SUPABASE_URL");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY");
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!url || !anonKey || !serviceKey) return respond(req, { error: "Server configuration is incomplete" }, 500);

  const authorization = req.headers.get("Authorization") || "";
  if (!authorization.startsWith("Bearer ")) return respond(req, { error: "Sign in is required" }, 401);

  const userClient = createClient(url, anonKey, {
    global: { headers: { Authorization: authorization } },
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { data: userData, error: userError } = await userClient.auth.getUser();
  if (userError || !userData.user) return respond(req, { error: "Your session is invalid or expired" }, 401);

  let payload: { lesson_number?: unknown; review?: unknown };
  try {
    payload = await req.json();
  } catch {
    return respond(req, { error: "Invalid JSON body" }, 400);
  }
  const lessonNumber = payload.lesson_number;
  if (!Number.isInteger(lessonNumber) || (lessonNumber as number) < 1 || (lessonNumber as number) > 11) {
    return respond(req, { error: "lesson_number must be an integer from 1 to 11" }, 400);
  }

  const admin = createClient(url, serviceKey, { auth: { persistSession: false, autoRefreshToken: false } });
  const userId = userData.user.id;
  const [{ data: access, error: accessError }, { data: profile, error: profileError }] = await Promise.all([
    admin.from("course_access").select("is_active,payment_verified,expires_at").eq("user_id", userId).maybeSingle(),
    admin.from("profiles").select("is_admin").eq("id", userId).maybeSingle(),
  ]);
  if (accessError || profileError) return respond(req, { error: "Could not verify course entitlement" }, 503);

  const expiry = access?.expires_at ? Date.parse(access.expires_at) : 0;
  const entitled = !!access?.is_active && !!access?.payment_verified && Number.isFinite(expiry) && expiry > Date.now();
  const isAdmin = profile?.is_admin === true;
  if (!entitled && !isAdmin) return respond(req, { error: "Active verified course access is required" }, 403);

  const review = payload.review === true;
  if (review && !isAdmin) return respond(req, { error: "Administrator access is required to preview review videos" }, 403);
  const filename = `lesson-${String(lessonNumber).padStart(2, "0")}.mp4`;
  const objectPath = review ? `review/${filename}` : filename;
  const { data, error } = await admin.storage.from("COURSE_VIDEOS").createSignedUrl(objectPath, 900);
  if (error || !data?.signedUrl) {
    console.error("Course video signing failed:", error?.message || "No signed URL returned");
    return respond(req, { error: "This lesson video is not available yet" }, 404);
  }

  return respond(req, {
    lesson_number: lessonNumber,
    review_preview: review,
    video_url: data.signedUrl,
    expires_in_seconds: 900,
  });
});
