// Locks down the job-search agent: no shell, no general file access, no free browsing.
// Install: copy to ~/.pi/agent/extensions/ and run the loop in a folder named "job_loop" (next to job_feeds/)
// that holds a config.json. Sessions in any other folder are not affected.
//
// Why: the agent reads adverts written by strangers. Prompt rules help, but only removing the tools
// guarantees that a hostile advert can't read keys, run commands or send data somewhere.
import { execFile } from "node:child_process";
import { lookup } from "node:dns/promises";
import { existsSync, readFileSync, realpathSync, writeFileSync, renameSync } from "node:fs";
import { BlockList, isIP } from "node:net";
import { homedir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";

const LOOP = process.cwd();
const JOBS = dirname(LOOP);
const PAGE = 15000;   // characters of page text per call

const text = (t: string) => ({ content: [{ type: "text" as const, text: t }], details: {} });
const line = (s: unknown, n: number) => String(s ?? "").replace(/[\p{C}\p{Z}]+/gu, " ").trim().slice(0, n);
const str = (description: string) => ({ type: "string", description });
const obj = (properties: object, required: string[] = []) => ({ type: "object", properties, required, additionalProperties: false }) as any;

const run = (cmd: string, args: string[], input = "", ms = 120000) =>
  new Promise<string>((ok, fail) => {
    const p = execFile(cmd, args, { timeout: ms, maxBuffer: 2e7 }, (e, out, err) =>
      e ? fail(new Error(line(err || e.message, 600))) : ok(out));
    p.stdin?.on("error", () => {});   // the command may exit without reading its input
    p.stdin?.end(input);
  });

// --- Addresses: http(s), public, and either on a known job site or a link already seen in the feeds or on a page.
// The last rule stops a hostile page from making the agent send data out inside a made-up link.
const priv = new BlockList();
for (const [a, n] of [["0.0.0.0", 8], ["10.0.0.0", 8], ["100.64.0.0", 10], ["127.0.0.0", 8], ["169.254.0.0", 16], ["172.16.0.0", 12], ["192.0.0.0", 24], ["192.168.0.0", 16], ["198.18.0.0", 15], ["224.0.0.0", 3]] as const) priv.addSubnet(a, n, "ipv4");
for (const [a, n] of [["::", 127], ["fc00::", 7], ["fe80::", 10], ["ff00::", 8], ["64:ff9b::", 96], ["2002::", 16]] as const) priv.addSubnet(a, n, "ipv6");
const norm = (u: string) => { try { const x = new URL(u); x.hash = ""; return x.href; } catch { return ""; } };

// Runs in browser-harness. Input is JSON on the first line, never pasted into code.
const BROWSER = `
import json, re
a = json.loads(ARGS)
if a["op"] == "open":
    new_tab(a["url"]) if not a["reuse"] else goto_url(a["url"])
    wait_for_load(); wait(2)
if a["op"] == "click":
    hit = js("""((want) => {
      const t = e => (e.innerText || e.getAttribute('aria-label') || e.value || '').replace(/\\\\s+/g, ' ').trim();
      const all = [...document.querySelectorAll('a,button,[role=button],[role=tab],[role=option],[role=menuitem],[role=link],summary')].filter(e => e.offsetParent !== null);
      const e = all.find(e => t(e) === want) || all.find(e => t(e).toLowerCase() === want.toLowerCase());
      if (!e) return 'none';
      if (e.closest('form') && (e.type === 'submit') && (e.closest('form').method === 'post')) return 'form';
      e.scrollIntoView({block: 'center'}); e.click(); return 'ok';
    })(""" + json.dumps(a["text"]) + ")")
    print("CLICK:" + str(hit)); wait(3)
if a["op"] == "scroll":
    for _ in range(4): js("window.scrollBy(0, innerHeight * 2)"); wait(0.7)
if a["op"] == "close":
    release_tabs()
else:
    r = js("""(() => ({url: location.href, title: document.title, text: (document.body ? document.body.innerText : '').slice(0, 400000),
      links: [...document.querySelectorAll('a[href]')].slice(0, 1500).map(l => [(l.innerText || l.getAttribute('aria-label') || '').replace(/\\\\s+/g, ' ').trim().slice(0, 120), l.href])}))()""")
    print("PAGE:" + json.dumps(r))
`;

export default function (pi: any) {
  if (basename(LOOP) !== "job_loop") return;

  const cfg = JSON.parse(readFileSync(join(LOOP, "config.json"), "utf8"));
  const readable = new Set((cfg.readable as string[]).map((f) => resolve(LOOP, f.replace(/^~(?=\/)/, homedir()))));
  const hosts = (cfg.sites as string[]).map((h) => h.toLowerCase());
  const seen = new Set<string>();
  const feeds = join(JOBS, "job_feeds", "feeds-latest.md");
  const log = join(JOBS, "job-check-log.md");
  const learn = (s: string) => { for (const m of s.matchAll(/https?:\/\/[^\s)>"]+/g)) seen.add(norm(m[0])); };
  for (const f of [feeds, log]) if (existsSync(f)) learn(readFileSync(f, "utf8"));
  let page: any = null, opened = false, added = 0;

  const check = async (u: string) => {
    let x: URL;
    try { x = new URL(u); } catch { throw new Error("Not a valid web address."); }
    if (!/^https?:$/.test(x.protocol) || x.username || x.port) throw new Error("Only plain http(s) links are allowed.");
    const h = x.hostname.toLowerCase();
    if (/log-?out|sign-?out|unsubscribe|withdraw|delete|deactivate/i.test(x.pathname + x.search)) throw new Error("This link could change an account.");
    if (!hosts.some((s) => h === s || h.endsWith("." + s)) && !seen.has(norm(u))) throw new Error("This link is not on a known job site and was not seen in the feeds or on a page.");
    const ips = isIP(h.replace(/[[\]]/g, "")) ? [] : await lookup(h, { all: true });
    if (!ips.length || ips.some((i) => i.address.startsWith("::ffff:") || priv.check(i.address, i.family === 6 ? "ipv6" : "ipv4"))) throw new Error("This address is private or has no public name.");
  };
  const browse = async (a: any) => {
    const out = await run("browser-harness", [], `ARGS = ${JSON.stringify(JSON.stringify(a))}\n` + BROWSER, 90000);
    const click = out.match(/^CLICK:(.*)$/m)?.[1];
    if (click === "none") throw new Error("No visible link or button has exactly that text.");
    if (click === "form") throw new Error("That button submits a form. Not allowed.");
    const j = out.split("\n").find((l) => l.startsWith("PAGE:"));
    if (!j) throw new Error("The page gave no text: " + line(out, 300));
    const p = JSON.parse(j.slice(5));
    // A page can redirect, so check where it ended up before showing anything from it.
    const end = new URL(p.url);
    if (!/^https?:$/.test(end.protocol)) throw new Error("The page led somewhere that is not a website.");
    seen.add(norm(p.url)); await check(p.url);
    for (const [, href] of p.links) if (/^https?:/.test(href)) seen.add(norm(href));
    opened = true;
    return (page = p);
  };
  const show = (from = 0, find = "") => {
    const links = page.links.filter(([t, h]: string[]) => t && /^https?:/.test(h) && (!find || (t + " " + h).toLowerCase().includes(find.toLowerCase())));
    return text(`URL: ${page.url}\nTitle: ${line(page.title, 200)}\n\n<page_text untrusted="true">\n${page.text.slice(from, from + PAGE)}\n</page_text>\n` +
      (page.text.length > from + PAGE ? `More text: call job_page with from=${from + PAGE}\n` : "") +
      `\nLinks (${Math.min(links.length, 120)} of ${links.length}):\n` + links.slice(0, 120).map(([t, h]: string[]) => `- ${t} → ${h}`).join("\n"));
  };

  const tool = (name: string, description: string, parameters: any, execute: (p: any) => Promise<any>) =>
    pi.registerTool({ name, label: name, description, parameters, execute: (_id: string, p: any) => execute(p) });

  tool("job_feeds", "Run the feed script. Returns roles new since the last run. Set all=true if the last run broke off before reporting.",
    obj({ all: { type: "boolean" } }), async ({ all }) => {
      const out = await run("python3", ["-I", join(JOBS, "job_feeds", "job_feeds.py"), ...(all ? ["--all"] : [])], "", 600000);
      learn(out); return text(out);
    });
  tool("job_open", "Open a job site or advert in the browser and read it. Searches go in the address, e.g. ?q=...", obj({ url: str("http(s) link"), find_links: str("only list links containing this") }, ["url"]),
    async ({ url, find_links }) => { await check(url); await browse({ op: "open", url, reuse: opened }); return show(0, find_links); });
  tool("job_page", "Read more of the page that is open now, or filter its links.", obj({ from: { type: "number" }, find_links: str("only list links containing this") }),
    async ({ from, find_links }) => { if (!page) throw new Error("No page is open."); return show(Math.max(0, Math.floor(from || 0)), find_links); });
  tool("job_scroll", "Scroll the open page down to load more, then read it again.", obj({}), async () => { if (!opened) throw new Error("No page is open."); await browse({ op: "scroll" }); return show(); });
  tool("job_click", "Click a link, tab, filter, sort option or cookie button on the open page by its exact visible text. Buttons that apply, sign up, send or save are refused.", obj({ text: str("exact visible text") }, ["text"]),
    async ({ text: t }) => {
      t = line(t, 120);
      const cookie = /^(accept|reject|allow|decline|deny|refuse)( all| only| necessary| essential| optional| non-essential)*( cookies)?$|^(ok|got it|close)$/i.test(t);
      if (!t || (!cookie && /\b(appl(y|ication)|submit|send|message|connect|follow|sign|log ?(in|out)|register|join|create|save|delete|remove|withdraw|accept|agree|confirm|continue|upload|pay|buy|subscribe|unsubscribe|post|invite|easy)\b/i.test(t))) throw new Error("Refused: this could apply, send or change something. Read only.");
      if (!opened) throw new Error("No page is open.");
      await browse({ op: "click", text: t }); return show();
    });
  tool("job_tasks", "List the user's job tasks, to avoid adding a role twice.", obj({}), async () => text(await run("room-cli", ["tasks", "list", "--project", cfg.tasks_project, "--limit", "200"])));
  tool("job_add", "Record one new role: adds a line to the check log and a task to the user's board.",
    obj({ company: str(""), role: str(""), pay: str("as stated, or 'not listed'"), url: str("advert link"), notes: str("why it fits, the catch, which CV") }, ["company", "role", "pay", "url", "notes"]),
    async (p) => {
      if (++added > 30) throw new Error("Limit: 30 new roles a run.");
      await check(p.url);
      const [co, role, pay, url] = [line(p.company, 120), line(p.role, 160), line(p.pay, 120), norm(p.url)];
      const old = readFileSync(log, "utf8");
      if (old.includes(url)) throw new Error("This link is already in the log.");
      const d = new Date(), day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      await run("room-cli", ["tasks", "create", "--project", cfg.tasks_project, "--status", "todo", `--title=${role} · ${co}`, `--description=${pay}. ${url}\n${line(p.notes, 1500)}`]);
      const entry = `${day} · ${co} · ${role} · ${pay} · ${url}\n`;
      const at = old.search(/^\d{4}-\d\d-\d\d · /m);
      writeFileSync(log + ".tmp", at < 0 ? old.trimEnd() + "\n\n" + entry : old.slice(0, at) + entry + old.slice(at));
      renameSync(log + ".tmp", log);
      return text("Added to the log and the board.");
    });
  tool("job_alert", "Send the one short phone alert at the end of a run.", obj({ new_roles: { type: "integer" }, follow_ups: { type: "integer" } }, ["new_roles", "follow_ups"]),
    async ({ new_roles, follow_ups }) => {
      const env = Object.fromEntries(readFileSync(resolve(cfg.alert_env.replace(/^~(?=\/)/, homedir())), "utf8").split("\n").filter((l) => /^NTFY_\w+=/.test(l)).map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).trim().replace(/^["']|["']$/g, "")]));
      const r = await fetch(`${env.NTFY_URL}/${env.NTFY_TOPIC}`, { method: "POST", headers: { Title: "Job check" }, body: `${Math.trunc(Number(new_roles))} new roles, ${Math.trunc(Number(follow_ups))} follow-ups. Details in Cloudroom.` });
      return text(r.ok ? "Alert sent." : `Alert failed: ${r.status}`);
    });
  tool("job_thread", "Name this thread at the start of a run, or archive it at the end when there is nothing to report.", obj({ action: { type: "string", enum: ["name", "archive"] } }, ["action"]),
    async ({ action }) => {
      if (opened && action === "archive") await run("browser-harness", [], `ARGS = ${JSON.stringify('{"op":"close"}')}\n` + BROWSER).catch(() => "");
      const now = new Date().toLocaleString("en-GB", { month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit" });
      return text(await run("room-cli", action === "name" ? ["thread", "update", "--self", "--title", `Job check · ${now}`] : ["thread", "archive", "--self", "--json"]));
    });

  const allowed = new Set(["read", "job_feeds", "job_open", "job_page", "job_scroll", "job_click", "job_tasks", "job_add", "job_alert", "job_thread"]);
  const limit = () => pi.setActiveTools([...allowed]);
  pi.on("session_start", limit);
  pi.on("before_agent_start", limit);
  // The real lock: even if another tool becomes visible, it is refused here.
  pi.on("tool_call", (e: any) => {
    if (!allowed.has(e.toolName)) return { block: true, reason: `"${e.toolName}" is switched off for the job search. Use the job_ tools.` };
    if (e.toolName !== "read") return;
    let p = resolve(LOOP, String(e.input.path ?? "").replace(/^@/, "").replace(/^~(?=\/)/, homedir()));
    try { p = realpathSync(p); } catch { /* missing file: refused below unless listed */ }
    if (!readable.has(p)) return { block: true, reason: "This file is not on the job search's reading list." };
  });
}
