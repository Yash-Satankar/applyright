#!/usr/bin/env python3
"""Tailor profile.json to a job config -> one-page highlighted ATS-safe PDF + verification report.
Usage: python3 build.py jobs/<job>.json
Facts (employers, titles, dates, metrics, education) come only from profile.json and are never edited.
A job config may only: pick keywords, reorder skills/bullets, choose projects, set headline/summary
(summary/headline words are checked against master vocabulary)."""
import json, re, sys, html, subprocess, os, tempfile, shutil, glob
from pypdf import PdfReader

# Personal files live in the user's working folder (APPLYRIGHT_HOME, else the current directory), never inside the installed skill.
HERE = os.path.abspath(os.environ.get("APPLYRIGHT_HOME") or os.getcwd())
PROFILE = os.path.join(HERE, "profile.json")
if not os.path.exists(PROFILE):
    sys.exit(f"profile.json not found in {HERE}. Run the onboarding step in SKILL.md from your working folder (or copy templates/profile.example.json there and fill it in).")
if len(sys.argv) < 2:
    sys.exit("usage: python3 scripts/build.py jobs/<company>.json")
master = json.load(open(PROFILE, encoding="utf-8"))
job = json.load(open(sys.argv[1], encoding="utf-8"))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)

ALIASES = {  # JD wording -> wording that exists in the master
    "node": "Node.js", "nodejs": "Node.js", "node.js": "Node.js",
    "express": "Express.js", "expressjs": "Express.js", "express.js": "Express.js",
    "rest": "REST APIs", "rest api": "REST APIs", "restful": "REST APIs", "restful apis": "REST APIs", "rest apis": "REST APIs",
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "psql": "PostgreSQL",
    "js": "JavaScript", "ts": "TypeScript", "llm": "LLM integration", "llms": "LLM integration",
    "rag": "RAG/vector retrieval", "agile": "Agile/Scrum", "scrum": "Agile/Scrum",
    "sql": "SQL/PLSQL", "websockets": "WebSockets/SSE", "sse": "WebSockets/SSE",
    "authentication": "JWT", "authorization": "RBAC",
}

ALIASES.update({k.lower(): v for k, v in master.get("aliases", {}).items()})

def strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)

master_text = "\n".join(strings(master))
def in_master(term): return re.search(r"(?<![\w])" + re.escape(term) + r"(?![\w])", master_text, re.I) is not None

# --- keywords: only terms truly in the master get highlighted; the rest are reported as gaps
matched, gaps = [], []
for kw in job.get("keywords", []):
    canon = ALIASES.get(kw.lower(), kw)
    if in_master(canon): matched.append(canon)
    elif in_master(kw): matched.append(kw)
    else: gaps.append(kw)
# also highlight the plain form of compound canon terms (e.g. "Agile/Scrum" -> Agile, Scrum)
terms = set(matched)
for t in list(matched):
    if "/" in t and not t.startswith("RAG"): terms.update(p.strip() for p in t.split("/") if len(p.strip()) > 2)
terms.update(k for k, v in ALIASES.items() if v in matched and in_master(k) and len(k) > 2 and k not in ("rest","sql","sse","node","express","js","ts"))
terms = sorted(terms, key=len, reverse=True)

def hl(text):
    s = html.escape(text, quote=False)
    if not terms: return s
    pat = "|".join(html.escape(t, quote=False).replace("\\", "\\\\") if False else re.escape(html.escape(t, quote=False)) for t in terms)
    def rep(m):
        w = m.group(0)
        return f"<mark>{w}</mark>"
    # short terms (<=3 chars, e.g. Go, RBAC handled by case) are matched case-sensitively
    short = [t for t in terms if len(t) <= 3]; long_ = [t for t in terms if len(t) > 3]
    for group, flags in ((long_, re.I), (short, 0)):
        if not group: continue
        p = "|".join(re.escape(html.escape(t, quote=False)) for t in group)
        s = re.sub(r"(?<![\w>])(?:" + p + r")(?![\w])(?![^<]*</mark>)", rep, s, flags=flags)
    return s

