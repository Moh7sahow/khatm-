const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (iso) => new Date(iso).toLocaleString("ar-SA-u-nu-latn-ca-gregory", { dateStyle: "medium", timeStyle: "short" });

const RESULT = { match: "مطابق", retake: "أعد التصوير", mismatch: "غير مطابق" };
const REASON = { no_zari: "الزري غير ظاهر", blurry: "صورة مهزوزة", glare: "لمعان قوي", weak_match: "تطابق ضعيف", unreadable: "ملف غير مقروء" };

let pin = "";
try { pin = sessionStorage.getItem("khatm-pin") || ""; } catch {}

async function api(path, opts = {}) {
  opts.headers = { ...(opts.headers || {}), "X-Admin-Pin": pin };
  let r = await fetch(path, opts);
  if (r.status === 401) {
    pin = prompt("رمز الدخول للوحة التوثيق") || "";
    try { sessionStorage.setItem("khatm-pin", pin); } catch {}
    opts.headers["X-Admin-Pin"] = pin;
    r = await fetch(path, opts);
  }
  return r;
}

// tabs
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  for (const name of ["enroll", "bishts", "attempts", "audit"]) $(`tab-${name}`).classList.toggle("hidden", name !== t.dataset.tab);
  ({ bishts: loadBishts, attempts: loadAttempts, audit: loadAudit }[t.dataset.tab] || (() => {}))();
}));

// photo picker: drag and drop, numbered previews, remove one
const photos = $("photos");
function setFiles(list) {
  const dt = new DataTransfer();
  [...list].filter((f) => f.type.startsWith("image/") || /\.(heic|heif)$/i.test(f.name)).slice(0, 6).forEach((f) => dt.items.add(f));
  photos.files = dt.files;
  renderThumbs();
}
function renderThumbs() {
  const files = [...photos.files];
  $("thumbs").innerHTML = "";
  files.forEach((f, i) => {
    const d = document.createElement("div");
    d.className = "thumb";
    const canShow = !/\.(heic|heif)$/i.test(f.name);
    d.innerHTML = `${canShow ? `<img alt="">` : `<div class="empty" style="padding:18px 4px;font-size:12px">${esc(f.name)}</div>`}
      <span class="k">${i + 1}</span><button type="button" aria-label="احذف الصورة ${i + 1}">×</button>`;
    if (canShow) d.querySelector("img").src = URL.createObjectURL(f);
    d.querySelector("button").onclick = () => setFiles(files.filter((_, j) => j !== i));
    $("thumbs").appendChild(d);
  });
  const n = files.length;
  $("count").textContent = n ? `${n} من 6 صور${n < 3 ? " · نحتاج 3 على الأقل" : ""}` : "";
}
photos.addEventListener("change", () => setFiles(photos.files));
const drop = $("drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => setFiles([...photos.files, ...e.dataTransfer.files]));

const table = (head, rows, emptyText) => rows.length
  ? `<tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr>${rows.join("")}`
  : `<tr><td class="empty">${emptyText}</td></tr>`;

async function loadVerifiers() {
  const r = await api("/api/verifiers");
  if (!r.ok) return;
  $("verifier").innerHTML = (await r.json()).map((v) => `<option value="${v.id}">${esc(v.name)} — ${esc(v.organization)}</option>`).join("");
}

$("enrollForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  $("enrollBtn").disabled = true;
  $("enrollMsg").textContent = "نفحص الصور ونستخرج البصمة…";
  $("enrollMsg").className = "";
  try {
    const r = await api("/api/enroll", { method: "POST", body: fd });
    const body = await r.json();
    if (!r.ok) {
      const d = body.detail || {};
      $("enrollMsg").className = "err";
      $("enrollMsg").textContent = "نحتاج صورتين واضحتين على الأقل. " +
        (d.photos || []).map((p) => `${p.file}: ${p.ok ? "✓" : REASON[p.reason] || p.reason}`).join(" · ");
      return;
    }
    $("enrollMsg").textContent = "";
    $("enrollForm").classList.add("hidden");
    $("enrolled").classList.remove("hidden");
    $("eId").textContent = body.bisht_id;
    const url = location.origin + body.verify_url;
    $("eLink").href = body.verify_url;
    $("eLink").textContent = url;
    $("qrImg").src = body.qr;
    $("labelQr").src = body.qr;
    $("labelId").textContent = body.bisht_id;
    $("photoReport").innerHTML = "<tr><th>الصورة</th><th>الحالة</th><th>الوضوح</th><th>اللمعان</th><th>نسبة الزري</th></tr>" +
      body.photos.map((p) => `<tr><td>${esc(p.file)}</td><td><span class="pill ${p.ok ? "ok" : "bad"}">${p.ok ? "مقبولة" : esc(REASON[p.reason] || p.reason)}</span></td>
        <td>${p.blur ?? "—"}</td><td>${p.glare ?? "—"}</td><td>${p.zari ?? "—"}</td></tr>`).join("");
  } catch {
    $("enrollMsg").className = "err";
    $("enrollMsg").textContent = "تعذّر الاتصال بالخادم.";
  } finally {
    $("enrollBtn").disabled = false;
  }
});

