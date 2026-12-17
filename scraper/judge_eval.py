"""Score the LLM judge against postings that were read and labeled by hand.

  python scraper/judge_eval.py

Prints how often the judge agrees with the hand label on each of the three checks, and lists
every disagreement. Also reports how many of its quotes were really in the posting.
Needs GEMINI_API_KEY.
"""
import json, os, sys, time
import judge

CASES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "judge_cases.json")


def score(cases, llm=judge.call_gemini, pause=0.0):
    hits = {"project": 0, "entry": 0, "sponsor": 0}
    total = dict(hits)
    quotes = quotes_ok = 0
    misses = []
    for c in cases:
        v = judge.judge_job(c, llm)
        for k in hits:
            if v[k]["quote"]:
                quotes += 1
                quotes_ok += bool(v[k]["quote_ok"])
            want = c["expect"].get(k)
            if want is None:
                continue
            total[k] += 1
            if v[k]["pass"] == want:
                hits[k] += 1
            else:
                misses.append((c["company"], c["title"], k, want, v[k]["pass"], v[k]["note"]))
        if pause:
            time.sleep(pause)
    return hits, total, quotes_ok, quotes, misses


def main():
    if not os.environ.get("GEMINI_API_KEY"):
        print("judge_eval: GEMINI_API_KEY is not set")
        return 1
    cases = json.load(open(CASES))["cases"]
    hits, total, qok, q, misses = score(cases, pause=judge.PAUSE)
    print("Judge model: %s, prompt %s, %d postings" % (judge.MODEL, judge.VERSION, len(cases)))
    for k in hits:
        print("  %-8s %d of %d correct" % (k, hits[k], total[k]))
    print("  quotes found in the posting: %d of %d" % (qok, q))
    for co, ti, k, want, got, note in misses:
        print("  WRONG  %s / %s / %s: expected %s, judge said %s (%s)"
              % (co, ti, k, "pass" if want else "fail", "pass" if got else "fail", note))
    return 0


if __name__ == "__main__":
    sys.exit(main())
