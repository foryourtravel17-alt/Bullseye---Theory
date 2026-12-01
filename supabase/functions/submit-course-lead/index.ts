import { createClient } from "npm:@supabase/supabase-js@2";

const allowedOrigin = "https://bullseye-theory.foryourtravel17.workers.dev";
const corsHeaders = {
  "Access-Control-Allow-Origin": allowedOrigin,
  "Access-Control-Allow-Headers": "authorization, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Vary": "Origin"
};
function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { ...corsHeaders, "Content-Type": "application/json", "Cache-Control": "no-store" } });
}
async function sha256(value: string) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, "0")).join("");
}
Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  if (req.headers.get("origin") !== allowedOrigin) return json({ error: "Origin not allowed" }, 403);
  try {
    const body = await req.json();
    if (typeof body.website === "string" && body.website.trim()) return json({ ok: true });
    const fullName = String(body.full_name ?? "").trim().replace(/\s+/g, " ");
    const email = String(body.email ?? "").trim().toLowerCase();
    const whatsapp = String(body.whatsapp ?? "").trim();
    const experience = String(body.experience_level ?? "beginner");
    const goal = String(body.learning_goal ?? "").trim().slice(0, 500);
    const consent = body.consent === true;
    const campaign = String(body.campaign ?? "").trim().slice(0, 100);
    const source = String(body.source ?? "website").trim().slice(0, 60) || "website";
    if (fullName.length < 2 || fullName.length > 100) return json({ error: "Enter your name (2–100 characters)." }, 400);
    if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return json({ error: "Enter a valid email address." }, 400);
    if (whatsapp && !/^[+0-9()\-\s]{8,20}$/.test(whatsapp)) return json({ error: "Enter a valid WhatsApp number or leave it blank." }, 400);
    if (!["beginner", "some_experience", "experienced"].includes(experience)) return json({ error: "Choose a valid experience level." }, 400);
    if (!consent) return json({ error: "Please confirm consent so the team can respond to your enquiry." }, 400);
    const supabaseUrl = Deno.env.get("SUPABASE_URL"), serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
    if (!supabaseUrl || !serviceKey) return json({ error: "Lead service is temporarily unavailable. Please email the team." }, 503);
    const db = createClient(supabaseUrl, serviceKey, { auth: { persistSession: false, autoRefreshToken: false } });
    const ip = req.headers.get("cf-connecting-ip") ?? req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? "unknown";
    const ipHash = ip === "unknown" ? null : await sha256(ip + ":" + (Deno.env.get("LEAD_RATE_LIMIT_SALT") ?? serviceKey.slice(0, 24)));
    const emailSince = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
    const { count: emailCount, error: emailRateError } = await db.from("course_leads").select("id", { count: "exact", head: true }).eq("email", email).gte("created_at", emailSince);
    if (emailRateError) return json({ error: "Lead service is temporarily unavailable. Please try again later." }, 503);
    if ((emailCount ?? 0) >= 3) return json({ error: "We have already received three enquiries for this email today. Please wait 24 hours or email the team." }, 429);
    if (ipHash) {
      const since = new Date(Date.now() - 30 * 60 * 1000).toISOString();
      const { count, error } = await db.from("course_leads").select("id", { count: "exact", head: true }).eq("ip_hash", ipHash).gte("created_at", since);
      if (error) return json({ error: "Lead service is temporarily unavailable. Please try again later." }, 503);
      if ((count ?? 0) >= 5) return json({ error: "Too many enquiries from this connection. Please try again in 30 minutes." }, 429);
    }
    const { data, error } = await db.from("course_leads").insert({
      full_name: fullName, email, whatsapp: whatsapp || null, experience_level: experience,
      learning_goal: goal || null, consent: true, source: "website", campaign: campaign || null, ip_hash: ipHash
    }).select("id").single();
    if (error) return json({ error: "We couldn't save your enquiry. Please try again or email the team." }, 503);
    return json({ ok: true, reference: data.id });
  } catch {
    return json({ error: "Please check your details and try again." }, 400);
  }
});
