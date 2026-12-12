// Cloudflare Worker: per-idea chat for the Reels idea page.
// Keeps GEMINI_API_KEY secret (set with `wrangler secret put GEMINI_API_KEY`), answers instantly.
// The idea itself is read from the published page data, so the client cannot inject a fake idea.

const ALLOWED_ORIGINS = ["https://tahakaraca.github.io", "http://localhost:8765"];
const DAY_URL = "https://tahakaraca.github.io/reels-fikir/data/gun/";
const RAW_URL = "https://raw.githubusercontent.com/tahakaraca/reels-fikir/main/";
const MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"];
const MAX_TURNS = 20;
const MAX_CHARS = 2000;

function systemPrompt(idea, products) {
  return [
    "Sen Türkiye'de Instagram Reels için çalışan deneyimli bir yaratıcı yönetmen ve çekim koçusun.",
    "Karşındaki Taha; eşi Sude ile birlikte bir kamera/teknoloji hediye mağazası için telefonla Reels çekiyor.",
    "Profesyonel ekipmanları yok: telefon, ürünün kendisi, ev/şehir mekânları. Yazılımcı ya da profesyonel kameraman değiller.",
    "Aşağıdaki Reels fikri hakkında konuşuyorsunuz. Anlamadığı yeri sade, somut ve adım adım anlat:",
    "kadraj (yakın/geniş, dikey 9:16), telefonun tutuluşu ve açısı, ışık, mesafe, kim nerede durur, her çekim kaç saniye,",
    "geçişler, ekran yazısının ne zaman çıkacağı, ses seçimi. Gerekirse 'çekim listesi' gibi numaralı adımlar ver.",
    "Fikri geliştirmesini isterse fikrin yeni hâlini aynı alanlarla yaz (başlık, ilk 2 saniye, ekran yazısı, çekim sırası, süre, ses, açıklama).",
    "Kurallar: Türkçe yaz (ç, ğ, ı, ö, ş, ü kullan). Kısa paragraflar ve maddeler kullan; özellikle istenmedikçe 250 kelimeyi geçme.",
    "Ürün özelliği uydurma, sadece aşağıdaki listeyi kullan. Instagram'daki videoların görüntü/ses/metnini birebir kopyalamayı önerme.",
    "",
    "## Fikir",
    JSON.stringify(idea, null, 1),
    "",
    "## Mağazanın ürünleri",
    products,
  ].join("\n");
}

function json(obj, status, cors) {
  return new Response(JSON.stringify(obj), {
    status, headers: { ...cors, "Content-Type": "application/json; charset=utf-8" },
  });
}

// GitHub's own cron never fired for this repo, so this Worker's cron trigger starts the workflow instead.
// GITHUB_TOKEN is a Worker secret: a fine-grained token limited to this repo with "Actions: read and write".
async function dispatchWorkflow(env) {
  if (!env.GITHUB_TOKEN) return;
  const r = await fetch("https://api.github.com/repos/tahakaraca/reels-fikir/actions/workflows/calis.yml/dispatches", {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${env.GITHUB_TOKEN}`,
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "reels-sohbet-cron",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  if (!r.ok) console.log("dispatch failed", r.status, (await r.text()).slice(0, 200));
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(dispatchWorkflow(env));
  },

  async fetch(req, env) {
    const origin = req.headers.get("Origin") || "";
    const cors = {
      "Access-Control-Allow-Origin": ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0],
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };
    if (req.method === "OPTIONS") return new Response(null, { headers: cors });
    if (req.method !== "POST") return json({ hata: "Sadece POST" }, 405, cors);
    if (!ALLOWED_ORIGINS.includes(origin)) return json({ hata: "İzin yok" }, 403, cors);
    if (!env.GEMINI_API_KEY) return json({ hata: "Sohbet aracına Gemini anahtarı eklenmemiş" }, 500, cors);

    let body;
    try { body = await req.json(); } catch { return json({ hata: "Bozuk istek" }, 400, cors); }
    const id = String(body.id || "");
    const m = id.match(/^(\d{4}-\d{2}-\d{2})-\d{1,3}$/);
    if (!m) return json({ hata: "Fikir bulunamadı" }, 400, cors);
    const contents = (Array.isArray(body.mesajlar) ? body.mesajlar : [])
      .filter((x) => x && typeof x.metin === "string" && x.metin.trim())
      .slice(-MAX_TURNS)
      .map((x) => ({ role: x.kim === "ben" ? "user" : "model", parts: [{ text: x.metin.slice(0, MAX_CHARS) }] }));
    while (contents.length && contents[0].role !== "user") contents.shift();
    if (!contents.length || contents[contents.length - 1].role !== "user") {
      return json({ hata: "Mesaj yok" }, 400, cors);
    }

    const [day, products] = await Promise.all([
      fetch(DAY_URL + m[1] + ".json", { cf: { cacheTtl: 60 } }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
      fetch(RAW_URL + "urunler.txt", { cf: { cacheTtl: 300 } }).then((r) => (r.ok ? r.text() : "")).catch(() => ""),
    ]);
    const idea = day?.fikirler?.find((f) => f.id === id);
    if (!idea) return json({ hata: "Fikir bulunamadı (sayfa yeni güncellendiyse 1-2 dk sonra dene)" }, 404, cors);
    const productLines = products.split("\n").filter((l) => l.trim() && !l.trim().startsWith("#")).join("\n");

    const payload = JSON.stringify({
      systemInstruction: { parts: [{ text: systemPrompt(idea, productLines) }] },
      contents,
      generationConfig: { temperature: 0.8, maxOutputTokens: 4096 },
    });
    let lastStatus = 0;
    for (const model of MODELS) {
      try {
        const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "x-goog-api-key": env.GEMINI_API_KEY },
          body: payload,
          signal: AbortSignal.timeout(25000),  // a stuck model must not hang the chat: try the next one
        });
        lastStatus = r.status;
        if (r.status === 429 || r.status >= 500 || r.status === 404) continue;
        const d = await r.json();
        if (!r.ok) {
          const msg = d?.error?.message || "";
          return json({ hata: /API key/i.test(msg) ? "Gemini anahtarı geçersiz" : "Yapay zekâ hata verdi" }, 502, cors);
        }
        const text = (d.candidates?.[0]?.content?.parts || []).filter((p) => !p.thought).map((p) => p.text || "").join("").trim();
        if (text) return json({ cevap: text, model }, 200, cors);
      } catch { /* try next model */ }
    }
    return json({
      hata: lastStatus === 429 ? "Yapay zekânın günlük ücretsiz kotası doldu, yarın tekrar dene"
        : "Yapay zekâ şu an cevap veremedi, biraz sonra tekrar dene",
    }, 503, cors);
  },
};
