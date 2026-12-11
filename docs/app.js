// Reels idea page: shows daily ideas, records votes via ntfy (collected into data/oylar.json by the workflow).
const S = { site: {}, days: [], dayData: {}, server: {}, local: {}, tab: "bugun", openDay: null, hedef: { kisa: 20, urun: 5 } };
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function getJSON(url) {
  const r = await fetch(`${url}?v=${Date.now()}`, { cache: "no-store" });
  if (!r.ok) throw new Error(url + " " + r.status);
  return r.json();
}

function loadLocal() {
  try { S.local = JSON.parse(localStorage.getItem("oylar") || "{}"); } catch { S.local = {}; }
}
function saveLocal() { localStorage.setItem("oylar", JSON.stringify(S.local)); }
function pending() { try { return JSON.parse(localStorage.getItem("bekleyen") || "[]"); } catch { return []; } }
function setPending(list) { localStorage.setItem("bekleyen", JSON.stringify(list)); }

function eff(id) {
  const s = S.server[id] || {};
  const l = S.local[id];
  if (l && (!s.t || l.t > s.t)) return { ...s, ...l };
  return s;
}

function toast(msg) {
  const el = $("#bildirim");
  el.textContent = msg; el.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => (el.hidden = true), 1800);
}

async function send(msg) {
  const r = await fetch(`https://ntfy.sh/${S.site.oy_konusu}`, { method: "POST", body: JSON.stringify(msg) });
  if (!r.ok) throw new Error("ntfy " + r.status);
}

async function flushPending() {
  const list = pending();
  const rest = [];
  for (const m of list) { try { await send(m); } catch { rest.push(m); } }
  setPending(rest);
}

async function act(id, a) {
  const now = new Date().toISOString();
  const cur = eff(id);
  let msg;
  if (a === "like" || a === "dislike") {
    const next = cur.oy === a ? null : a;
    S.local[id] = { ...(S.local[id] || {}), oy: next, t: now };
    msg = { id, a: next ?? "clear" };
  } else {
    const next = !cur.cekildi;
    S.local[id] = { ...(S.local[id] || {}), cekildi: next, cekildi_t: next ? now : cur.cekildi_t, t: now };
    msg = { id, a: next ? "shot" : "unshot", t: now };
    if (next && cur.oy !== "like") { S.local[id].oy = "like"; }
  }
  saveLocal();
  render();
  try { await send(msg); toast("Kaydedildi ✓"); }
  catch { setPending([...pending(), msg]); toast("İnternet yok, sonra gönderilecek"); }
}

function allIdeas() {
  const out = [];
  for (const d of S.days) for (const i of (S.dayData[d]?.fikirler || [])) out.push({ ...i, _gun: d });
  return out;
}

function renderCounter() {
  const ay = new Date().toISOString().slice(0, 7);
  let kisa = 0, urun = 0;
  for (const i of allIdeas()) {
    const v = eff(i.id);
    if (v.cekildi && (v.cekildi_t || "").startsWith(ay)) i.tur === "urun" ? urun++ : kisa++;
  }
  const box = (ad, n, h) => `<div class="olcu">${ad}: <b>${n}/${h}</b> ${n >= h ? "🎉" : `· ${h - n} kaldı`}
    <div class="bar"><i style="width:${Math.min(100, (n / h) * 100)}%"></i></div></div>`;
  $("#sayac").innerHTML = box("Bu ay kısa Reels", kisa, S.hedef.kisa) + box("Ürün videosu", urun, S.hedef.urun);
}

