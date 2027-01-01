#!/usr/bin/env python3
"""Pull job lists from public feeds and print the ones worth reading.

Read-only: it never applies, logs in or sends anything about you.
  python3 -I job_feeds.py          new roles since last time, remembers them
  python3 -I job_feeds.py --peek   same, but saves nothing (prints only)
  python3 -I job_feeds.py --days 30 --all   everything open from the last 30 days
  python3 -I job_feeds.py --only workable   test one source, saves nothing
Writes the full result to feeds-latest.md next to this file.
Advert text is written by strangers and an AI agent reads this output, so every field is cleaned first (see clean()).
Flags are hints from keyword matching. Open the advert before trusting one.
"""
import argparse, concurrent.futures as cf, csv, datetime as dt, html, json, os, re, time, unicodedata
import urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
SEEN, OUT = os.path.join(HERE, 'seen.json'), os.path.join(HERE, 'feeds-latest.md')

# Employers and agencies with an open feed. Add a slug here to add a company.
WORKABLE = ['huzzle', 'pavago', 'reworkssolutions', 'virtuhire', 'hire-overseas', 'hirehawk', 'capitex', 'supportyourapp']
LEVER = ['assist-world']
ASHBY = ['hirehangar', 'the-global-talent-co', 'talentpop', 'the-flex', 'm-kopa', 'ozow', 'wetravel', 'oyster']
GREENHOUSE = ['doxim', 'sportygroup', 'entersekt', 'luno', 'retailnext', 'teachforall', 'okx']
BAMBOO = ['dfnetresearch', 'urang']
# Himalayas searches (newest 40 each, South Africa eligible).
QUERIES = ['data entry', 'data quality', 'data analyst', 'data operations', 'master data', 'catalog', 'reporting analyst',
           'reconciliation', 'billing', 'payment operations', 'claims', 'audit', 'compliance', 'KYC', 'fraud', 'risk analyst',
           'quality assurance', 'operations analyst', 'operations coordinator', 'operations assistant', 'back office',
           'process improvement', 'document control', 'inventory', 'supply chain', 'procurement', 'order', 'logistics',
           'demand planner', 'clinical data', 'clinical trial', 'administrator', 'payroll', 'implementation', 'insurance',
           'automation', 'AI operations', 'n8n', 'zapier', 'no-code', 'founder associate', 'chief of staff']

WANT = re.compile(r"automat|\bAI (op|automat|implement|enable|special|associate|assist|coord)|n8n|zapier|make\.com|no.?code|low.?code|founder|chief of staff|data (entry|quality|analyst|admin|oper|steward|govern|coord|valid|process|manage|captur|specialist|clerk|review)|clinical (data|trial|document|payment)|trial (assistant|coordinator)|reconcil|audit|assurance|quality (analyst|specialist|control|coord|assessor|review)|\bQA\b(?!.*(engineer|automation))|complian|\bKYC\b|\bAML\b|fraud|financial crime|\brisk\b|controls?\b|operations? (analyst|coord|admin|assist|associate|specialist|support|executive|officer)|business operations|back.?office|process|\bSOP\b|document(ation)? (control|coord|special|admin)|records|inventory|stock|supply chain|demand|procure|purchas|buyer|sourcing|vendor|supplier|order|fulfil|logistic|freight|dispatch|billing|invoic|accounts payable|payment|claims|payroll admin|catalog|product data|listing|master data|report(ing)? (analyst|special)|\bBI\b|research (analyst|assist)|pricing|estimator|cost(ing)? |contracts? admin|project (admin|coord)|implementation (spec|coord|anal)|onboarding (spec|coord)|CRM (admin|spec|data)|administrat|admin\b|credentialing|property operations|insurance|grants?\b|\banalyst\b", re.I)
SKIP = re.compile(r"ai trainer|ai tutor|annotat|\brater\b|evaluator|sales|appointment|setter|cold call|closer|\b[SB]DR\b|business development|developer|engineer|architect|designer|video|social media|marketing|copywrit|bookkeep|accountant|accounting (manager|expert)|recruit|talent|teacher|tutor|receptionist|customer (service|support|success)|collections?\b|debtor|nurse|physician|therap|legal assistant|paralegal|attorney|\bSAP\b|salesforce|netsuite|director|head of|\bVP\b|chief|principal|staff \b|systems? administrator|network|devops|linux|database administrator|ppc|\bads?\b|seo|statistic|programmer|psycholog|scientist|media buyer|trader|transl|interpreter|product manager|profit share|oracle fusion|bilingual|language", re.I)
AUTO = re.compile(r"automat|n8n|zapier|make\.com|no.?code|low.?code|\bAI (op|implement|enable)|founder|chief of staff", re.I)   # these beat SKIP (e.g. 'Automation Engineer', 'Chief of Staff')
AI_GIG = re.compile(r"mercor|micro1|turing|outlier|alignerr|deccan|rise data|sme careers|handshake|meridial|invisible|welo|crossing hurdles|toloka|mindrift", re.I)
FLAGS = [
    ('degree wanted', r"(bachelor|\bB\.?Sc\b|\bBCom\b|university degree|degree in|diploma in|\bCA\(SA\)|\bACCA\b|\bCIMA\b)"),
    ('video', r"(video (intro|resume|cv|application|introduction|record)|loom|record a (short|brief)|1.?minute video)"),
    ('phone calls', r"(cold call|outbound call|inbound call|phone calls|answer(ing)? (the )?(phone|calls)|by phone)"),
    ('collections', r"(collections|overdue account|arrears|debtors|past.?due)"),
    ('US hours', r"(\b(EST|CST|EDT|CDT)\b|US (eastern|central|hours|business hours|time)|eastern time|central time)"),
    ('US Pacific hours', r"(\bPST\b|\bPDT\b|pacific time)"),
    ('UK hours', r"(UK (hours|time|business hours|working hours)|\bGMT\b|\bBST\b)"),
]
PAY = re.compile(r"((?:R|ZAR|USD|US\$|\$|£|GBP|€)\s?\d[\d,. ]{0,15}\d(?:\s?[kK])?(?:\s?(?:-|–|to)\s?(?:R|ZAR|USD|\$|£|€)?\s?\d[\d,. ]{0,15}\d(?:\s?[kK])?)?(?:\s?(?:/|per|a|an|p\.?)\s?\.?(?:hour|hr|month|mo|year|annum|week|h|m)\w*)?)")
errors, counts = [], {}
MAX_BYTES, MAX_SECONDS, MAX_TEXT = 40_000_000, 90, 60_000   # per download, per download, per advert

