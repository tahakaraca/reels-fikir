// Reels idea page: shows daily ideas, records votes via ntfy (collected into data/oylar.json by the workflow).
const S = { site: {}, days: [], dayData: {}, server: {}, local: {}, istekler: {}, prefill: null, formOpen: false,
  tab: "bugun", openDay: null, hedef: { kisa: 20, urun: 5 } };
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
  const label = msg.a === "dislike" ? "Elendi: \"Elenen\" sekmesine taşındı" : msg.a === "clear" && cur.oy === "dislike" ? "Geri alındı ✓" : "Kaydedildi ✓";
  try { await send(msg); toast(label); }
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
  return `<article class="kart" id="k-${esc(i.id)}">
    <h2>${urun ? "🎥 " : ""}${esc(i.baslik)}</h2>
    <div class="etiketler">
      ${urun ? `<span class="etiket urun">Ürün videosu</span>` : ""}
      ${i.gundem_no || /gündem/i.test(i.kalip || "") ? `<span class="etiket gundem-etiket">📈 gündemden${i.gundem_no ? " #" + i.gundem_no : ""}</span>` : ""}
      ${i.bankadan ? `<span class="etiket">📚 hazır fikir</span>` : ""}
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
      ${i.kaynak_url ? `<a class="ref" href="${esc(i.kaynak_url)}" target="_blank" rel="noopener">▶ Gönderdiğin video</a>` : ""}
    </div>
    <div class="dugmeler">
      <button class="like ${v.oy === "like" ? "secili" : ""}" data-id="${esc(i.id)}" data-a="like">👍 Çekelim</button>
      <button class="dislike ${v.oy === "dislike" ? "secili" : ""}" data-id="${esc(i.id)}" data-a="dislike">${v.oy === "dislike" ? "↩ Geri al" : "👎 Ele"}</button>
      <button class="shot ${v.cekildi ? "secili" : ""}" data-id="${esc(i.id)}" data-a="shot">${v.cekildi ? "✅ Çekildi" : "🎬 Çekildi"}</button>
    </div>
    ${S.tab === "sohbet" || !S.site.sohbet_url ? "" : `<a class="sohbet-ac" href="#sohbet/${esc(i.id)}">💬 Bu fikir hakkında sor / detaylandır${chatLog(i.id).length ? ` (${Math.ceil(chatLog(i.id).length / 2)} mesaj)` : ""}</a>`}
  </article>`;
}

// ---- per-idea chat: answered instantly by the Cloudflare Worker in sohbet/ (keeps the AI key secret) ----
const chatLog = (id) => { try { return JSON.parse(localStorage.getItem("sohbet:" + id) || "[]"); } catch { return []; } };
const saveChat = (id, log) => localStorage.setItem("sohbet:" + id, JSON.stringify(log.slice(-40)));
const CHAT_HINTS = ["Çekim sırasını adım adım, çok basit anlat", "Telefonu nasıl tutalım, nereden çekelim?",
  "Bu fikri daha iyi nasıl yaparız?", "Hiç ekipmanımız yok, sadece telefonla nasıl çekeriz?"];

function fmtMsg(t) {
  return esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/^#{1,4}\s*(.+)$/gm, "<b>$1</b>").replace(/^\s*[-*]\s+/gm, "• ");
}

function chatView(i) {
  const log = chatLog(i.id);
  const msgs = log.map((m) => `<div class="mesaj ${m.kim === "ben" ? "ben" : "o"}${m.hata ? " hata" : ""}">${fmtMsg(m.metin)}</div>`).join("");
  return `<button class="geri" data-geri>← Geri</button>
    <details class="sohbet-fikir"><summary>💡 ${esc(i.baslik)} <span class="alt">(fikri görmek için dokun)</span></summary>${card(i)}</details>
    <div class="mesajlar">${msgs || `<p class="ipucu">Bu fikirde anlamadığın yeri, neyi nasıl çekeceğini ya da fikri nasıl daha iyi yapabileceğinizi sor. Cevap birkaç saniyede gelir.</p>`}
      ${S.chatBusy === i.id ? `<div class="mesaj o yaziyor">yazıyor…</div>` : ""}</div>
    ${log.length ? "" : `<div class="oneriler">${CHAT_HINTS.map((h) => `<button data-oneri="${esc(h)}">${esc(h)}</button>`).join("")}</div>`}
    <div class="sohbet-yaz"><textarea id="sohbet-metin" rows="2" placeholder="Mesajını yaz…">${esc(S.chatDraft || "")}</textarea>
      <button id="sohbet-gonder" ${S.chatBusy ? "disabled" : ""}>Gönder</button></div>
    ${log.length ? `<button class="sohbet-sil" data-sohbet-sil>Sohbeti temizle</button>` : ""}`;
}