function card(i) {
  const v = eff(i.id);
  const urun = i.tur === "urun";
  const list = (arr) => (arr || []).map((x) => `<li>${esc(x)}</li>`).join("");
  return `<article class="kart ${v.oy === "dislike" ? "elendi" : ""}">
    <h2>${urun ? "🎥 " : ""}${esc(i.baslik)}</h2>
    <div class="etiketler">
      ${urun ? `<span class="etiket urun">Ürün videosu</span>` : ""}
      <span class="etiket">📦 ${esc(i.urun)}</span><span class="etiket">👤 ${esc(i.kim)}</span>
      <span class="etiket">⏱ ${esc(i.sure)}</span><span class="etiket">${"⭐".repeat(i.zorluk || 1)} zorluk</span>
      <span class="etiket">🧩 ${esc(i.kalip)}</span>
    </div>
    <div class="detay">
      <div class="alan"><div class="ad">${urun ? "İlk 3 saniye" : "İlk 2 saniye"}</div>${esc(i.ilk_2_saniye)}</div>
      <div class="ekran">“${esc(i.ekran_yazisi)}” <button class="kopyala" data-copy="${esc(i.ekran_yazisi)}">kopyala</button></div>
      <div class="alan"><div class="ad">Çekim sırası</div><ol>${list(i.cekim)}</ol></div>
      ${urun ? `<div class="alan"><div class="ad">Öne çıkan özellikler</div><ul>${list(i.ozellikler)}</ul></div>
      <div class="alan"><div class="ad">Kapanış</div>${esc(i.kapanis)}</div>` : ""}
      <div class="alan"><div class="ad">Ses</div>${esc(i.ses)}</div>
      <div class="alan"><div class="ad">Açıklama <button class="kopyala" data-copy="${esc(i.aciklama)}">kopyala</button></div>${esc(i.aciklama)}</div>
      ${i.referans_url ? `<a class="ref" href="${esc(i.referans_url)}" target="_blank" rel="noopener">▶ Referans video #${esc(i.referans)} (Instagram)</a>` : ""}
    </div>
    <div class="dugmeler">
      <button class="like ${v.oy === "like" ? "secili" : ""}" data-id="${esc(i.id)}" data-a="like">👍 Çekelim</button>
      <button class="dislike ${v.oy === "dislike" ? "secili" : ""}" data-id="${esc(i.id)}" data-a="dislike">${v.oy === "dislike" ? "↩ Geri al" : "👎 Ele"}</button>
      <button class="shot ${v.cekildi ? "secili" : ""}" data-id="${esc(i.id)}" data-a="shot">${v.cekildi ? "✅ Çekildi" : "🎬 Çekildi"}</button>
    </div>
  </article>`;
}

function fmtDay(d) {
  return new Date(d + "T12:00:00").toLocaleDateString("tr-TR", { weekday: "long", day: "numeric", month: "long" });
}

function render() {
  renderCounter();
  document.querySelectorAll("#sekmeler button").forEach((b) => b.classList.toggle("aktif", b.dataset.tab === S.tab));
  const main = $("#icerik");
  if (!S.days.length) { main.innerHTML = `<p class="bos">Henüz fikir yok. İlk fikirler bir sonraki sabah gelecek.</p>`; return; }
  if (S.tab === "bugun") {
    const d = S.openDay || S.days[0];
    const data = S.dayData[d];
    const uyari = (data?.uyarilar || []).map((u) => `<div class="uyari">⚠️ ${esc(u)}</div>`).join("");
    const gundem = data?.gundem?.length
      ? `<details class="gundem"><summary>📈 Bu haftanın gündemi (${data.gundem.length})</summary><ul>${data.gundem.map((g) => `<li>${esc(g)}</li>`).join("")}</ul></details>` : "";
    main.innerHTML = `<div class="gun-baslik">${fmtDay(d)}${data?.kaynak === "yedek" ? " · yedek fikir bankasından" : ""}</div>` + uyari + gundem +
      (data ? data.fikirler.map(card).join("") : `<p class="bos">Bu gün bulunamadı.</p>`);
  } else if (S.tab === "cekilecek") {
    const items = allIdeas().filter((i) => { const v = eff(i.id); return v.oy === "like" && !v.cekildi; });
    main.innerHTML = items.length ? items.map(card).join("") : `<p class="bos">Henüz 👍 verilen fikir yok.</p>`;
  } else if (S.tab === "cekildi") {
    const items = allIdeas().filter((i) => eff(i.id).cekildi)
      .sort((a, b) => (eff(b.id).cekildi_t || "").localeCompare(eff(a.id).cekildi_t || ""));
    main.innerHTML = items.length ? items.map(card).join("") : `<p class="bos">Henüz çekilen video yok.</p>`;
  } else {
    main.innerHTML = `<div class="gun-listesi">` + S.days.map((d) => {
      const n = (S.dayData[d]?.fikirler || []).length;
      return `<a href="#${d}">${fmtDay(d)} · ${n} fikir</a>`;
    }).join("") + `</div>`;
  }
}

document.addEventListener("click", (e) => {
  const tab = e.target.closest("#sekmeler button");
  if (tab) { S.tab = tab.dataset.tab; if (S.tab === "bugun") S.openDay = null; history.replaceState(null, "", location.pathname); render(); window.scrollTo(0, 0); return; }
  const b = e.target.closest(".dugmeler button");
  if (b) { act(b.dataset.id, b.dataset.a); return; }
  const c = e.target.closest(".kopyala");
  if (c) { navigator.clipboard?.writeText(c.dataset.copy).then(() => toast("Kopyalandı")); }
});

window.addEventListener("hashchange", openHash);
function openHash() {
  const d = location.hash.slice(1);
  if (/^\d{4}-\d{2}-\d{2}$/.test(d) && S.days.includes(d)) { S.tab = "bugun"; S.openDay = d; render(); window.scrollTo(0, 0); }
}

async function init() {
  loadLocal();
  try {
    const [site, index, oylar] = await Promise.all([getJSON("data/site.json"), getJSON("data/index.json"), getJSON("data/oylar.json")]);
    S.site = site; S.server = oylar.oylar || {};
    if (site.hedef) S.hedef = site.hedef;
    S.days = (index.gunler || []).slice(0, 120);
    const loaded = await Promise.all(S.days.map((d) => getJSON(`data/gun/${d}.json`).catch(() => null)));
    S.days.forEach((d, n) => { if (loaded[n]) S.dayData[d] = loaded[n]; });
    // Drop local entries the server already reflects.
    for (const id of Object.keys(S.local)) { const s = S.server[id]; if (s?.t && s.t >= S.local[id].t) delete S.local[id]; }
    saveLocal();
  } catch (err) {
    $("#icerik").innerHTML = `<p class="bos">Yüklenemedi. İnternet bağlantını kontrol edip sayfayı yenile.</p>`;
    return;
  }
  render();
  openHash();
  flushPending();
}
init();
