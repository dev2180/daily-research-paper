# Daily Research Paper ⚡

> Fully automated AI/ML research digest. The board rebuilds every day and publishes to GitHub Pages; how often it emails you is a button on the page itself. Zero paid services.

## What You Get

Every week, a beautiful digest with:

- 🏆 **The lead paper** — ranked by novelty, applicability & community impact
- 📚 **The rest of the board** — 3-bullet summaries ranked for ML practitioners
- 🔍 **No code yet** — hot papers with no GitHub implementation (an unclaimed build)
- 💬 **What they argued about** — the AI threads that drew a crowd on Hacker News
- 🔥 **New repos worth a look** — filtered for real traction, not farmed stars
- 💡 **Do this today** — one concrete hands-on experiment
- 🎛️ **Cadence control** — set daily / weekly / paused from the page

Editions alternate between **roundup** (a ranked board) and **deep-dive** (one paper
taken apart across problem, approach, results, limitations, and what it unlocks).
These are genuinely different pages, not the same layout with a different label.

---



## Stack

| Component | Tool | Cost |
|---|---|---|
| Scheduling | GitHub Actions (daily cron) | Free |
| Papers | arXiv Export API | Free |
| Trending repos | GitHub Search API | Free |
| Community posts | Hacker News Algolia API | Free |
| AI Summarisation | **Groq — GPT-OSS 120B** | Free (14,400 req/day) |
| Email delivery | Gmail SMTP | Free |
| Web hosting | GitHub Pages | Free |
| **Total** | | **$0/year** |

---

## One-Time Setup (< 10 minutes)

### 1. Get a Groq API Key (free)
1. Go to [console.groq.com](https://console.groq.com) and sign up
2. Click **API Keys → Create API Key** → copy it

### 2. Get a Gmail App Password (free)
1. Go to **myaccount.google.com → Security → 2-Step Verification** (must be enabled)
2. Search **App Passwords** → create one for Mail
3. Copy the 16-character password

### 3. Add GitHub Secrets
Go to your repo → **Settings → Secrets and variables → Actions → New repository secret**

| Secret | Value |
|---|---|
| `GROQ_API_KEY` | Your Groq API key |
| `GMAIL_USER` | Your Gmail address |
| `GMAIL_APP_PASSWORD` | 16-char app password from step 2 |
| `RECIPIENT_EMAIL` | Where to send the digest |

### 4. Enable GitHub Pages
Go to **Settings → Pages → Source → Deploy from branch → `gh-pages`**

> **Forked this repo?** GitHub disables scheduled workflows in forks by default —
> the cron will silently never fire. Enable it under **Actions**, or run
> `gh workflow enable "Daily Research Paper - Digest"`.

### 5. Test it
Go to **Actions → Daily Research Paper - Digest → Run workflow**

That's it. The workflow runs daily at 02:30 UTC (8 AM IST): papers fetched,
summarised by GPT-OSS 120B, web page published. Whether an **email** goes out is
decided by `digest_config.json`.

### 6. Choose how often you get email
Use the control at the bottom of the digest page — **Every day**, **Once a week**,
or **Pause email**. The page is a static export with no backend, so the buttons
open a prefilled issue; the `set-cadence` workflow validates it against the repo
owner, commits `digest_config.json`, and closes the issue. The board keeps
rebuilding daily either way.

---

## Local Development

```bash
# Install Python deps
pip install -r requirements.txt

# Run pipeline (dry run — no email sent)
export GROQ_API_KEY=your_key_here
python main.py

# Inspect email preview
open output/email_preview.html

# Run web app locally
cd web && npm install && npm run dev
# → http://localhost:3000
```

---

## Project Structure

```
ml-research-pulse/
├── .github/workflows/
│   └── weekly_digest.yml     # GitHub Actions — cron + full pipeline
├── src/
│   ├── fetch_arxiv.py        # arXiv Export API (cs.AI, cs.LG, stat.ML, cs.CL, cs.CV)
│   ├── fetch_pwc.py          # Semantic Scholar API
│   ├── fetch_github.py       # GitHub Search API — trending ML repos
│   ├── fetch_hn.py           # Hacker News Algolia API
│   ├── aggregator.py         # Merge, dedup, implementation gap detector
│   ├── summariser.py         # Groq GPT-OSS 120B — rank + summarise (1 API call)
│   └── mailer.py             # Gmail SMTP delivery
├── templates/
│   └── email_teaser.html     # Jinja2 HTML email template
├── web/                      # Next.js + Tailwind digest web app
│   ├── app/                  # App Router pages
│   ├── components/           # Hero, PaperOfWeek, TopPapers, etc.
│   └── public/data/          # latest.json injected by pipeline
├── state/seen_papers.json    # Papers already featured (no repeats)
├── digest_config.json        # Email cadence, set from the page
├── main.py                   # Pipeline orchestrator
└── requirements.txt
```

---

## How It Works

```
GitHub Actions (cron: daily 02:30 UTC = 8 AM IST)
  │
  ├── python main.py
  │     ├── fetch: arXiv + Semantic Scholar + GitHub + HN
  │     ├── summarise: Groq GPT-OSS 120B (single batched prompt)
  │     └── save: output/digest_data.json
  │
  ├── cp digest_data.json → web/public/data/latest.json
  ├── npm run build → web/out/ (static export)
  ├── deploy web/out/ → gh-pages branch → GitHub Pages
  ├── commit state/seen_papers.json (so tomorrow does not repeat today)
  └── send HTML email via Gmail SMTP — only if digest_config.json says so
```

## Topic radar

Every run also checks the topics in `topics.json` across arXiv, GitHub, Hacker News and (for new models) Hugging Face, and puts the best few per topic in the email and on the page.

Add or remove a topic by opening an issue with one of these titles, or use **Add a topic** on the page. Only the repository owner's issues count.

```
topic: game engines
topic: game engines | godot, unreal engine, bevy
topic: remove game engines
```

## Email

Sent through [Resend](https://resend.com) from `digest@devayana.dev` when the `RESEND_API_KEY` secret is set. If Resend refuses a message, or there is no key, Gmail (`GMAIL_USER`, `GMAIL_APP_PASSWORD`) is used instead. Gmail app passwords stop working whenever the Google password changes; the Resend key does not.
