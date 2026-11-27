const token = location.pathname.split("/").filter(Boolean).pop();
const demo = new URLSearchParams(location.search).has("demo");
const $ = (id) => document.getElementById(id);
let cert = null;

const fmtDate = (iso) =>
  new Date(iso).toLocaleDateString("ar-SA-u-nu-latn-ca-gregory", { year: "numeric", month: "long", day: "numeric" });

// A first "mismatch" is shown as "retake": one bad angle should never accuse a seller.
// A second mismatch in a row for this code shows the red result.
const strikesKey = `khatm-strikes-${token}`;
const getStrikes = () => { try { return +sessionStorage.getItem(strikesKey) || 0; } catch { return 0; } };
const setStrikes = (n) => { try { sessionStorage.setItem(strikesKey, String(n)); } catch {} };

const RETAKE_TIPS = {
  no_zari: "ما ظهر الزري بوضوح. قرّب الجوال وخلّ الزري الذهبي يعبّي أغلب الصورة.",
  blurry: "الصورة مهزوزة أو غير مركّزة. ثبّت يدك واضغط على الزري في الشاشة قبل التصوير.",
  glare: "فيه لمعان قوي على الذهب. غيّر زاوية الضوء أو ابعد عن مصدر الإضاءة المباشر.",
  weak_match: "الصورة ما كانت كافية للحكم. صوّر من نفس المكان في الصورة الإرشادية بالضبط.",
  first_mismatch: "ما قدرنا نطابق هذي الصورة. أعد التصوير من نفس المكان في الصورة الإرشادية بالضبط.",
};

const ICONS = {
  match: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"><path d="M16 33 L28 45 L49 21"/></svg>',
  retake: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"><path d="M46 22a17 17 0 1 0 4 14"/><path d="M48 12v12H36"/></svg>',
  mismatch: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round"><path d="M20 20 L44 44 M44 20 L20 44"/></svg>',
};

async function load() {
  const r = await fetch(`/api/bisht/${encodeURIComponent(token)}`);
  if (!r.ok) { $("loadErr").classList.remove("hidden"); return; }
  cert = await r.json();
  $("fId").textContent = cert.bisht_id;
  $("fArtisan").textContent = cert.artisan_name;
  $("fType").textContent = cert.bisht_type || "بشت";
  $("fOrg").textContent = cert.organization;
  $("fDate").textContent = fmtDate(cert.enrolled_at);
  $("fRefs").textContent = `${cert.references} صور لخلف الرقبة`;
  const img = document.createElement("img");
  img.src = cert.guide_image;
  img.alt = "المنطقة المطلوب تصويرها: زري الياقة من الخلف";
  $("guideImgBox").prepend(img);
  for (const id of ["cert", "guide", "ctaBar"]) $(id).classList.remove("hidden");
}

// friendly progress text while the engine works
const STEPS = ["نقرأ الزري…", "نطلّع نقاط الغرز…", "نطابقها بالبصمة المسجّلة…", "نتأكد إنها نفس القطعة…"];
let stepTimer = null;
function busy(on) {
  $("busy").classList.toggle("hidden", !on);
  clearInterval(stepTimer);
  if (on) {
    let i = 0;
    $("busyMsg").textContent = STEPS[0];
    stepTimer = setInterval(() => { i = Math.min(i + 1, STEPS.length - 1); $("busyMsg").textContent = STEPS[i]; }, 1100);
  }
}

function closeResult() {
  $("result").classList.add("hidden");
  document.body.style.overflow = "";
}

function show(kind, title, body, extra = "") {
  const again = kind === "match" ? "تحقق مرة ثانية" : "أعد التصوير";
  $("result").className = `overlay sheet ${kind}`;
  $("result").innerHTML = `
    <div class="inner">
      <div class="badge-xl">${ICONS[kind]}</div>
      <h2>${title}</h2>
      <p class="why">${body}</p>
      ${extra}
      <div class="actions">
        <button class="btn" id="againBtn">${again}</button>
        <button class="btn ghost" id="backBtn">رجوع للشهادة</button>
      </div>
    </div>`;
  document.body.style.overflow = "hidden";
  $("againBtn").onclick = () => { closeResult(); $("cam").click(); };
  $("backBtn").onclick = closeResult;
}

async function verify(file) {
  closeResult();
  busy(true);
  $("go").disabled = true;
  const fd = new FormData();
  fd.append("photo", file);
  fd.append("demo", demo ? "true" : "false");
  try {
    const r = await fetch(`/api/verify/${encodeURIComponent(token)}`, { method: "POST", body: fd });
    if (!r.ok) throw new Error(String(r.status));
    const v = await r.json();
    let extra = "";
    if (demo) {
      extra = `<div class="proof">${v.visual ? `<img class="visual" src="${v.visual}" alt="الغرز المتطابقة بين صورتك والبصمة المسجّلة">` : ""}
        <p class="meta">غرز متطابقة: ${v.inliers} · التغطية: ${Math.round((v.coverage || 0) * 100)}% · الوقت: ${v.seconds} ث · محاولة رقم ${v.attempt}</p></div>`;
    }
    if (v.result === "match") {
      setStrikes(0);
      show("match", "مطابق",
        `هذا البشت هو نفسه اللي وثّقته ${cert.organization} بتاريخ ${fmtDate(cert.enrolled_at)}.`, extra);
    } else if (v.result === "retake") {
      show("retake", "أعد التصوير", RETAKE_TIPS[v.reason] || RETAKE_TIPS.weak_match, extra);
    } else {
      const s = getStrikes() + 1;
      setStrikes(s);
      if (s < 2) show("retake", "أعد التصوير", RETAKE_TIPS.first_mismatch, extra);
      else show("mismatch", "غير مطابق", "هذا البشت ما يطابق البصمة المسجّلة لهذا الرمز. لا تعتمد على البطاقة، واسأل البائع.", extra);
    }
  } catch (e) {
    show("retake", "تعذّر التحقق", "ما وصلت الصورة للخادم. تأكد من الاتصال وحاول مرة ثانية.");
  } finally {
    busy(false);
    $("go").disabled = false;
    $("cam").value = "";
  }
}

document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeResult(); });
$("go").addEventListener("click", () => $("cam").click());
$("cam").addEventListener("change", (e) => { if (e.target.files[0]) verify(e.target.files[0]); });
load();