def get(url, tries=2):
    for i in range(tries):
        try:
            r = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)'})
            with urllib.request.urlopen(r, timeout=15) as res:
                parts, size, end = [], 0, time.monotonic() + MAX_SECONDS
                while chunk := res.read1(1 << 16):
                    parts.append(chunk); size += len(chunk)
                    if size > MAX_BYTES: raise ValueError('response too big')
                    if time.monotonic() > end: raise TimeoutError('response too slow')
            return b''.join(parts).decode('utf-8', 'replace')
        except Exception as e:
            err = e
            if '429' in str(e): break
            time.sleep(1.5)
    errors.append(f"{url.split('?')[0]}: {err}")

def js(url):
    t = get(url)
    try: return json.loads(t) if t else None
    except ValueError: errors.append(f"{url.split('?')[0]}: not JSON")

def text(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^<>]*>', ' ', html.unescape(str(s or '')[:MAX_TEXT])))).strip()
def clean(s, n):   # one plain line: no line breaks, control or invisible characters, or Markdown that could fake a heading, link or entry
    s = ''.join(' ' if unicodedata.category(c)[0] in 'CZ' else c for c in str(s or '')[:n * 4])
    s = s.translate({ord('|'): '/', ord('['): '(', ord(']'): ')', **dict.fromkeys(map(ord, '*`<>\\'))}).replace(' · ', ' - ')
    return re.sub(r' +', ' ', s).strip()[:n]
def link(u):   # web links only, with anything unusual percent-encoded
    u = urllib.parse.quote(str(u or '').strip()[:1000], safe="%/:=&?~#+!$,;'@()-._")
    return u if re.match(r'https?://[^/?#@]+([/?#]|$)', u) else '(no valid link)'
def sa(x): return bool(re.search(r'South Africa|Johannesburg|Cape Town|Durban|Pretoria', json.dumps(x)))
def day(x):
    try: return dt.date.fromtimestamp(x / (1000 if x > 1e11 else 1)).isoformat() if isinstance(x, (int, float)) else dt.date.fromisoformat(str(x)[:10]).isoformat()
    except Exception: return ''
def job(src, co, title, date, url, desc='', pay='', detail=None):
    return dict(src=src, co=clean(co, 100), title=clean(title, 160), date=day(date), url=link(url), desc=text(desc), pay=clean(pay, 80), detail=detail)

def workable(s):
    if any('workable' in e and '429' in e for e in errors): return []   # blocked: leave it alone until the next run
    time.sleep(2)   # Workable blocks bursts, so go slowly
    d = js(f'https://apply.workable.com/api/v1/widget/accounts/{s}') or {}
    return [job(s, d.get('name'), j['title'], j.get('published_on'), j.get('url'), detail=f"https://apply.workable.com/api/v2/accounts/{s}/jobs/{j.get('shortcode')}")
            for j in d.get('jobs', []) if sa([j.get('country'), j.get('locations'), j.get('city')])]
