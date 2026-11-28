// One link for everyone: photograph the collar, khatm finds which enrolled bisht it is.
const $ = (id) => document.getElementById(id);
const demo = new URLSearchParams(location.search).has("demo");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtDate = (iso) => new Date(iso).toLocaleDateString("ar-SA-u-nu-latn-ca-gregory", { year: "numeric", month: "long", day: "numeric" });

// one bad angle should never accuse a seller: a first "no match" asks for another photo
const getStrikes = () => { try { return +sessionStorage.getItem("khatm-strikes") || 0; } catch { return 0; } };
const setStrikes = (n) => { try { sessionStorage.setItem("khatm-strikes", String(n)); } catch {} };

const TIPS = {
  no_zari: "ما ظهر الزري بوضوح. قرّب الجوال وخلّ الزري الذهبي يعبّي أغلب الصورة.",
  blurry: "الصورة مهزوزة أو غير مركّزة. ثبّت يدك واضغط على الزري في الشاشة قبل التصوير.",
  glare: "فيه لمعان قوي على الذهب. غيّر زاوية الضوء أو ابعد عن مصدر الإضاءة المباشر.",
  weak_match: "الصورة ما كانت كافية للحكم. صوّر زري الياقة من الخلف من منتصف الرقبة، مثل الصورة.",
  first_mismatch: "ما لقينا هذا البشت. أعد التصوير من منتصف الياقة الخلفية، وخلّ الزري واضح.",
};
const ICONS = {
  match: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"><path d="M16 33 L28 45 L49 21"/></svg>',
  retake: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"><path d="M46 22a17 17 0 1 0 4 14"/><path d="M48 12v12H36"/></svg>',
  mismatch: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round"><path d="M20 20 L44 44 M44 20 L20 44"/></svg>',
};

fetch("/api/stats").then((r) => r.ok ? r.json() : null).then((d) => { if (d) $("count").textContent = `${d.bishts} بشوت موثّقة`; }).catch(() => {});

const STEPS = ["نقرأ الزري…", "نطلّع نقاط الغرز…", "ندوّر بين البشوت الموثّقة…", "نتأكد إنها نفس القطعة…"];
let stepTimer = null;
function busy(on) {
  $("busy").classList.toggle("hidden", !on);
  clearInterval(stepTimer);
  if (on) { let i = 0; $("busyMsg").textContent = STEPS[0]; stepTimer = setInterval(() => { i = Math.min(i + 1, STEPS.length - 1); $("busyMsg").textContent = STEPS[i]; }, 1500); }
}
function closeResult() { $("result").classList.add("hidden"); document.body.style.overflow = ""; }

function show(kind, title, body, extra = "", primary = null) {
  $("result").className = `overlay sheet ${kind}`;
  $("result").innerHTML = `
    <div class="inner">
      <div class="badge-xl">${ICONS[kind]}</div>
      <h2>${title}</h2>
      <p class="why">${body}</p>
      ${extra}
      <div class="actions">
        ${primary || ""}
        <label class="btn ${primary ? "ghost" : ""}" for="cam" role="button" id="againBtn">${kind === "match" ? "تحقق من بشت ثاني" : "أعد التصوير"}</label>
        <button class="btn ghost" id="backBtn" type="button">رجوع</button>
      </div>
    </div>`;
  document.body.style.overflow = "hidden";
  $("againBtn").onclick = () => setTimeout(closeResult, 300);
  $("backBtn").onclick = closeResult;
}

async function shrink(file, maxSide = 2000) {
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    const s = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
    const c = document.createElement("canvas"); c.width = Math.round(bmp.width * s); c.height = Math.round(bmp.height * s);
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height); bmp.close && bmp.close();
    return (await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.92))) || file;
  } catch { return file; }
}

let working = false;
async function identify(file) {
  if (working) return; working = true;
  closeResult(); busy(true); $("go").classList.add("is-busy");
  const fd = new FormData(); fd.append("photo", await shrink(file), "photo.jpg"); fd.append("demo", demo ? "true" : "false");
  try {
    const r = await fetch("/api/identify", { method: "POST", body: fd });
    if (!r.ok) throw new Error(String(r.status));
    const v = await r.json();
    const proof = demo ? `<div class="proof">${v.visual ? `<img class="visual" src="${v.visual}" alt="الغرز المتطابقة">` : ""}
      <p class="meta">غرز متطابقة: ${v.inliers} · أقرب بشت ثاني: ${v.second} · الوقت: ${v.seconds} ث</p></div>` : "";
    if (v.result === "match") {
      setStrikes(0);
      const card = `<div class="card" style="width:100%;text-align:start;margin-top:4px">
        <p class="kicker">بشت موثّق</p><h2 style="margin-top:2px">${esc(v.artisan_name)}</h2>
        <div class="chips" style="justify-content:flex-start"><span class="chip id">${esc(v.bisht_id)}</span><span class="chip">${esc(v.bisht_type || "بشت")}</span></div>
        <p class="sub" style="margin-top:10px">وثّقته ${esc(v.organization)} بتاريخ ${fmtDate(v.enrolled_at)}.</p></div>`;
      show("match", "مطابق", "لقينا هذا البشت بين البشوت الموثّقة، والغرز نفسها.", card + proof,
        `<a class="btn" href="/verify/${encodeURIComponent(v.token)}">افتح الشهادة</a>`);
    } else if (v.result === "retake") {
      show("retake", "أعد التصوير", TIPS[v.reason] || TIPS.weak_match, proof);
    } else {
      const s = getStrikes() + 1; setStrikes(s);
      if (s < 2) show("retake", "أعد التصوير", TIPS.first_mismatch, proof);
      else { setStrikes(0); show("mismatch", "غير مسجّل", "هذا البشت مو من البشوت الموثّقة في خَتْم. لا تعتمد على أي بطاقة معه، واسأل البائع.", proof); }
    }
  } catch {
    show("retake", "تعذّر التحقق", "ما وصلت الصورة للخادم. تأكد من الاتصال وحاول مرة ثانية.");
  } finally { busy(false); working = false; $("go").classList.remove("is-busy"); $("cam").value = ""; }
}

const onPick = (e) => { const f = e.target.files && e.target.files[0]; if (f) identify(f); };
$("cam").addEventListener("change", onPick);
$("cam").addEventListener("input", onPick);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeResult(); });