async function sendChat(text) {
  const id = S.detail;
  text = (text || "").trim();
  if (!text || S.chatBusy) return;
  if (!S.site.sohbet_url) { toast("Sohbet henüz kurulmadı"); return; }
  const log = chatLog(id).filter((m) => !m.hata);
  log.push({ kim: "ben", metin: text.slice(0, 2000) });
  saveChat(id, log); S.chatDraft = ""; S.chatBusy = id; render(); scrollChat();
  let reply;
  try {
    const r = await fetch(S.site.sohbet_url, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, mesajlar: log }), signal: AbortSignal.timeout(90000) });
    const d = await r.json().catch(() => ({}));
    reply = d.cevap ? { kim: "o", metin: d.cevap } : { kim: "o", metin: "⚠️ " + (d.hata || "Cevap alınamadı, tekrar dene"), hata: true };
  } catch {
    reply = { kim: "o", metin: "⚠️ Cevap gelmedi. İnternetini kontrol edip mesajını tekrar gönder.", hata: true };
  }
  saveChat(id, [...chatLog(id), reply]);
  S.chatBusy = null;
  if (S.tab === "sohbet" && S.detail === id) { render(); scrollChat(); }
}
function scrollChat() { const m = $(".sohbet-yaz"); if (m) m.scrollIntoView({ block: "end" }); }

// ---- "new ideas" requests: sent to the vote topic, picked up by the workflow (every ~5 min) ----
function myRequests() { try { return JSON.parse(localStorage.getItem("isteklerim") || "[]"); } catch { return []; } }

function requestBox() {
  const done = new Set((S.istekler.biten || []).map((r) => r.rid));
  const waiting = myRequests().filter((r) => !done.has(r.rid) && Date.now() - r.t < 3 * 3600e3);
  const p = S.prefill || {};
  return `<details class="istek" ${S.formOpen || p.link ? "open" : ""}>
    <summary>✨ Yeni fikir iste</summary>
    <p class="ipucu">Fikirleri beğenmediysen ya da gördüğün bir videoyu uyarlatmak istiyorsan buradan iste. 5–15 dakika içinde bildirim gelir.</p>
    <textarea id="istek-metin" rows="3" placeholder="Ne istiyorsun? (boş bırakabilirsin)&#10;Ör: mikrofonla komik fikirler / bu videoyu bizim kameraya uyarla: videoda kız kamerayı çantadan çıkarıyor…">${esc(p.text || "")}</textarea>
    <input id="istek-link" type="url" inputmode="url" placeholder="Video bağlantısı (isteğe bağlı)" value="${esc(p.link || "")}">
    <div class="istek-satir">
      <select id="istek-n"><option value="3">3 fikir</option><option value="1">1 fikir</option><option value="2">2 fikir</option><option value="5">5 fikir</option></select>
      <select id="istek-tur"><option value="kisa">Kısa Reels</option><option value="urun">Ürün videosu</option></select>
      <button id="istek-gonder">Gönder</button>
    </div>
    <p class="ipucu">Bağlantı verirsen videonun içini web'de aramayı dener; Instagram çoğu zaman izin vermez. Bu yüzden videoda ne olduğunu bir cümleyle yazarsan fikir çok daha isabetli olur.</p>
    ${waiting.map((r) => `<div class="bekliyor">⏳ Hazırlanıyor: “${esc(r.metin || "yeni fikirler")}”</div>`).join("")}
  </details>`;
}

async function postRequest(fields) {
  const rid = Math.random().toString(36).slice(2, 12).padEnd(8, "0");
  try {
    await send({ a: "istek", rid, ...fields });
    localStorage.setItem("isteklerim", JSON.stringify(
      [...myRequests(), { rid, metin: fields.metin, gundem_no: fields.gundem_no, gun: S.days[0], t: Date.now() }].slice(-20)));
    toast("İsteğin alındı ✓ Bildirim gelecek");
    return true;
  } catch { toast("Gönderilemedi, internetini kontrol et"); return false; }
}

async function sendRequest() {
  const metin = $("#istek-metin").value.trim();
  const link = $("#istek-link").value.trim();
  if (link && !/^https?:\/\/\S+$/.test(link)) { toast("Bağlantı https:// ile başlamalı"); return; }
  if (await postRequest({ metin, link, n: Number($("#istek-n").value), tur: $("#istek-tur").value })) {
    $("#istek-metin").value = ""; $("#istek-link").value = "";
    history.replaceState(null, "", location.pathname);
    render();
  }
}

