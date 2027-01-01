# Job-search agent loop + 5-model benchmark

A scheduled AI agent that checks 30+ job sources twice a week, opens every promising advert, applies a written set of rules, and reports only the roles worth applying for. I then benchmarked five models on the same task to cut its running cost to about a cent.

> **Same problem as the [n8n job matcher](../n8n-job-matcher/), built a different way.** The matcher is a fixed pipeline over one jobs API: cheap, fast, the same steps every time. This agent covers what a pipeline can't: job boards with no API, adverts in every format, and judgement calls that need the whole advert read. It costs more per run, so it runs twice a week, not daily.

## Problem

A remote job search across many boards is repetitive, but it isn't simple filtering. Whether a role fits depends on details in the advert: who can apply from where, the working hours, phone duties, essential qualifications, real pay. A script can collect the postings. Judging them needs something that reads.

## How it works

```mermaid
flowchart TD
    L[Cloudroom loop<br/>Tue + Thu 10:47] --> A[Agent run]
    A --> S1[1. job_feeds.py<br/>30+ public APIs and feeds in ~1 min<br/>dedupe, keyword flags, pay hints]
    A --> S2[2. Job boards in a real browser<br/>search terms from the spec<br/>read-only]
    S1 --> O[3. Open every advert<br/>apply the filters in the spec]
    S2 --> O
    O --> R[Report in the thread<br/>fits best first: why, the catch, which CV<br/>near misses, follow-ups due]
    R --> Log[(Append to check log)]
    R --> H[Human decides and applies]
```

- **Two layers.** `job_feeds.py` (plain Python, no LLM) pulls Workable, Lever, Ashby, Greenhouse and BambooHR company boards plus several remote-job APIs in parallel, with polite rate limits. It remembers what it has shown, and flags "degree wanted", "video", "phone calls", "collections" and "US hours" as hints. The agent then reads the actual adverts and makes the call.
- **The spec is the product.** The agent works from a plain-English instruction file: the order of work, search terms, filters (pay floor, location, hours, degree, calls, collections), what counts as a strong match, and the exact report format. A generic version is in [`spec.example.md`](spec.example.md).
- **Guardrails in code, not only in the prompt.** Adverts are written by strangers, and one could carry hidden instructions. So the agent has no shell, no general file access and no free browsing. [`job-guard.ts`](job-guard.ts) leaves it ten fixed tools: read listed files, run the feeds, open and read job pages, record a role, send one alert. It refuses private addresses, made-up links and any button that applies, signs up or sends. The feed script also strips line breaks, control characters and Markdown from every field.
- **Read-only.** Never apply, sign up, message or accept terms. A source that fails gets one retry, then a line in the report. Companies already applied to are marked, so nothing is reported twice.
- **Human in the loop.** The agent shortlists. A person reads the shortlist and applies.

## The benchmark

The loop first ran on a top-tier model. Before moving it to a cheap model, I gave five models the same input: one 37-role feed plus one Indeed search, with the same spec. The top-tier model's 6 fits were the baseline.

| Model | Fits found (of 6) | Notes |
|---|---|---|
| Claude Opus (baseline) | 6 | Subscription |
| **DeepSeek V4.1 Flash** | **6** | Plus 2 extras, correctly flagged as long shots. About **$0.01** a run |
| Mistral 5 Flash | 6 | Plus 3 looser extras |
| Gemini Helium (free tier) | 5 | Blocked by Cloudflare on one board |
| Kimi K3.2 Flash | 4 | Missed two fits |

All three paid OpenRouter runs together cost $0.06. **Decision:** the loop moves to DeepSeek V4.1 Flash via OpenRouter, with the free Gemini tier as backup. It matches the baseline at a fraction of the cost.

## Tools

- Cloudroom loops (scheduled agent runs), with agents on Claude Code, then Pi + OpenRouter
- Python 3 standard library only (`job_feeds.py`)
- A separate Chrome used only for job boards with no API, reached through the fixed tools
- OpenRouter for model choice and per-run cost tracking

## Result

- Runs unattended twice a week. Its first scheduled run led to an application the next day.
- Every listed role comes with the reason it fits, the catch, and which CV version to send, so deciding takes minutes.

## Cost

About **$0.01 per run** on DeepSeek V4.1 Flash (about $1 a year at two runs a week). The feed script is free.

## Files

- [`job_feeds.py`](job_feeds.py): the feed collector. Run `python3 -I job_feeds.py --peek` to print the results without saving anything.
- [`job-guard.ts`](job-guard.ts): the tool lockdown, an extension for the Pi coding agent. Setup is at the top of the file.
- [`config.example.json`](config.example.json): the files and job sites it allows.
- [`spec.example.md`](spec.example.md): a generic version of the agent's instructions.
