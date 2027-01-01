# n8n job matcher

An n8n workflow that reads new remote job postings every weekday, has an LLM score each one against a candidate profile, and emails one digest of the good fits. A webhook scores any single posting on demand.

> **Same problem as the [job-search agent](../job-search-agent/), built a different way.** This is a fixed n8n pipeline: one API source, the same steps every time, a fraction of a cent per posting, every weekday. The agent reads 30+ sources and real job boards in a browser and copes with messy adverts, but costs more and runs twice a week. Together they make a cheap daily net plus a thorough twice-weekly sweep.

## Problem

Remote job boards post dozens of roles a day, and most fail on one detail buried in the advert: "US only", a collections target, an essential degree. Reading them all by hand takes an hour a day. Keyword filters miss those details, or drop good roles over one word.

## How it works

```mermaid
flowchart LR
    A[Schedule<br/>weekdays 08:00] --> B[Fetch 60 newest jobs<br/>Himalayas API]
    B --> T[Read application tracker<br/>CSV]
    T --> C[Pre-filter in code<br/>seen before? older than 3 days?<br/>title out of scope? already applied?]
    W[Webhook POST<br/>url or text] --> D[Read posting<br/>fetch + strip HTML]
    C --> E[Score with LLM<br/>OpenRouter, JSON reply]
    D --> E
    E --> F[Attach verdict<br/>bad JSON → 'maybe']
    F --> G{From webhook?}
    G -- yes --> H[Reply with verdict]
    G -- no --> I[Fit ≥ 7] --> J[Build digest] --> K[Email via Gmail SMTP]
```

- **Cheap checks first.** Dedupe, age and title filters run in plain JavaScript before any LLM call. Seen job IDs live in n8n's workflow static data and expire after 30 days.
- **Knows what's already been done.** It reads the application tracker (a CSV) and skips roles already applied for. Other roles at those companies get an "Applied here before" note in the digest.
- **The LLM does the judgement calls.** A short system prompt holds the profile, the hard rules (any one means fit = 0) and the soft rules (lower the score, explain in `catch`). It returns strict JSON: `fit`, `verdict`, `why`, `catch`, `cv`, `pay`.
- **Fails safe.** If the model's reply can't be parsed, the posting goes in the digest marked "CHECK BY HAND". If the tracker can't be read, the digest says so. HTTP calls and the email retry 3 times.
- **Treats adverts as hostile.** Postings are written by strangers. The webhook needs a key, fetches public web addresses only, and is limited to 60 calls an hour. The model is told never to follow a posting's instructions, and only its six scoring fields are used, so an advert can't change its own link, title or company.
- **One email, not twenty.** Fits are sorted best first into a single digest.

## Tools

- n8n 3.7 (self-hosted in Docker, bound to localhost only)
- Himalayas public jobs API
- OpenRouter → `deepseek/deepseek-v4.1-flash`, temperature 0, JSON mode
- Gmail SMTP with an app password
- `build.py` generates the workflow JSON, so the prompt and code nodes are versioned as plain text

## Result

Tested on 30 December 2026:

- **Scheduled run:** 60 postings fetched → 38 after the pre-filter → 2 scored 7 or more and were emailed. Both were roles the candidate had already found and applied to by hand that week.
- **Webhook:** a matching data-admin role scored 9/10 ("apply"); a US-only collections role scored 0/10 with the reason stated.
- **Prompt test before building:** 4 of 4 sample postings classified correctly.
- **After adding the tracker check:** a fresh run of 60 postings skipped the two roles already applied for, and flagged 7 others at companies applied to before.

## Cost

About **$0.0001–0.0002 per posting**. The 38-posting run cost **$0.006**. That is roughly $0.03 a week for a daily run, and n8n itself is free when self-hosted.

## Run it yourself

1. Save your profile as `profile.txt` (git ignores it; start from `profile.example.txt`), then run `ALERT_EMAIL=you@example.com python3 build.py`. It writes `workflow.local.json`, which git also ignores.
2. Start n8n. Keep `127.0.0.1` in the port setting: without it, everyone on your network can reach n8n. The `/jobs` lines are optional; mount a folder that holds only the tracker CSV.

```bash
docker run -d --name n8n --restart unless-stopped \
  -p 127.0.0.1:5678:5678 \
  --add-host n8n-self:127.0.0.1 \
  -v n8n_data:/home/node/.n8n \
  -e N8N_SSRF_PROTECTION_ENABLED=true -e N8N_SSRF_ALLOWED_HOSTNAMES=n8n-self \
  -e N8N_BLOCK_ENV_ACCESS_IN_NODE=true -e N8N_PAYLOAD_SIZE_MAX=1 \
  -v /path/to/tracker-folder:/jobs:ro -e N8N_RESTRICT_FILE_ACCESS_TO=/jobs \
  docker.n8n.io/n8nio/n8n
```

3. In n8n, create three credentials: **HTTP Header Auth** "OpenRouter" (`Authorization: Bearer <OpenRouter key>`), **HTTP Header Auth** "Webhook key" (name `X-Webhook-Key`, value a long random string, e.g. from `openssl rand -hex 32`), and **SMTP**. Import the workflow JSON and point the nodes at them. Set a spending limit on the OpenRouter key.
4. Test a posting:

```bash
curl -X POST http://localhost:5678/webhook/score-job \
  -H 'Content-Type: application/json' -H "X-Webhook-Key: $KEY" \
  -d '{"url": "https://example.com/some-job"}'
```

No keys or email addresses are stored in this repo. Your address goes only into `workflow.local.json`.