// Trend list: each item links to the idea built on it, or offers to turn it into one.
function gundemBox(d, data) {
  const done = new Set((S.istekler.biten || []).map((r) => r.rid));
  const items = data.gundem.map((g, n) => {
    const no = n + 1;
    const ideas = data.fikirler.filter((i) => i.gundem_no === no && visible(i));
    const waiting = myRequests().some((r) => r.gun === d && r.gundem_no === no && !done.has(r.rid) && Date.now() - r.t < 3 * 3600e3);
    let action = "";
    if (ideas.length) action = ideas.map((i) => `<a class="gundem-link" href="#k-${esc(i.id)}">→ Fikir: ${esc(i.baslik)}</a>`).join("");
    else if (waiting) action = `<span class="gundem-link">⏳ Fikre çevriliyor…</span>`;
    else if (d === S.days[0]) action = `<button class="cevir" data-cevir="${no}">✨ Fikre çevir</button>`;
    const flag = g.startsWith("🔥") ? "" : `<span class="dogrulanmadi">doğrulanmamış</span> `;
    const text = flag + esc(g).replace(/\(?(https?:\/\/[^\s()]+)\)?/g, (_, u) => ` <a class="kaynak" href="${u}" target="_blank" rel="noopener">kaynak ↗</a>`);
    return `<li><span class="no">${no}.</span> ${text}${action ? `<div>${action}</div>` : ""}</li>`;
  }).join("");
  const used = data.gundem.filter((_, n) => data.fikirler.some((i) => i.gundem_no === n + 1)).length;
  return `<details class="gundem" ${S.gundemOpen ? "open" : ""}><summary>📈 Bu haftanın gündemi (${data.gundem.length} akım, ${used} tanesi fikirde)</summary>
    <p class="ipucu">🔥 = kaynağı bulunan, gerçekten yayılmış akım. "doğrulanmamış" = yapay zekânın tahmini, kaynağı yok; ilham olarak kullan. Fikre dönüşmemiş bir akımı "✨ Fikre çevir" ile 1 çekime hazır fikre çevirebilirsin.</p>
    <ul>${items}</ul></details>`;
}

async function convertTrend(no) {
  const g = S.dayData[S.days[0]].gundem[no - 1];
  S.gundemOpen = true;
  if (await postRequest({ metin: `Gündemdeki şu akımı bizim ürünlerle çekime hazır bir Reels fikrine çevir: ${g}`, link: "", n: 1, tur: "kisa", gundem_no: no })) render();
}

// Eliminated ideas live only in the "Elenen" tab (shot ones stay visible in "Çekilen").
const visible = (i) => eff(i.id).oy !== "dislike";

function fmtDay(d) {
  return new Date(d + "T12:00:00").toLocaleDateString("tr-TR", { weekday: "long", day: "numeric", month: "long" });
}

