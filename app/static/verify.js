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

async function load() {
  const r = await fetch(`/api/bisht/${encodeURIComponent(token)}`);
  if (!r.ok) { $("loadErr").classList.remove("hidden"); return; }
  cert = await r.json();
  $("fId").textContent = cert.bisht_id;
  $("fArtisan").textContent = cert.artisan_name;
  $("fType").textContent = cert.bisht_type || "—";
  $("fOrg").textContent = cert.organization;
  $("fDate").textContent = fmtDate(cert.enrolled_at);
  const img = document.createElement("img");
  img.src = cert.guide_image;
  img.alt = "المنطقة المطلوب تصويرها: زري الياقة من الخلف";
  $("guideImgBox").appendChild(img);
  $("cert").classList.remove("hidden");
  $("guide").classList.remove("hidden");
}

function show(kind, title, body, extra = "") {
  const icon = { match: "✓", retake: "!", mismatch: "✕" }[kind];
  $("result").innerHTML = `
    <div class="result ${kind}">
      <div class="icon">${icon}</div>
      <h3>${title}</h3>
      <p>${body}</p>
      ${extra}
    </div>
    <button class="btn ghost" style="margin-top:12px" onclick="document.getElementById('cam').click()">
      ${kind === "match" ? "تحقق مرة ثانية" : "أعد التصوير"}
    </button>`;
  $("result").classList.remove("hidden");
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function verify(file) {
  $("result").classList.add("hidden");
  $("busy").classList.remove("hidden");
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
      extra = `<div class="meta">غرز متطابقة: ${v.inliers} · الوقت: ${v.seconds} ث · محاولة #${v.attempt}</div>`;
      if (v.visual) extra += `<img class="visual" src="${v.visual}" alt="الغرز المتطابقة">`;
    }
    if (v.result === "match") {
      setStrikes(0);
      show("match", "مطابق",
        `هذه القطعة تطابق العينة المسجّلة لدى ${cert.organization} بتاريخ ${fmtDate(cert.enrolled_at)}.`, extra);
    } else if (v.result === "retake") {
      show("retake", "أعد التصوير", RETAKE_TIPS[v.reason] || RETAKE_TIPS.weak_match, extra);
    } else {
      const s = getStrikes() + 1;
      setStrikes(s);
      if (s < 2) show("retake", "أعد التصوير", RETAKE_TIPS.first_mismatch, extra);
      else show("mismatch", "غير مطابق", "هذه القطعة لا تطابق العينة المرتبطة بهذا الرمز.", extra);
    }
  } catch (e) {
    show("retake", "تعذّر التحقق", "ما وصلت الصورة للخادم. تأكد من الاتصال وحاول مرة ثانية.");
  } finally {
    $("busy").classList.add("hidden");
    $("go").disabled = false;
    $("cam").value = "";
  }
}

$("go").addEventListener("click", () => $("cam").click());
$("cam").addEventListener("change", (e) => { if (e.target.files[0]) verify(e.target.files[0]); });
load();