# --- assemble tailored content
headline = job.get("headline", master["headline"])
summary = job.get("summary", master["summary"])
skills = {k: v for k, v in master["skills"]}
order = job.get("skill_order", [k for k, _ in master["skills"]])
def skill_sort(items):  # matched skills first within a row
    return sorted(items, key=lambda s: 0 if any(s.lower() == t.lower() or t.lower() in s.lower() for t in terms) else 1) if job.get("skills_matched_first", True) else items
skill_rows = [(k, skill_sort(skills[k])) for k in order if k in skills]

exp = []
for e in master["experience"]:
    idx = job.get("bullet_order", {}).get(e["id"], list(range(len(e["bullets"]))))
    rw = job.get("bullet_rewrites", {}).get(e["id"], {})   # {"0": "reworded bullet"} keyed by master bullet index
    exp.append({**e, "bullets": [rw.get(str(i), e["bullets"][i]) for i in idx]})
proj_map = {p["id"]: p["text"] for p in master["projects"]}
proj_map.update(job.get("project_rewrites", {}))
proj_ids = job.get("projects", [p["id"] for p in master.get("projects", [])])
bad = [i for i in proj_ids if i not in proj_map]
if bad: sys.exit(f"unknown project ids in job config: {bad}; valid: {list(proj_map)}")

def page_html(fs):
    h = ["<html><head><meta charset='utf-8'><style>"
         "@page{size:A4;margin:0}"
         f"body{{font-family:'Liberation Sans',Arial,sans-serif;font-size:{fs}pt;line-height:1.28;color:#111;margin:0;padding:{0.42}in {0.55}in}}"
         "h1{font-size:19pt;margin:0;text-align:center;letter-spacing:.5px}"
         ".hl{text-align:center;font-weight:bold;font-size:%.1fpt;margin:1px 0}"%(fs+0.8)+
         ".ct{text-align:center;font-size:%.1fpt;margin:0}"%(fs-0.6)+
         "h2{font-size:%.1fpt;margin:7px 0 3px;border-bottom:1px solid #222;padding-bottom:1px;text-transform:uppercase}"%(fs+0.2)+
         ".row{display:flex;justify-content:space-between;font-weight:bold;margin-top:4px}"
         ".org{font-style:italic;margin:0 0 1px}"
         "ul{margin:1px 0 0 0;padding-left:15px}li{margin:0}"
         "mark{background:none;color:#000;font-weight:bold;padding:0}"
         "p{margin:0}.sk{margin:0}</style></head><body>"]
    h.append(f"<h1>{html.escape(master['name'])}</h1><div class='hl'>{html.escape(headline)}</div>")
    for c in master["contact"]: h.append(f"<p class='ct'>{html.escape(c)}</p>")
    h.append(f"<h2>Summary</h2><p>{hl(summary)}</p><h2>Skills</h2>")
    for k, items in skill_rows: h.append(f"<p class='sk'><b>{html.escape(k)}:</b> {hl(', '.join(items))}</p>")
    h.append("<h2>Experience</h2>")
    for e in exp:
        h.append(f"<div class='row'><span>{html.escape(e['title'])}</span><span>{e['dates']}</span></div><p class='org'>{html.escape(e['org'])}</p><ul>")
        h += [f"<li>{hl(b)}</li>" for b in e["bullets"]]; h.append("</ul>")
    if proj_ids:
        h.append("<h2>Projects</h2><ul>" + "".join(f"<li>{hl(proj_map[i])}</li>" for i in proj_ids) + "</ul>")
    if master.get("achievements"):
        h.append("<h2>Achievements</h2><ul>" + "".join(f"<li>{hl(a)}</li>" for a in master["achievements"]) + "</ul>")
    eds = master["education"] if isinstance(master["education"], list) else [master["education"]]
    h.append("<h2>Education</h2>")
    for ed in eds:
        h.append(f"<div class='row'><span><b>{html.escape(ed['degree'])}</b> — {html.escape(ed['school'])}</span><span style='font-weight:normal'>{html.escape(str(ed['year']))}</span></div>")
    h.append("</body></html>")
    return "".join(h)

