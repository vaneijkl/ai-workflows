# AI workflows and automations

Working automations I designed and use, each with the problem, a diagram, the result and the cost.

**How they were built:** I don't hand-write the code. AI coding agents write it. My part is the rest: spotting the manual work worth automating, deciding what each workflow must and must not do, writing the rules and prompts, testing the output against real cases, choosing the model on cost and accuracy, and running it day to day. That is how I'd work in a team too: AI does the heavy lifting, and judgement and checking stay with a person.

| | Workflow | Tools | Result | Running cost |
|---|---|---|---|---|
| 1 | [**n8n research-brief agent**](n8n-research-brief/) | n8n, web form, webhook, OpenRouter LLM + web search, Gmail | Turns a question into a sourced, fact-checked one-page brief by email in about 90 seconds | ~$0.03 per brief |
| 2 | [**n8n job matcher**](n8n-job-matcher/) | n8n, REST API, webhook, OpenRouter LLM, Gmail | Scores new job postings against a profile, emails one digest; webhook scores any posting on demand | ~$0.0002 per posting |
| 3 | [**Job-search agent loop + model benchmark**](job-search-agent/) | Scheduled AI agent, Python feed collector, browser, OpenRouter | Checks 30+ sources twice a week and reports only real fits. Benchmarked 5 models: the cheapest matched the top model 6/6 | ~$0.01 per run |
| 4 | [**eTenders data-quality review**](etenders-data-review/) | DuckDB SQL, AI agent, Power BI | Found a lost decimal point in 97% of published government award values | Free tools |

## Principles I hold the agents to

- **Cheap checks before LLM calls.** Plain code handles dedupe, dates and obvious filters. The model only gets the judgement calls.
- **Structured output and safe failure.** Models reply in JSON. Anything unreadable goes to a human as "maybe" and is never dropped silently.
- **Measure before choosing a model.** Run the same task on several models, compare with a baseline, then pick the cheapest one that matches.
- **Verify, don't trust.** Automated checks back the results: a separate fact-check pass on every research brief, and 85 SQL assertions in the eTenders project.
- **Humans make the final call.** The agents shortlist and prepare. They don't apply, send or delete on their own.
- **No secrets in code.** Keys live in credential stores or environment variables, and nothing personal is committed.
