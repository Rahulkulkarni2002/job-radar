"""Offline tests for the judge. No network and no API key: the model is replaced by a fake."""
import json, os, tempfile
import judge, judge_eval

JOB = {"id": "x1", "company": "Acme", "title": "Analyst", "location": "Remote", "h1b_approvals": 0,
       "jd": "We’re hiring an analyst. New grads welcome.  Requires 3+ years of SQL. "
             "We do not sponsor visas. Build dashboards in Tableau."}


def fake(reply):
    return lambda prompt: reply if isinstance(reply, str) else json.dumps(reply)


def v(p=True, e=True, s=True, pq="Build dashboards in Tableau", eq="New grads welcome", sq="", says=False, nos=False):
    return {"project": {"pass": p, "note": "n", "quote": pq}, "entry": {"pass": e, "note": "n", "quote": eq},
            "sponsor": {"pass": s, "says_sponsors": says, "no_sponsorship": nos, "note": "n", "quote": sq}}


def run():
    # quotes are matched ignoring case, spacing, punctuation and curly quotes
    assert judge.quote_in_text("we're hiring an ANALYST", JOB["jd"])
    assert judge.quote_in_text("New grads welcome. Requires 3+ years", JOB["jd"])
    assert not judge.quote_in_text("5+ years of SQL", JOB["jd"])
    assert not judge.quote_in_text("", JOB["jd"])

    r = judge.judge_job(JOB, fake(v()))
    assert r["all_pass"] and r["needs_review"] == [] and r["project"]["quote_ok"] is True
    assert r["sponsor"]["confirmed"] is False            # nothing proves sponsorship

    # a fail backed by a real quote is trusted
    r = judge.judge_job(JOB, fake(v(s=False, sq="We do not sponsor visas")))
    assert not r["all_pass"] and r["needs_review"] == [] and r["sponsor"]["confirmed"] is False

    # a fail backed by a made-up quote is flagged for a human
    r = judge.judge_job(JOB, fake(v(e=False, eq="Requires 8+ years of experience")))
    assert r["entry"]["quote_ok"] is False and r["needs_review"] == ["entry"]
    # a fail with no quote at all is flagged too
    r = judge.judge_job(JOB, fake(v(p=False, pq="")))
    assert r["needs_review"] == ["project"]

    # sponsorship proof: 10+ H-1B approvals on record, or the posting says so with a real quote
    r = judge.judge_job(dict(JOB, h1b_approvals=10), fake(v()))
    assert r["sponsor"]["confirmed"] is True
    r = judge.judge_job(dict(JOB, h1b_approvals=9), fake(v()))
    assert r["sponsor"]["confirmed"] is False
    r = judge.judge_job(JOB, fake(v(says=True, sq="Build dashboards in Tableau")))
    assert r["sponsor"]["confirmed"] is True
    r = judge.judge_job(JOB, fake(v(says=True, sq="We will sponsor your H-1B")))   # invented quote
    assert r["sponsor"]["confirmed"] is False
    r = judge.judge_job(dict(JOB, h1b_approvals=50), fake(v(s=False, sq="We do not sponsor visas")))
    assert r["sponsor"]["confirmed"] is False            # a blocker beats the record

    # "no sponsorship" is a warning, not a blocker: it passes, is flagged, and is never "confirmed"
    r = judge.judge_job(dict(JOB, h1b_approvals=50), fake(v(nos=True, sq="We do not sponsor visas")))
    assert r["all_pass"] and r["sponsor"]["no_sponsorship"] is True and r["sponsor"]["confirmed"] is False
    assert judge.judge_job(JOB, fake(v()))["sponsor"]["no_sponsorship"] is False
    assert "US citizenship" in judge.RULES and "NOT a fail" in judge.RULES

    # a job outside the US is a blocker, and the location line can be the quoted proof
    r = judge.judge_job(dict(JOB, location="Darmstadt, DE"), fake(v(s=False, sq="Darmstadt, DE")))
    assert not r["all_pass"] and r["sponsor"]["quote_ok"] is True and r["needs_review"] == []
    assert "outside the United States" in judge.RULES and "current enrolment" in judge.RULES

    # replies wrapped in text or code fences still parse; broken replies raise
    assert judge.parse_verdict("```json\n" + json.dumps(v()) + "\n```")["entry"]["pass"] is True
    for bad in ("sorry", "{}", json.dumps({"project": {"pass": "yes"}})):
        try:
            judge.parse_verdict(bad)
            raise AssertionError("accepted a bad reply: " + bad)
        except ValueError:
            pass

    # the prompt carries the posting and the rules, and no contact details
    p = judge.build_prompt(JOB)
    assert "Requires 3+ years of SQL" in p and "THE THREE CHECKS" in p and "@" not in p

    # the scoring script counts agreement and lists disagreements
    cases = [dict(JOB, expect={"project": True, "entry": False, "sponsor": None}, why="")]
    hits, total, qok, q, misses = judge_eval.score(cases, fake(v()))
    assert hits == {"project": 1, "entry": 0, "sponsor": 0} and total == {"project": 1, "entry": 1, "sponsor": 0}
    assert len(misses) == 1 and misses[0][2] == "entry" and (qok, q) == (2, 2)

    # the hand-labeled cases file is well formed
    cases = json.load(open(judge_eval.CASES))["cases"]
    assert len(cases) >= 10 and all(c["jd"] and set(c["expect"]) == {"project", "entry", "sponsor"} for c in cases)

    # full run with a key: writes verdicts and reuses the cache
    d = tempfile.mkdtemp()
    judge.JOBS, judge.CACHE, judge.PAUSE = os.path.join(d, "jobs.json"), os.path.join(d, "cache.json"), 0
    json.dump({"jobs": [JOB, dict(JOB, id="x2", jd="")]}, open(judge.JOBS, "w"))
    os.environ.pop("GEMINI_API_KEY", None)
    assert judge.main([]) == 0 and "judge" not in json.load(open(judge.JOBS))["jobs"][0]
    os.environ["GEMINI_API_KEY"] = "test"
    calls = []
    real = judge.call_gemini
    judge.judge_job.__defaults__ = (lambda prompt: calls.append(1) or json.dumps(v()),)
    try:
        assert judge.main([]) == 0 and judge.main([]) == 0
    finally:
        judge.judge_job.__defaults__ = (real,)
        os.environ.pop("GEMINI_API_KEY", None)
    jobs = json.load(open(judge.JOBS))["jobs"]
    assert jobs[0]["judge"]["all_pass"] and "judge" not in jobs[1]      # empty posting is not judged
    assert len(calls) == 1, calls                                         # second run used the cache

    # the hourly scrape rewrites jobs.json without verdicts; a run with no key puts them back
    json.dump({"jobs": [JOB, dict(JOB, id="x3")]}, open(judge.JOBS, "w"))
    assert judge.main([]) == 0
    jobs = json.load(open(judge.JOBS))["jobs"]
    assert jobs[0]["judge"]["all_pass"] and "judge" not in jobs[1]

    # outside judge (Claude): --pending lists what is left, --apply verifies quotes and saves
    todo = os.path.join(d, "todo.json")
    assert judge.main(["--pending", "10", todo]) == 0
    t = json.load(open(todo))
    assert [p["id"] for p in t["postings"]] == ["x3"] and "THE THREE CHECKS" in t["rules"] and t["profile"]
    vfile = os.path.join(d, "verdicts.json")
    json.dump({"x3": v(e=False, eq="Requires 9 years"), "gone": v(), "x1": {"project": "broken"}}, open(vfile, "w"))
    assert judge.main(["--apply", vfile, "claude-test"]) == 0
    jobs = {j["id"]: j for j in json.load(open(judge.JOBS))["jobs"]}
    assert jobs["x3"]["judge"]["needs_review"] == ["entry"] and jobs["x3"]["judge"]["model"] == "claude-test"
    assert jobs["x1"]["judge"]["all_pass"]                                # a broken verdict did not overwrite a good one
    assert judge.main(["--pending", "10", todo]) == 0 and json.load(open(todo))["postings"] == []
    print("judge tests passed")


if __name__ == "__main__":
    run()
