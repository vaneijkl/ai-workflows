"""Builds the n8n job matcher workflow. Run: python3 build.py, then import the JSON into n8n."""
import json, os, uuid

# The candidate profile and rules live in a text file so the workflow can be reused.
# profile.txt (your real one, git-ignored) wins over profile.example.txt.
HERE = os.path.dirname(os.path.abspath(__file__))
REAL = os.path.join(HERE, "profile.txt")
PROFILE_FILE = REAL if os.path.exists(REAL) else os.path.join(HERE, "profile.example.txt")
OUT = os.path.join(HERE, "workflow.local.json" if PROFILE_FILE == REAL else "workflow.json")
SPEC = ('You screen remote job postings for one candidate. Reply with JSON only.' + "\n\n"
        + open(PROFILE_FILE, encoding="utf-8").read().strip()
        + "\n\nReturn:" + ' {"fit": 0-10, "verdict": "apply" | "maybe" | "skip", "why": "<one sentence>", "catch": "<one sentence or empty>", "cv": "<best CV version from the list above>", "pay": "<as stated or \'not listed\'>"}')

MODEL = "deepseek/deepseek-v4.1-flash-1214"
MIN_FIT = 7
APPLICATIONS_CSV = "/jobs/applications.csv"   # columns: applied, company, role, ...

FETCH = r"""
// Pull the newest Himalayas jobs open to South Africa (3 pages = 60 jobs).
const out = [];
for (let page = 1; page <= 3; page++) {
  const res = await this.helpers.httpRequest({
    url: 'https://himalayas.app/jobs/api/search',
    qs: { country: 'ZA', sort: 'recent', page },
    json: true,
  });
  for (const j of res.jobs || []) out.push({ json: j });
}
return out;
"""

PREFILTER = r"""
// Cheap filters before any LLM call: skip jobs already seen, older than 3 days,
// obviously out of scope by title, or already applied for (from applications.csv).
// Saves money and keeps the LLM for judgement calls.
const key = s => String(s || '').toLowerCase().replace(/\(.*/, '').replace(/^the\s+/, '').replace(/[^a-z0-9]/g, '');
const applied = {};   // company key -> [{role, applied}]
for (const r of $input.all()) {
  const c = key(r.json.company);
  if (c.length > 4) (applied[c] = applied[c] || []).push({ role: key(r.json.role), label: `${r.json.role} (${r.json.applied})` });
}
const before = co => { const c = key(co);
  return Object.entries(applied).filter(([k]) => c.length > 4 && (k.startsWith(c) || c.startsWith(k))).flatMap(([, v]) => v); };
const seen = $getWorkflowStaticData('global');
seen.ids = seen.ids || {};
const now = Date.now() / 1000;
const skipTitle = /(engineer|developer|devops|designer|sales|account executive|sdr|bdr|appointment|bookkeep|accountant|nurse|physician|recruiter|marketing|teacher|tutor|video editor)/i;
const out = [];
for (const item of $('Fetch Himalayas (SA)').all()) {
  const j = item.json;
  if (seen.ids[j.guid]) continue;
  seen.ids[j.guid] = Math.floor(now);
  if (now - Number(j.pubDate) > 3 * 86400) continue;
  if (skipTitle.test(j.title) && !/automat|n8n|zapier|no.?code|low.?code|\bAI (op|implement|enable)/i.test(j.title)) continue;   // 'Automation Engineer' stays
  const prior = before(j.companyName);
  const t = key(j.title);
  if (prior.some(p => p.role && (t.includes(p.role) || p.role.includes(t)))) continue;   // same role: already applied
  const text = String(j.description || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  out.push({ json: {
    source: 'himalayas',
    title: j.title, company: j.companyName, url: j.applicationLink || j.guid,
    location: (j.locationRestrictions || []).slice(0, 15).join(', ') || 'not stated',
    pay: j.minSalary ? `${j.currency} ${j.minSalary}-${j.maxSalary} ${j.salaryPeriod}` : 'not listed',
    applied_before: prior.map(p => p.label).join('; '),
    text: text.slice(0, 9000),
  }});
}
// Forget ids older than 30 days so static data stays small.
for (const [k, t] of Object.entries(seen.ids)) if (now - t > 30 * 86400) delete seen.ids[k];
return out;
"""

