"""LLM judge: reads each job posting and applies the three checks.

  1. project  - is the daily work the same KIND of work as the candidate's projects?
  2. entry    - is it really open to someone with no full-time experience in this kind of role?
  3. sponsor  - fails only if the posting requires US citizenship, a green card or a clearance.
                A posting that only says "no sponsorship" passes with a warning (OPT covers it).

The model must give a short word-for-word quote from the posting for each verdict.
A plain Python check (no LLM) then confirms each quote really is in the posting, so a
made-up reason is caught instead of trusted.

Two ways to run the judge:
  * Claude, from a scheduled task (no key needed):
      python scraper/judge.py --pending 40 todo.json     # postings that need a verdict
      ...Claude reads them and writes verdicts.json as {job id: verdict}...
      python scraper/judge.py --apply verdicts.json claude
  * Gemini, inside GitHub Actions, if a GEMINI_API_KEY secret is set.
With no arguments and no key it only re-attaches saved verdicts to jobs.json, so the hourly
scrape never loses them. Standard library only.
"""
import json, os, re, sys, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(HERE, "..", "docs", "data", "jobs.json")
CACHE = os.path.join(HERE, "judge_cache.json")
VERSION = "v2"                      # bump when the prompt or rules change: old verdicts are redone
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
MAX_NEW = int(os.environ.get("JUDGE_MAX_NEW", "60"))     # new postings judged per run
PAUSE = float(os.environ.get("JUDGE_PAUSE", "6.5"))      # seconds between calls (free tier limit)
H1B_PROOF = 10                      # this many approvals on record counts as proof of sponsorship

PROFILE = """CANDIDATE
- Finishing an M.S. in Business Analytics (December 2026). Bachelor of Commerce.
- Needs to work on OPT first and H-1B sponsorship later.
- Work experience: 2 years as a business support analyst doing client invoicing, receivables
  follow-ups and Excel reporting. No full-time experience as a data analyst or with AI.
- Projects (all personal or academic):
  * RAG AI agent over product documentation: hybrid search (pgvector + Postgres), a SQL tool,
    FastAPI, and evals for retrieval, faithfulness and correctness.
  * Forecasting capstone for a chip company: Random Forest, feature building, cut error 38%.
  * Snowflake to Databricks data pipeline in SQL with data quality checks.
  * ML trading assistant with gradient boosting and walk-forward testing.
  * Tableau retail sales dashboard; customer churn and segmentation models.
- Skills: SQL, Python, Pandas, Excel, Tableau, Snowflake, Databricks, classical ML, LLM APIs,
  RAG, evals. Builds with AI coding tools.
- Does NOT have: R, Power BI, VBA, JavaScript, deep learning, n8n, Zapier, production software
  engineering experience.
- Wants light-code or no-code roles: analyst work, or building/deploying/testing AI tools.
"""

RULES = """THE THREE CHECKS

1. project: PASS if the day-to-day work is the same KIND of work as the projects above
   (data analysis, reporting, dashboards, forecasting, data pipelines in SQL, or building,
   configuring, deploying or testing AI/LLM tools). It does not need to be an exact match.
   FAIL if it is mainly something else: production software engineering, sales or quota
   carrying, marketing, phone support or on-call support, pre-sales that owns deals,
   hardware, research science, or a field needing a licence.

2. entry: PASS only if someone with no full-time experience in this kind of role could
   realistically be hired: the posting says new grads, entry level, 0 to 1 or 0 to 2 years,
   or asks for no years at all and reads junior. FAIL if it requires 2 or more years, says
   "1+ years" of experience in the same kind of role as a requirement, or the title or duties
   are senior, lead or manager level. If the posting says "no degree required", FAIL.
   If it is an internship or a working-student job that requires current enrolment, FAIL.

3. sponsor: FAIL only if the posting requires US citizenship, a green card or permanent
   residency, or a security clearance, or if the job is located outside the United States
   (OPT only covers work in the US; quote the location). Those are real blockers. A posting that only says it
   will not sponsor a visa is NOT a fail, because the candidate can work on OPT: PASS it and
   set no_sponsorship to true. Set says_sponsors to true only if the posting itself says it
   will sponsor or consider sponsoring a work visa. If the posting says nothing, PASS with
   both flags false.

For every check give "quote": a short phrase copied word for word from the posting that your
verdict rests on (at most 25 words). If nothing in the posting speaks to the check, use "".
Give "note": one plain sentence, written to the candidate as "you".

Answer with JSON only, in exactly this shape:
{"project":{"pass":true,"note":"","quote":""},
 "entry":{"pass":true,"note":"","quote":""},
 "sponsor":{"pass":true,"says_sponsors":false,"no_sponsorship":false,"note":"","quote":""}}
"""


