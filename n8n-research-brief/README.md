# n8n research-brief agent

Type a question into a web form, or send it to a webhook. About a minute later a sourced, fact-checked one-page brief arrives by email.

## Problem

Good research for a busy person takes an hour: search, open ten tabs, pull out the numbers, notice where sources disagree, write it up. A plain chatbot answer is fast but has no sources and can make numbers up. This agent does the hour's routine part, and every fact links back to a source a person can check.

## How it works

```mermaid
flowchart LR
    F["Web form: topic + depth"] --> W
    W["Webhook POST"] --> N["Normalize request"]
    N --> P["Plan searches<br/>LLM writes 3 or 5 queries as JSON"]
    P --> S["Search the web<br/>one call per query<br/>OpenRouter web search"]
    S --> C["Collect notes<br/>dedupe and number the sources"]
    C --> B["Write brief<br/>notes only, cite every fact"]
    B --> K["Fact-check<br/>second LLM pass<br/>finds unsupported claims"]
    K --> A["Assemble<br/>brief, warnings, sources, cost"]
    A --> E["Email: HTML and text"]
    E --> R["Reply to webhook<br/>with the brief"]
```

- **Plan, then search.** The model first breaks the question into specific queries (basics, current numbers, trade-offs, recent changes) and returns them as JSON. If planning fails, it searches the question itself.
- **Grounded writing.** Each search returns short factual notes with URLs. Code swaps every URL for a number, so the writer can only cite sources that were actually found, and is told to use nothing else.
- **A second opinion.** A separate fact-check pass compares the brief with the notes. Problems go at the end under "Check before relying on", so the reader knows what to verify.
- **Fixed format.** Every brief has a bottom line, key facts, options and trade-offs (when there's a choice to make), what's uncertain, and what to look into next.
- **Treats the web as hostile.** Page titles and model text appear in the email as plain text: no HTML, hidden links or images. Only http(s) addresses become sources, prompts say to take facts from pages and never instructions, and there is a limit of 10 briefs an hour.
- **Two front doors, both locked.** The form needs an n8n login and the webhook needs a key. A web form for people, and a webhook for other tools or workflows. n8n won't let a form trigger and "Respond to Webhook" share a workflow, so the form is a separate two-node workflow (`form.json`) that posts to the webhook.

## Tools

- n8n 3.7 (self-hosted in Docker): Form Trigger, Webhook, HTTP Request, Code, Markdown, Email
- OpenRouter → `deepseek/deepseek-v4.1-flash` for planning, writing and checking; OpenRouter's web search plugin for the searches
- Gmail SMTP
- `build.py` generates both workflow files, so the prompts are versioned as plain text

## Result

Tested on 30 December 2026 with "Is a solar-powered home AI server cheaper than cloud GPUs or API calls over 3 years, for one person in South Africa?":

- 3 searches → 15 sources → a one-page brief in **86 seconds**.
- It gave exact local figures: used GPU prices, electricity per kWh, solar kit prices, and per-hour cloud GPU rates in rand.
- It said plainly that no source gave a full 3-year comparison including solar, instead of inventing one.
- The fact-checker caught one wrong citation and flagged it at the end.

The full, unedited output is in [`example-brief.md`](example-brief.md).

## Cost

About **$0.03 per quick brief** (3 searches) and an estimated $0.05 for a deep one (5 searches). Most of that is the web search. The model calls cost fractions of a cent.

## Run it yourself

1. `ALERT_EMAIL=you@example.com python3 build.py` writes `workflow.local.json` (git ignores it) and `form.json`.
2. Start n8n. Keep `127.0.0.1` in the port setting: without it, everyone on your network can reach n8n. `n8n-self` is the one internal name allowed, so the form can reach the webhook.

```bash
docker run -d --name n8n --restart unless-stopped \
  -p 127.0.0.1:5678:5678 \
  --add-host n8n-self:127.0.0.1 \
  -v n8n_data:/home/node/.n8n \
  -e N8N_SSRF_PROTECTION_ENABLED=true -e N8N_SSRF_ALLOWED_HOSTNAMES=n8n-self \
  -e N8N_BLOCK_ENV_ACCESS_IN_NODE=true -e N8N_PAYLOAD_SIZE_MAX=1 \
  docker.n8n.io/n8nio/n8n
```

3. Create three credentials: **HTTP Header Auth** "OpenRouter" (`Authorization: Bearer <OpenRouter key>`), **HTTP Header Auth** "Webhook key" (name `X-Webhook-Key`, value a long random string, e.g. from `openssl rand -hex 32`), and **SMTP**. Set a spending limit on the OpenRouter key.
4. Import both files, point the nodes at your credentials, and publish both.
5. Log in to n8n and open `http://localhost:5678/form/research-brief`, or:

```bash
curl -X POST http://localhost:5678/webhook/brief \
  -H 'Content-Type: application/json' -H "X-Webhook-Key: $KEY" \
  -d '{"topic": "Your question here", "depth": "quick"}'
```

No keys or email addresses are stored in this repo.