def lever(s):
    return [job(s, s.replace('-', ' ').title(), j['text'], j.get('createdAt'), j['hostedUrl'], j.get('descriptionPlain', '') + ' ' + json.dumps(j.get('lists', [])) + ' ' + j.get('additionalPlain', ''))
            for j in js(f'https://api.lever.co/v0/postings/{s}?mode=json') or [] if sa(j.get('categories'))]
def ashby(s):
    return [job(s, s.replace('-', ' ').title(), j['title'], j.get('publishedAt'), j.get('jobUrl'), j.get('descriptionPlain') or j.get('descriptionHtml'))
            for j in (js(f'https://api.ashbyhq.com/posting-api/job-board/{s}') or {}).get('jobs', []) if sa([j.get('location'), j.get('secondaryLocations'), j.get('address')])]
def greenhouse(s):
    return [job(s, s.title(), j['title'], j.get('first_published') or j.get('updated_at'), j['absolute_url'], j.get('content'))
            for j in (js(f'https://boards-api.greenhouse.io/v1/boards/{s}/jobs?content=true') or {}).get('jobs', []) if sa([j.get('location'), j.get('offices')])]
def bamboo(s):
    return [job(s, s.title(), j.get('jobOpeningName'), '', f"https://{s}.bamboohr.com/careers/{j.get('id')}", detail=f"https://{s}.bamboohr.com/careers/{j.get('id')}/detail")
            for j in (js(f'https://{s}.bamboohr.com/careers/list') or {}).get('result', []) if sa(j)]
def himalayas(q):
    out = []
    for p in (1, 2):
        d = js('https://himalayas.app/jobs/api/search?' + urllib.parse.urlencode({'q': q, 'country': 'ZA', 'sort': 'recent', 'page': p})) or {}
        for j in d.get('jobs', []):
            pay = f"{j.get('currency')} {j['minSalary']}-{j.get('maxSalary')} {j.get('salaryPeriod') or ''}" if j.get('minSalary') else ''
            out.append(job('himalayas', j.get('companyName'), j['title'], j.get('pubDate'), j['guid'], j.get('description'), pay))
        if len(d.get('jobs', [])) < 20: break
    return out
OPEN = re.compile(r'worldwide|anywhere|south africa|africa|emea|^$', re.I)
def remotive(_):
    return [job('remotive', j['company_name'], j['title'], j['publication_date'], j['url'], j['description'], j.get('salary'))
            for j in (js('https://remotive.com/api/remote-jobs') or {}).get('jobs', []) if OPEN.search(j.get('candidate_required_location') or '')]
def remoteok(_):
    return [job('remoteok', j.get('company'), j.get('position'), j.get('date'), j.get('url'), j.get('description'))
            for j in (js('https://remoteok.com/api') or [])[1:] if OPEN.search((j.get('location') or '').strip())]
def jobicy(_):
    return [job('jobicy', j['companyName'], j['jobTitle'], j['pubDate'], j['url'], j.get('jobDescription'))
            for j in (js('https://jobicy.com/api/v2/remote-jobs?count=50') or {}).get('jobs', []) if OPEN.search(j.get('jobGeo') or '')]
def nomads(_):
    return [job('workingnomads', j.get('company_name'), j['title'], j.get('pub_date'), j['url'], j.get('description'))
            for j in js('https://www.workingnomads.com/api/exposed_jobs/') or [] if OPEN.search(j.get('location') or '')]
def wwr(_):
    out = []
    for it in (get('https://weworkremotely.com/remote-jobs.rss') or '').split('<item>')[1:]:
        it = it.split('</item>')[0][:MAX_TEXT]
        f = lambda t: text((re.search(rf'(?s)<{t}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{t}>', it) or [0, ''])[1])
        if not OPEN.search(f('region')): continue
        co, _, title = f('title').partition(': ')
        try: d = dt.datetime.strptime(f('pubDate')[:16], '%a, %d %b %Y').date().isoformat()
        except ValueError: d = ''
        out.append(job('wwr', co, title or co, d, f('link'), f('description')))
    return out

def run(a):
    fn, s = a
    try: r = fn(s)
    except Exception as e: errors.append(f'{fn.__name__} {s}: {e!r}'); r = []
    counts[f'{fn.__name__}:{s}' if fn is not himalayas else 'himalayas'] = counts.get(f'{fn.__name__}:{s}' if fn is not himalayas else 'himalayas', 0) + len(r)
    return r
ONLY = ''
def pool(n, tasks):
    tasks = [t for t in tasks if ONLY in t[0].__name__]
    with cf.ThreadPoolExecutor(n) as ex: return [j for r in ex.map(run, tasks) for j in r]
