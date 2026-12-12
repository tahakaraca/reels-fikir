# Reels idea app

Daily Instagram Reels idea generator for Taha and Sude (content for a camera/tech gift shop).
GitHub Actions (`.github/workflows/calis.yml`, every 5 min) collects page votes from ntfy and, once a day after
`bildirim_saati` (Turkey time) in `ayarlar.json`, asks Groq (gpt-oss + built-in browser_search) for this week's
trends, asks the Gemini free tier for ideas (Gemini free tier has no Search grounding), falls back to `data/bank.json`,
writes `docs/data/gun/YYYY-MM-DD.json`, pushes an ntfy notification and deploys `docs/` to GitHub Pages.

## Working with the user
- Speak **Turkish**. The user is **not a developer**: plain words, no jargon, step-by-step screen-by-screen instructions.
- Code, identifiers and code comments in **English** (user-facing text and data in Turkish).
- Free services only. No Instagram automation, login or scraping.

## Secrets
- `GEMINI_API_KEY`, `GROQ_API_KEY` and `NTFY_TOPIC` live only in GitHub repo secrets. Never print, log, commit or ask the user to paste them in chat.
- The vote topic in `docs/data/site.json` is public by design (the page posts to it).
- `TALIMAT.md` and `BASLA.md` contain personal details and are git-ignored; keep them out of the repo.

## Requests from the page
The page's "Yeni fikir iste" form posts `{"a":"istek", rid, metin, link, n, tur}` to the vote topic; `oylari_topla.py`
queues it in `docs/data/istekler.json`; `fikir_uret.py` (`run_requests`) appends ideas marked `istek` to today's day file
and pushes "İsteğin hazır". Idea ids are never reused (`son_no`), so old votes never land on new ideas.

## Layout
- `urunler.txt`, `ayarlar.json`: user-editable product list and settings.
- `scripts/fikir_uret.py`: generator (stdlib only). `scripts/oylari_topla.py`: vote collector.
- `scripts/build_bank.py`: rebuilds `data/bank.json` + `data/referanslar.json` from ANALIZ.md / ORNEK_FIKIRLER.md and templates.
- `docs/`: the phone page (index.html, app.js, style.css) and generated data.
- Test locally without network side effects: `$env:DRY_RUN='1'; $env:TARIH='2026-12-14'; python scripts/fikir_uret.py`, then delete the test day file and reset `docs/data/index.json`.

## Idea chat
- `sohbet/` is a Cloudflare Worker (`reels-sohbet`, https://reels-sohbet.reels-fikir.workers.dev) that answers per-idea chat
  instantly with Gemini. Its `GEMINI_API_KEY` is a Worker secret (set by the user with `npx wrangler@4 secret put GEMINI_API_KEY`).
- Deploy: `cd sohbet; npx wrangler@4 deploy` (logged in with `wrangler login`). The page reads the URL from `sohbet_url` in `docs/data/site.json`.
- The Worker also has a cron trigger (every 5 min) that dispatches `calis.yml` with the Worker secret `GITHUB_TOKEN`
  (fine-grained, this repo only, Actions read/write), because GitHub's own schedule never fired for this repo.
- The Worker loads the idea from the published day file itself and only accepts the GitHub Pages origin. Chat history lives in the browser's localStorage.