MANUAL = r"""
// Webhook input: {"url": "..."} and/or {"text": "...", "title": "...", "company": "..."}.
const b = $json.body || {};
if (!b.url && !b.text) throw new Error('Send "url" or "text" in the JSON body.');
let text = b.text || '';
if (!text && b.url) {
  const html = await this.helpers.httpRequest({ url: b.url, headers: { 'User-Agent': 'Mozilla/5.0' } });
  text = String(html).replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
}
return [{ json: { source: 'webhook', title: b.title || '', company: b.company || '', url: b.url || '',
  location: 'see text', pay: 'see text', text: text.slice(0, 12000) } }];
"""

PARSE = r"""
// Merge the LLM's JSON verdict back onto each posting. Bad JSON becomes a "maybe" for a human to check.

return $input.all().map((item, i) => {
  const src = $('Collect postings').all()[i]?.json || {};
  let v;
  try {
    const raw = item.json.choices[0].message.content;
    v = JSON.parse(raw.slice(raw.indexOf('{'), raw.lastIndexOf('}') + 1));
  } catch (e) {
    v = { fit: 5, verdict: 'maybe', why: 'Could not read the model reply; check by hand.', catch: '', cv: '', pay: '' };
  }
  const cost = item.json.usage?.cost ?? null;
  return { json: { ...src, text: undefined, ...v, pay: v.pay || src.pay, cost_usd: cost } };
});
"""

DIGEST = r"""
// One email per run, best fit first.
const rows = $input.all().map(i => i.json).sort((a, b) => b.fit - a.fit);
const lines = rows.map(r =>
  `${r.fit}/10 · ${r.title} · ${r.company} · ${r.pay}\n  Why: ${r.why}\n  Catch: ${r.catch || '-'}\n  CV: ${r.cv}` +
  (r.applied_before ? `\n  Applied here before: ${r.applied_before}` : '') + `\n  ${r.url}`);
return [{ json: {
  subject: `Job matcher: ${rows.length} new fit${rows.length === 1 ? '' : 's'}`,
  body: lines.join('\n\n') + `\n\nScored by ${'MODEL'} via OpenRouter.`,
}}];
""".replace("'MODEL'", json.dumps(MODEL))

def node(name, type_, version, pos, params, **extra):
    n = {"id": str(uuid.uuid4()), "name": name, "type": type_, "typeVersion": version,
         "position": pos, "parameters": params}
    n.update(extra)
    return n

llm_body = (
    "={{ JSON.stringify({ model: " + json.dumps(MODEL) + ", temperature: 0, "
    "response_format: { type: 'json_object' }, usage: { include: true }, "
    "messages: [ { role: 'system', content: " + json.dumps(SPEC) + " }, "
    "{ role: 'user', content: 'Title: ' + $json.title + '\\nCompany: ' + $json.company + "
    "'\\nLocation tags: ' + $json.location + '\\nPay: ' + $json.pay + '\\n\\n' + $json.text } ] }) }}"
)