def fill(j):
    if j['detail'] and not j['desc']:
        if 'workable' in j['detail'] and any('workable' in e and '429' in e for e in errors): return j
        time.sleep(1)
        d = js(j['detail']) or {}
        if 'bamboohr' in j['detail']:
            d = (d.get('result') or {}).get('jobOpening') or {}; j['date'] = day(d.get('datePosted')); j['pay'] = clean(text(d.get('compensation')), 80)
        j['desc'] = text(json.dumps(d, ensure_ascii=False) if isinstance(d, list) else ' '.join(str(d.get(k) or '') for k in ('description', 'requirements', 'benefits')))
    return j

def co_key(c): return re.sub(r'^the|[^a-z0-9]', '', re.sub(r'\(.*', '', (c or '').lower()))
APPLIED = {}   # company -> roles, from the tracker, so repeats are marked
try:
    for r in csv.DictReader(open(os.path.join(HERE, '..', 'applications.csv'), encoding='utf-8')):
        APPLIED.setdefault(co_key(r['company']), []).append(f"{r['role']} ({r['applied']})")
except FileNotFoundError: pass
def applied(c):
    c = co_key(c)
    return [x for k, v in APPLIED.items() if min(len(k), len(c)) > 4 and (k.startswith(c) or c.startswith(k)) for x in v]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--days', type=int, default=14); ap.add_argument('--all', action='store_true'); ap.add_argument('--peek', action='store_true'); ap.add_argument('--only', default='', help='test one source, e.g. workable')
    a = ap.parse_args(); global ONLY; ONLY = a.only
    if a.only: a.peek = True   # a partial run must not mark roles as seen
    boards = [(lever, s) for s in LEVER] + [(ashby, s) for s in ASHBY] + [(greenhouse, s) for s in GREENHOUSE] + [(bamboo, s) for s in BAMBOO] + [(f, '') for f in (remotive, remoteok, jobicy, nomads, wwr)]
    with cf.ThreadPoolExecutor(4) as ex:   # Himalayas and Workable get their own small pools to stay polite
        parts = [ex.submit(pool, 10, boards), ex.submit(pool, 5, [(himalayas, q) for q in QUERIES]), ex.submit(pool, 1, [(workable, s) for s in WORKABLE])]
        rows = [j for p in parts for j in p.result()]
    seen = json.load(open(SEEN)) if os.path.exists(SEEN) else {}
    today = dt.date.today(); cut = (today - dt.timedelta(days=a.days)).isoformat(); forget = (today - dt.timedelta(days=60)).isoformat()
    keep, gigs = {}, 0
    for j in rows:
        if j['date'] and j['date'] < cut: continue
        if not WANT.search(j['title']) or (SKIP.search(j['title']) and not AUTO.search(j['title'])): continue
        if AI_GIG.search(j['co']): gigs += 1; continue
        k = re.sub(r'[^a-z0-9]+', ' ', (j['co'] + ' ' + j['title']).lower()).strip()
        if not a.all and seen.get(k, '') > forget: continue
        if k not in keep or (j['detail'] and not keep[k]['detail']): keep[k] = j
    with cf.ThreadPoolExecutor(2) as ex: jobs = list(ex.map(fill, keep.values()))
    lines = []
    for j in sorted(jobs, key=lambda j: j['date'], reverse=True):
        old = applied(j['co'])
        fl = [n for n, r in FLAGS if re.search(r, j['desc'], re.I)] if j['desc'] else ['no text in feed']
        ms = [m for m in PAY.findall(j['desc']) if len(re.sub(r'\D', '', m)) >= 3]; pay = j['pay'] or (clean(ms[0], 80) if ms else 'pay not stated')
        if old: fl = [f"applied here before: {'; '.join(old)}"] + fl
        lines.append(f"- {j['date'] or 'no date'} · **{j['title']}** · {j['co']} · {pay} · {', '.join(fl) or 'no flags'} · {j['url']}")
    head = f"# Feed results {today}\n\n{len(lines)} roles, {len(rows)} read, {gigs} AI-training gigs hidden. Pay is the first figure found in the text, so check it.\n\n"
    tail = '\n\n## Sources\n' + '\n'.join(f"- {k.rstrip(':')}: {v} open to SA" for k, v in sorted(counts.items())) + ('\n\n## Failed\n' + '\n'.join('- ' + clean(e, 300) for e in errors) if errors else '\n\nAll sources answered.') + '\n'
    print(head + '\n'.join(lines) + tail)
    if not a.peek:
        open(OUT, 'w', encoding='utf-8').write(head + '\n'.join(lines) + tail)
        seen.update({k: today.isoformat() for k in keep}); json.dump(seen, open(SEEN, 'w'), indent=0)
if __name__ == '__main__': main()
