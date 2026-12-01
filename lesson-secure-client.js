/* Secure lesson client: quiz keys and completion decisions stay server-side. */
(() => {
  const script = document.currentScript;
  const lesson = Number(script?.dataset.lessonNumber);
  const sb = window.supabase.createClient(
    window.BULLSEYE_SUPABASE_URL,
    window.BULLSEYE_SUPABASE_PUBLISHABLE_KEY,
    { auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } }
  );
  const byId = (...ids) => ids.map(id => document.getElementById(id)).find(Boolean);
  const resultEl = byId("quizResult", "res", "result");
  const completeBtn = byId("completeBtn", "complete");
  const titleEl = byId("completeTitle", "ct");
  const textEl = byId("completeText", "cp");
  const statusEl = byId("saveStatus", "save");
  const wrapEl = byId("completeWrap");
  let signedIn = false;
  let passed = false;
  let completed = false;

  function showResult(message, ok) {
    if (!resultEl) return;
    resultEl.textContent = message;
    resultEl.className = "result show " + (ok ? "pass" : "fail");
  }
  function showCompletion(isComplete) {
    completed = isComplete;
    if (completeBtn) completeBtn.disabled = !passed || completed;
    if (titleEl && completed) titleEl.textContent = "Lesson " + lesson + " complete ✓";
    if (textEl && completed) textEl.textContent = "Your completion is saved. Return to the dashboard to continue.";
    if (wrapEl && passed) wrapEl.style.display = "block";
  }
  async function loadCourseVideo() {
    const main = document.querySelector("main");
    if (!main || document.querySelector(".course-video-card")) return;
    const section = document.createElement("section");
    section.className = "course-video-card";
    section.innerHTML = '<div class="course-video-heading"><span>LESSON VIDEO</span><small>PRIVATE COURSE PLAYER</small></div><div class="course-video-loading">Checking your secure lesson access…</div>';
    const style = document.createElement("style");
    style.textContent = ".course-video-card{margin:24px 0;padding:22px;border:1px solid #315b40;border-radius:18px;background:linear-gradient(145deg,#0b1b15,#07100f);color:#eff8f3}.course-video-heading{display:flex;justify-content:space-between;gap:12px;align-items:center;margin-bottom:14px}.course-video-heading span{font-weight:900;letter-spacing:1.5px;color:#a8ff61}.course-video-heading small{font-size:10px;letter-spacing:1px;color:#91aaa1}.course-video-card video{display:block;width:100%;max-height:620px;background:#000;border-radius:12px}.course-video-loading{padding:20px;color:#91aaa1;font-size:13px}.course-video-note{margin:12px 0 0;color:#91aaa1;font-size:12px;line-height:1.6}";
    document.head.appendChild(style);
    const hero = main.querySelector(".hero");
    if (hero) hero.insertAdjacentElement("afterend", section);
    else main.prepend(section);
    try {
      let result = await sb.functions.invoke("get-course-video-url", {
        body: { lesson_number: lesson, review: true }
      });
      // Administrators see private review drafts first; enrolled students cannot
      // access the review/ prefix and fall back to the approved student video.
      if (result.error || !result.data?.video_url) {
        result = await sb.functions.invoke("get-course-video-url", {
          body: { lesson_number: lesson }
        });
      }
      const data = result.data;
      if (result.error || !data?.video_url) {
        section.remove();
        return;
      }
      section.innerHTML = '<div class="course-video-heading"><span>LESSON VIDEO</span><small>' +
        (data.review_preview ? 'ADMIN REVIEW • PRIVATE DRAFT' : 'SECURE • SIGNED ACCESS') +
        '</small></div>';
      const video = document.createElement("video");
      video.controls = true;
      video.playsInline = true;
      video.preload = "metadata";
      video.setAttribute("controlsList", "nodownload");
      video.src = data.video_url;
      const note = document.createElement("p");
      note.className = "course-video-note";
      note.textContent = "This lesson video is delivered through a short-lived private link. Sign in again or refresh the lesson if the link expires.";
      section.append(video, note);
      video.addEventListener("error", async () => {
        try {
          const refreshed = await sb.functions.invoke("get-course-video-url", { body: { lesson_number: lesson } });
          if (!refreshed.error && refreshed.data?.video_url) {
            video.src = refreshed.data.video_url;
            video.load();
          }
        } catch (_) { /* the student can refresh the page to request a new link */ }
      }, { once: true });
    } catch (_) {
      section.remove();
    }
  }

  async function init() {
    if (!Number.isInteger(lesson) || lesson < 1 || lesson > 11) {
      showResult("Lesson configuration error. Please contact support.", false); return;
    }
    const { data: { session }, error: sessionError } = await sb.auth.getSession();
    if (sessionError || !session) {
      // Lesson 1 is the public free preview. A missing/restoring browser session
      // must never bounce the reader back to login; only progress saving requires sign-in.
      if (lesson === 1) {
        if (statusEl) statusEl.textContent = "Free preview mode. Sign in to submit the quiz and save lesson progress.";
        if (submitBtn) submitBtn.disabled = true;
        if (completeBtn) completeBtn.disabled = true;
        return;
      }
      location.href = "auth.html";
      return;
    }
    signedIn = true;
    if (lesson !== 1) {
      const [{ data: access, error: accessError }, { data: profile, error: profileError }] = await Promise.all([
        sb.from("course_access").select("is_active,payment_verified,expires_at").eq("user_id", session.user.id).maybeSingle(),
        sb.from("profiles").select("is_admin").eq("id", session.user.id).maybeSingle()
      ]);
      const expiry = access?.expires_at ? new Date(access.expires_at).getTime() : 0;
      const active = !accessError && !!access?.is_active && !!access?.payment_verified &&
        Number.isFinite(expiry) && expiry > Date.now();
      // The server independently verifies this role before issuing any private review URL.
      const isAdmin = !profileError && profile?.is_admin === true;
      if (!active && !isAdmin) { alert("Paid course access is not active yet. Lesson 1 remains available as a free preview."); location.href = "dashboard.html"; return; }
    }

    const { data: progress } = await sb.from("lesson_progress")
      .select("completed,quiz_passed").eq("user_id", session.user.id)
      .eq("lesson_number", lesson).maybeSingle();
    passed = !!progress?.quiz_passed;
    completed = !!progress?.completed;
    if (passed) showResult("A passing quiz result is already recorded. You can complete this lesson.", true);
    showCompletion(completed);
    await loadCourseVideo();
  }

  const submitBtn = byId("submitQuiz", "submit");
  if (submitBtn) submitBtn.addEventListener("click", async () => {
    if (!signedIn) return;
    const zeroBased = document.querySelector('input[name="q0"]') !== null;
    const names = zeroBased ? ["q0","q1","q2","q3","q4"] : ["q1","q2","q3","q4","q5"];
    const answers = names.map(name => document.querySelector('input[name="' + name + '"]:checked')?.value ?? null);
    if (answers.some(value => value === null)) {
      showResult("Please answer all 5 questions before submitting.", false); return;
    }
    submitBtn.disabled = true;
    try {
      const { data, error } = await sb.functions.invoke("grade-quiz", {
        body: { lesson_number: lesson, answers }
      });
      if (error) throw error;
      if (!data || typeof data.passed !== "boolean") throw new Error("Unexpected grading response.");
      passed = data.passed;
      const score = Number(data.correct);
      const total = Number(data.total || 5);
      const percent = Math.round(score / total * 100);
      showResult("You scored " + score + "/" + total + " (" + percent + "%). " +
        (passed ? "Quiz passed. Now mark the lesson complete." : "You need at least 4/5 to pass. Review and retry."),
        passed);
      if (passed) {
        if (titleEl) titleEl.textContent = "Quiz passed ✓";
        if (textEl) textEl.textContent = "The server recorded your passing result. Mark the lesson complete below.";
        showCompletion(false);
      }
    } catch (err) {
      showResult("Quiz could not be verified by the server. Please retry. " + (err?.message || ""), false);
    } finally { submitBtn.disabled = false; }
  });

  if (completeBtn) completeBtn.addEventListener("click", async () => {
    if (!signedIn || !passed || completed) return;
    completeBtn.disabled = true;
    try {
      const { data, error } = await sb.functions.invoke("complete-lesson", {
        body: { lesson_number: lesson }
      });
      if (error) throw error;
      if (!data?.success || data.lesson_number !== lesson) throw new Error("Unexpected completion response.");
      showCompletion(true);
      if (statusEl) statusEl.textContent = "Saved securely to your student account.";
      showResult("Lesson " + lesson + " completed ✓", true);
    } catch (err) {
      completeBtn.disabled = false;
      if (statusEl) statusEl.textContent = "Completion could not be verified. Please retry.";
      showResult("Could not save completion. Please retry. " + (err?.message || ""), false);
    }
  });
  init().catch(() => showResult("Could not initialize the lesson. Refresh and sign in again.", false));
})();