nodes = [
    node("Every weekday 08:00", "n8n-nodes-base.scheduleTrigger", 1.2, [0, 0],
         {"rule": {"interval": [{"field": "cronExpression", "expression": "0 8 * * 1-5"}]}}),
    node("Run now", "n8n-nodes-base.manualTrigger", 1, [0, -160], {}),
    node("Fetch Himalayas (SA)", "n8n-nodes-base.code", 2, [220, 0], {"jsCode": FETCH}),
    # Reads the application tracker (mounted read-only into the container). If it's missing, the run carries on.
    node("Read applications.csv", "n8n-nodes-base.readWriteFile", 1, [440, 0],
         {"operation": "read", "fileSelector": APPLICATIONS_CSV, "options": {}},
         executeOnce=True, alwaysOutputData=True, onError="continueRegularOutput"),
    node("Parse CSV", "n8n-nodes-base.extractFromFile", 1, [660, 0], {"operation": "csv", "options": {}},
         alwaysOutputData=True, onError="continueRegularOutput"),
    node("New & in scope", "n8n-nodes-base.code", 2, [880, 0], {"jsCode": PREFILTER}),
    node("Webhook: score a posting", "n8n-nodes-base.webhook", 2, [0, 260],
         {"httpMethod": "POST", "path": "score-job", "responseMode": "responseNode"},
         webhookId=str(uuid.uuid4())),
    node("Read posting", "n8n-nodes-base.code", 2, [220, 260], {"jsCode": MANUAL}),
    node("Collect postings", "n8n-nodes-base.noOp", 1, [1100, 120], {}),
    node("Score with LLM", "n8n-nodes-base.httpRequest", 4.2, [1320, 120], {
        "method": "POST", "url": "https://openrouter.ai/api/v1/chat/completions",
        "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
        "sendBody": True, "specifyBody": "json", "jsonBody": llm_body,
        "options": {"batching": {"batch": {"batchSize": 1, "batchInterval": 500}}, "timeout": 60000},
    }, retryOnFail=True, maxTries=3, waitBetweenTries=3000,
       credentials={"httpHeaderAuth": {"id": "openrouter1", "name": "OpenRouter"}}),
    node("Attach verdict", "n8n-nodes-base.code", 2, [1540, 120], {"jsCode": PARSE}),
    node("From webhook?", "n8n-nodes-base.if", 2.2, [1760, 120], {
        "conditions": {"options": {"caseSensitive": True, "typeValidation": "loose", "version": 2},
                       "combinator": "and",
                       "conditions": [{"id": str(uuid.uuid4()), "leftValue": "={{ $json.source }}",
                                       "rightValue": "webhook",
                                       "operator": {"type": "string", "operation": "equals"}}]}}),
    node("Reply with verdict", "n8n-nodes-base.respondToWebhook", 1.1, [1980, 20],
         {"respondWith": "json", "responseBody": "={{ JSON.stringify($json, null, 2) }}"}),
    node(f"Fit >= {MIN_FIT}", "n8n-nodes-base.filter", 2.2, [1980, 220], {
        "conditions": {"options": {"caseSensitive": True, "typeValidation": "loose", "version": 2},
                       "combinator": "and",
                       "conditions": [{"id": str(uuid.uuid4()), "leftValue": "={{ $json.fit }}",
                                       "rightValue": MIN_FIT,
                                       "operator": {"type": "number", "operation": "gte"}}]}}),
    node("Build digest", "n8n-nodes-base.code", 2, [2200, 220], {"jsCode": DIGEST}),
    node("Email me", "n8n-nodes-base.emailSend", 2.1, [2420, 220], {
        "fromEmail": "={{ $env.ALERT_EMAIL }}", "toEmail": "={{ $env.ALERT_EMAIL }}",
        "subject": "={{ $json.subject }}", "emailFormat": "text", "text": "={{ $json.body }}",
        "options": {}}, credentials={"smtp": {"id": "gmailsmtp1", "name": "Gmail SMTP"}}),
]

def link(a, b, out=0):
    return (a, out, b)

edges = [link("Every weekday 08:00", "Fetch Himalayas (SA)"), link("Run now", "Fetch Himalayas (SA)"), link("Fetch Himalayas (SA)", "Read applications.csv"), link("Read applications.csv", "Parse CSV"), link("Parse CSV", "New & in scope"),
         link("New & in scope", "Collect postings"), link("Webhook: score a posting", "Read posting"),
         link("Read posting", "Collect postings"), link("Collect postings", "Score with LLM"),
         link("Score with LLM", "Attach verdict"), link("Attach verdict", "From webhook?"),
         link("From webhook?", "Reply with verdict", 0), link("From webhook?", f"Fit >= {MIN_FIT}", 1),
         link(f"Fit >= {MIN_FIT}", "Build digest"), link("Build digest", "Email me")]
connections = {}
for a, o, b in edges:
    c = connections.setdefault(a, {"main": []})["main"]
    while len(c) <= o: c.append([])
    c[o].append({"node": b, "type": "main", "index": 0})

wf = {"name": "Job matcher (Himalayas + webhook → LLM → email)", "nodes": nodes,
      "connections": connections, "settings": {"executionOrder": "v1", "timezone": "Africa/Johannesburg"},
      "active": False, "id": "jobmatcher01", "pinData": {}}
json.dump(wf, open(OUT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("wrote", os.path.basename(OUT), "with", len(nodes), "nodes, profile from", os.path.basename(PROFILE_FILE))