def build_prompt(job):
    return (PROFILE + "\n" + RULES + "\nJOB POSTING\nCompany: %s\nTitle: %s\nLocation: %s\n\n%s\n"
            % (job.get("company", ""), job.get("title", ""), job.get("location", ""),
               (job.get("jd") or "")[:8000]))


def call_gemini(prompt, key=None, model=None):
    """One request to the Gemini API. Returns the model's text."""
    key = key or os.environ["GEMINI_API_KEY"]
    url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % (model or MODEL)
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}).encode()
    last = None
    for attempt in range(4):
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.loads(r.read().decode())
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code in (429, 500, 502, 503):
                time.sleep(15 * (attempt + 1))
                continue
            raise RuntimeError(last)
        except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError) as e:
            last = type(e).__name__
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("Gemini call failed: %s" % last)


def _norm(s):
    s = (s or "").lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"[^a-z0-9+%$']+", " ", s).strip()


def quote_in_text(quote, text):
    """True if the quote really appears in the posting (ignoring case, spacing and punctuation)."""
    q = _norm(quote)
    return bool(q) and q in _norm(text)


def parse_verdict(raw):
    """Turn the model's reply into a dict, or raise ValueError if it is not usable."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        raise ValueError("no JSON in reply")
    v = json.loads(m.group(0))
    for k in ("project", "entry", "sponsor"):
        if not isinstance(v.get(k), dict) or not isinstance(v[k].get("pass"), bool):
            raise ValueError("missing verdict for " + k)
        v[k]["note"] = str(v[k].get("note") or "")[:300]
        v[k]["quote"] = str(v[k].get("quote") or "")[:300]
    return v


def finish(verdict, job):
    """Rules applied in plain Python after the model answers. No LLM involved."""
    # quotes may come from the title or location line as well as the posting text
    jd = "%s\n%s\n%s" % (job.get("title") or "", job.get("location") or "", job.get("jd") or "")
    out = {}
    for k in ("project", "entry", "sponsor"):
        c = verdict[k]
        q = c["quote"]
        out[k] = {"pass": c["pass"], "note": c["note"], "quote": q,
                  "quote_ok": quote_in_text(q, jd) if q else None}
    # A FAIL must rest on real words in the posting. If the quote is missing or made up,
    # do not trust the fail: mark it for a human to check instead.
    unverified = [k for k in out if out[k]["pass"] is False and out[k]["quote_ok"] is not True]
    h1b = job.get("h1b_approvals") or 0
    says = bool(verdict["sponsor"].get("says_sponsors")) and out["sponsor"]["quote_ok"] is True
    refuses = bool(verdict["sponsor"].get("no_sponsorship")) and out["sponsor"]["pass"]
    out["sponsor"]["no_sponsorship"] = refuses          # shown as a warning, not a blocker
    out["sponsor"]["confirmed"] = bool(out["sponsor"]["pass"] and not refuses and (says or h1b >= H1B_PROOF))
    out["all_pass"] = all(out[k]["pass"] for k in ("project", "entry", "sponsor"))
    out["needs_review"] = unverified
    out["model"] = MODEL
    out["v"] = VERSION
    return out


def judge_job(job, llm=call_gemini):
    return finish(parse_verdict(llm(build_prompt(job))), job)


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def attach(data, cache):
    """Copy saved verdicts onto the jobs. Returns the cache without postings that are gone."""
    live = set()
    for job in data["jobs"]:
        key = "%s:%s" % (job["id"], VERSION)
        live.add(key)
        if key in cache:
            job["judge"] = cache[key]
        else:
            job.pop("judge", None)
    return {k: v for k, v in cache.items() if k in live}


def save(data, cache):
    with open(CACHE, "w") as f:
        json.dump(cache, f, indent=0, ensure_ascii=False)
    with open(JOBS, "w") as f:
        json.dump(data, f, ensure_ascii=False)


def report(data, new=0, errors=0):
    judged = [j for j in data["jobs"] if "judge" in j]
    print("judge: %d new, %d of %d judged, %d pass all three, %d need review, %d errors"
          % (new, len(judged), len(data["jobs"]), sum(j["judge"]["all_pass"] for j in judged),
             sum(bool(j["judge"]["needs_review"]) for j in judged), errors))


def pending(data, cache, limit):
    """Postings with no verdict yet, newest first."""
    todo = [j for j in data["jobs"] if "%s:%s" % (j["id"], VERSION) not in cache and (j.get("jd") or "").strip()]
    todo.sort(key=lambda j: j.get("posted") or "", reverse=True)
    return todo[:limit]


def cmd_pending(limit, out):
    """Write the postings that still need a verdict, plus the rules, for an outside judge to read."""
    data, cache = load(JOBS, None), load(CACHE, {})
    todo = pending(data, cache, limit)
    with open(out, "w") as f:
        json.dump({"profile": PROFILE, "rules": RULES,
                   "postings": [{"id": j["id"], "company": j.get("company"), "title": j.get("title"),
                                 "location": j.get("location"), "jd": (j.get("jd") or "")[:8000]} for j in todo]},
                  f, indent=1, ensure_ascii=False)
    print("judge: wrote %d postings that need a verdict to %s" % (len(todo), out))
    return 0


def cmd_apply(path, model):
    """Take verdicts written by an outside judge ({job id: verdict}), verify every quote in
    plain Python, and save them. A verdict that is not well formed is skipped and reported."""
    global MODEL
    MODEL = model
    data, cache = load(JOBS, None), load(CACHE, {})
    by_id = {j["id"]: j for j in data["jobs"]}
    new = errors = 0
    for jid, raw in load(path, {}).items():
        job = by_id.get(jid)
        if not job:
            continue
        try:
            cache["%s:%s" % (jid, VERSION)] = finish(parse_verdict(json.dumps(raw)), job)
            new += 1
        except ValueError as e:
            errors += 1
            print("judge: bad verdict for %s: %s" % (jid, e))
    cache = attach(data, cache)
    save(data, cache)
    report(data, new, errors)
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--pending"]:
        return cmd_pending(int(argv[1]), argv[2])
    if argv[:1] == ["--apply"]:
        return cmd_apply(argv[1], argv[2] if len(argv) > 2 else "claude")
    data = load(JOBS, None)
    if not data:
        print("judge: no jobs.json")
        return 0
    cache = load(CACHE, {})
    new = errors = 0
    if not os.environ.get("GEMINI_API_KEY"):
        print("judge: GEMINI_API_KEY is not set, so no new postings are judged here; keeping saved verdicts")
    else:
        for job in pending(data, cache, MAX_NEW):
            try:
                cache["%s:%s" % (job["id"], VERSION)] = judge_job(job)
                new += 1
            except Exception as e:            # one bad reply must not stop the run
                errors += 1
                print("judge: failed on %s / %s: %s" % (job.get("company"), job.get("title"), e))
                if errors >= 5:
                    print("judge: too many failures, stopping early")
                    break
            time.sleep(PAUSE)
    cache = attach(data, cache)
    save(data, cache)
    report(data, new, errors)
    return 0


if __name__ == "__main__":
    sys.exit(main())