def find_chrome():
    c = os.environ.get("CHROME_PATH")
    cands = [c] if c else []
    cands += [shutil.which(x) for x in ("google-chrome", "chrome", "chromium", "msedge")]
    cands += glob.glob(r"C:\\Program Files*\\Google\\Chrome\\Application\\chrome.exe") + glob.glob(r"C:\\Program Files*\\Microsoft\\Edge\\Application\\msedge.exe")
    for x in cands:
        if x and os.path.exists(x): return x
    sys.exit("Chrome/Edge not found: set CHROME_PATH")

def render(fs, pdf):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "r.html"); open(f, "w", encoding="utf-8").write(page_html(fs))
        subprocess.run([find_chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", "file:///" + f.replace(os.sep, "/").lstrip("/")], check=True, capture_output=True, timeout=90)
    return len(PdfReader(pdf).pages)

slug = re.sub(r"[^A-Za-z0-9]+", "_", job["company"]).strip("_")
person = re.sub(r"[^A-Za-z0-9]+", "_", master["name"].title()).strip("_")
pdf = os.path.join(HERE, "out", f"{person}_Resume_{slug}.pdf")
fs = 10.0
while render(fs, pdf) > 1 and fs > 8.6: fs = round(fs - 0.2, 1)
pages = len(PdfReader(pdf).pages)

# --- verification
text = "\n".join((p.extract_text() or "") for p in PdfReader(pdf).pages)  # pypdf = what a parser sees
tok = lambda s: set(re.findall(r"[A-Za-z0-9+#.\-/%~,]+", s.lower()))
vocab = tok(master_text)
def clean(w): return w.strip(".,/-")
rewrite_texts = [t for d in job.get("bullet_rewrites", {}).values() for t in d.values()] + list(job.get("project_rewrites", {}).values())
unknown = sorted({clean(w) for w in tok(headline + " " + summary + " " + " ".join(rewrite_texts))} - {clean(w) for w in vocab} - {""})
nums_master = set(re.findall(r"\d[\d,.+%]*", master_text))
nums_out = set(re.findall(r"\d[\d,.+%]*", text))
new_nums = sorted(nums_out - nums_master)
heads = ["SUMMARY", "SKILLS", "EXPERIENCE"] + (["PROJECTS"] if proj_ids else []) + (["ACHIEVEMENTS"] if master.get("achievements") else []) + ["EDUCATION"]
pos = [(m.start() if (m := re.search(r"^\s*" + h + r"\s*$", text, re.I | re.M)) else -1) for h in heads]
report = {
    "file": pdf, "pages": pages, "font_pt": fs,
    "keywords_matched": sorted(set(matched)), "keyword_gaps_not_claimed": gaps,
    "coverage": f"{len(matched)}/{len(matched)+len(gaps)}",
    "ats": {"sections_in_order": all(p >= 0 for p in pos) and pos == sorted(pos),
            "email_ok": master.get("contact_check", {}).get("email", "@") in text, "phone_ok": master.get("contact_check", {}).get("phone", "") in text,
            "extractable_chars": len(text), "single_column_text_flow": True},
    "rewrites_need_approval": bool(rewrite_texts) and not job.get("rewrites_approved", False),
    "fact_check": {"unknown_words_in_headline_or_summary": unknown, "numbers_not_in_master": new_nums},
}
report["PASS"] = pages == 1 and report["ats"]["sections_in_order"] and report["ats"]["email_ok"] and report["ats"]["phone_ok"] and not unknown and not new_nums and not report["rewrites_need_approval"]
json.dump(report, open(pdf.replace(".pdf", ".report.json"), "w"), indent=2)
print(json.dumps(report, indent=2))
