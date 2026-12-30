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
- **Fails safe.** If the model's reply can't be parsed, the posting becomes a "maybe" for a human, not a silent drop. HTTP calls retry 3 times.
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

1. Edit `profile.example.txt` (or save your own as `profile.txt`, which git ignores), then run `python3 build.py`.
2. Start n8n with `ALERT_EMAIL` set, `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`, and (optional) your tracker CSV mounted read-only at `/jobs` with `N8N_RESTRICT_FILE_ACCESS_TO=/jobs`.
3. In n8n, create an **HTTP Header Auth** credential (`Authorization: Bearer <OpenRouter key>`) and an **SMTP** credential, then import the workflow JSON and point the two nodes at them.
4. Test a posting:

```bash
curl -X POST http://localhost:5678/webhook/score-job \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://example.com/some-job"}'
```

No keys or email addresses are stored in this repo. The workflow reads the address from `$env.ALERT_EMAIL`.