function render() {
  const tm = $("#istek-metin");  // keep what was typed across re-renders
  if (tm) { S.prefill = { text: tm.value, link: $("#istek-link").value }; S.formOpen = $(".istek").open; }
  const gd = $(".gundem");
  if (gd) S.gundemOpen = gd.open;
  const cm = $("#sohbet-metin");
  if (cm) S.chatDraft = cm.value;
  renderCounter();
  const activeTab = S.tab === "detay" ? "elendi" : S.tab === "sohbet" ? S.prevTab : S.tab;
  document.querySelectorAll("#sekmeler button").forEach((b) => b.classList.toggle("aktif", b.dataset.tab === activeTab));
  const main = $("#icerik");
  if (!S.days.length) { main.innerHTML = `<p class="bos">Henüz fikir yok. İlk fikirler bir sonraki sabah gelecek.</p>`; return; }
  if (S.tab === "bugun") {
    const d = S.openDay || S.days[0];
    const data = S.dayData[d];
    const uyari = (data?.uyarilar || []).map((u) => `<div class="uyari">⚠️ ${esc(u)}</div>`).join("");
    const gundem = data?.gundem?.length ? gundemBox(d, data) : "";
    const all = (data?.fikirler || []).filter(visible);
    const daily = all.filter((i) => !i.istek);
    const groups = {};
    for (const i of all.filter((i) => i.istek)) (groups[i.istek] ||= []).push(i);
    const extra = Object.values(groups).map((g) =>
      `<div class="istek-baslik">✨ İsteğinle gelenler: “${esc(g[0].istek_metni)}”</div>` + g.map(card).join("")).join("");
    main.innerHTML = (d === S.days[0] ? requestBox() : "") +
      `<div class="gun-baslik">${fmtDay(d)}${data?.yogun ? " · 🔥 gündem yoğun" : ""}${data?.kaynak === "yedek" ? " · yedek fikir bankasından" : ""}</div>` + uyari + gundem +
      (data ? (daily.map(card).join("") || `<p class="bos">Bu günün fikirlerinin hepsi elendi. Yukarıdan yeni fikir isteyebilirsin.</p>`) + extra
        : `<p class="bos">Bu gün bulunamadı.</p>`);
  } else if (S.tab === "elendi") {
    const items = allIdeas().filter((i) => !visible(i));
    main.innerHTML = items.length
      ? `<p class="ipucu">Elediğin fikirler. Ayrıntısını görmek için başlığa dokun; geri almak istersen açılan sayfada "↩ Geri al"a bas.</p><div class="gun-listesi">` +
        items.map((i) => `<a href="#fikir/${esc(i.id)}"><b>${esc(i.baslik)}</b><span class="alt">${fmtDay(i._gun)} · ${esc(i.urun)}</span></a>`).join("") + `</div>`
      : `<p class="bos">Elenen fikir yok.</p>`;
  } else if (S.tab === "sohbet") {
    const i = allIdeas().find((x) => x.id === S.detail);
    main.innerHTML = i ? chatView(i) : `<button class="geri" data-geri>← Geri</button><p class="bos">Fikir bulunamadı.</p>`;
  } else if (S.tab === "detay") {
    const i = allIdeas().find((x) => x.id === S.detail);
    main.innerHTML = `<button class="geri" data-geri>← Geri</button>` + (i ? card(i) : `<p class="bos">Fikir bulunamadı.</p>`);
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
  if (e.target.closest("#istek-gonder")) { sendRequest(); return; }
  const cv = e.target.closest("[data-cevir]");
  if (cv) { convertTrend(Number(cv.dataset.cevir)); return; }
  const gl = e.target.closest(".gundem-link[href]");
  if (gl) { e.preventDefault(); document.getElementById(gl.getAttribute("href").slice(1))?.scrollIntoView({ behavior: "smooth" }); return; }
  if (e.target.closest("#sohbet-gonder")) { sendChat($("#sohbet-metin").value); return; }
  const on = e.target.closest("[data-oneri]");
  if (on) { sendChat(on.dataset.oneri); return; }
  if (e.target.closest("[data-sohbet-sil]")) {
    if (confirm("Bu fikirle ilgili sohbet silinsin mi?")) { localStorage.removeItem("sohbet:" + S.detail); render(); }
    return;
  }
  if (e.target.closest("[data-geri]")) {
    if (history.length > 1 && S.cameFromList) history.back();
    else { S.tab = S.tab === "sohbet" ? S.prevTab || "bugun" : "elendi"; history.replaceState(null, "", location.pathname); render(); }
    return;
  }
  const b = e.target.closest(".dugmeler button");
  if (b) { act(b.dataset.id, b.dataset.a); return; }
  const c = e.target.closest(".kopyala");
  if (c) { navigator.clipboard?.writeText(c.dataset.copy).then(() => toast("Kopyalandı")); }
});

window.addEventListener("hashchange", openHash);
function openHash() {
  const d = location.hash.slice(1);
  if (/^\d{4}-\d{2}-\d{2}$/.test(d) && S.days.includes(d)) { S.tab = "bugun"; S.openDay = d; render(); window.scrollTo(0, 0); }
  else if (d.startsWith("fikir/")) { S.cameFromList = S.tab === "elendi"; S.tab = "detay"; S.detail = d.slice(6); render(); window.scrollTo(0, 0); }
  else if (d.startsWith("sohbet/")) {
    if (S.tab !== "sohbet") { S.prevTab = S.tab === "detay" ? "elendi" : S.tab; S.cameFromList = true; }
    S.tab = "sohbet"; S.detail = d.slice(7); render(); scrollChat();
  }
  else if (!d && S.tab === "detay") { S.tab = "elendi"; render(); }
  else if (!d && S.tab === "sohbet") { S.tab = S.prevTab || "bugun"; render(); }
}

async function init() {
  loadLocal();
  try {
    const [site, index, oylar] = await Promise.all([getJSON("data/site.json"), getJSON("data/index.json"), getJSON("data/oylar.json")]);
    S.site = site; S.server = oylar.oylar || {};
    S.istekler = await getJSON("data/istekler.json").catch(() => ({}));
    // Shared from another app (Android share sheet) or opened with ?link=...
    const q = new URLSearchParams(location.search);
    const shared = [q.get("link"), q.get("url"), q.get("text"), q.get("title")].filter(Boolean).join(" ");
    const url = (shared.match(/https?:\/\/\S+/) || [])[0];
    if (url) S.prefill = { link: url, text: shared.replace(url, "").trim() };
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