$("again").addEventListener("click", () => {
  $("enrollForm").reset();
  renderThumbs();
  $("enrollForm").classList.remove("hidden");
  $("enrolled").classList.add("hidden");
});

async function loadBishts() {
  const rows = await (await api("/api/bishts")).json();
  $("bishtsTable").innerHTML = table(["الرقم", "الحرفي", "النوع", "الصور", "محاولات التحقق", "التاريخ", ""], rows.map((b) => `<tr><td class="mono">${esc(b.bisht_id)}</td><td>${esc(b.artisan_name)}</td><td>${esc(b.bisht_type)}</td>
      <td>${b.refs}</td><td>${b.attempts}</td><td>${fmt(b.created_at)}</td>
      <td><a href="/verify/${esc(b.qr_token)}" target="_blank">الشهادة</a> · <a href="/verify/${esc(b.qr_token)}?demo" target="_blank">وضع العرض</a> · <a href="/api/qr/${esc(b.qr_token)}.png" target="_blank">QR</a></td></tr>`), "ما فيه بشوت موثّقة للحين.");
}

async function loadAttempts() {
  const rows = await (await api("/api/attempts")).json();
  $("attemptsTable").innerHTML = table(["#", "البشت", "النتيجة", "السبب", "غرز متطابقة", "الوقت", "التاريخ"], rows.map((a) => `<tr><td>${a.id}</td><td class="mono">${esc(a.bisht_id)}</td>
      <td><span class="pill ${a.result}">${RESULT[a.result]}</span></td><td>${esc(REASON[a.reason] || "")}</td>
      <td>${a.inliers}</td><td>${(a.seconds ?? 0).toFixed(1)} ث</td><td>${fmt(a.created_at)}</td></tr>`), "ما فيه محاولات تحقق للحين.");
}

async function loadAudit() {
  const d = await (await api("/api/audit")).json();
  $("chain").innerHTML = d.chain.ok
    ? `<span class="pill ok">السلسلة سليمة ✓</span> ${d.chain.records} سجل — لا يمكن تعديل أي سجل بدون أن تنكسر السلسلة.`
    : `<span class="pill bad">السلسلة مكسورة عند السجل ${d.chain.broken_at}</span>`;
  $("auditTable").innerHTML = "<tr><th>#</th><th>الإجراء</th><th>من</th><th>الهدف</th><th>التفاصيل</th><th>البصمة (hash)</th><th>التاريخ</th></tr>" +
    d.records.map((r) => `<tr><td>${r.id}</td><td>${esc(r.action)}</td><td class="mono">${esc(r.actor)}</td><td class="mono">${esc(r.target_id)}</td>
      <td class="mono">${esc(r.details_json)}</td><td class="mono">${esc(r.record_hash.slice(0, 16))}…</td><td>${fmt(r.created_at)}</td></tr>`).join("");
}

loadVerifiers();
