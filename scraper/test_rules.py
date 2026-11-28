"""Regression tests: every job the candidate reported as wrongly shown/hidden. Runs before each scrape;
if any fails, the workflow stops and the site keeps the last good list."""
import pathlib, sys
src = (pathlib.Path(__file__).parent / "scrape.py").read_text()
ns = {"__name__": "rules_test", "__file__": str(pathlib.Path(__file__).parent / "scrape.py")}; exec(src, ns)
import sys as _s; _s.path.insert(0, str(pathlib.Path(__file__).parent)); from required_gaps import required_gaps as _RG
RG = lambda t, gaps: _RG(t, gaps, [], ns["TERM_RX"], ns["_section_is_preferred"])
Y, D, NS, TP, DOM, ENG, REL = ns["years_required"], ns["degree_problem"], ns["no_sponsorship"], ns["timing_problem"], ns["domain_problem"], ns["engineering_problem"], ns["relevant"]
CASES = [
 ("sponsor", "Applicants must be a U.S. citizen or national, (ii) U.S. lawful, permanent resident (aka green card holder), (iii) Refugee under 8 U.S.C. § 1157, or (iv) Asylee. This role requires access to ITAR controlled information.", True),
 ("sponsor", "We comply with export control laws. Candidates must be U.S. persons as defined by ITAR.", True),
 ("sponsor", "We sponsor H-1B visas for this role. Equal opportunity employer.", False),
 ("perm", "This notice is being posted in connection with the filing of an application for permanent labor certification.", True),
 ("perm", "Join our analytics team and build dashboards.", False),
 ("years", "stop work notifications, contract terminations, or cost impact studies. What you Bring: 8+ years of experience as a Program Financial Analyst", 8),
 ("years", "Minimum Qualifications: 2 Years – Experience in Supply Chain/Customer Service. Preferred Qualifications: 4 Years – Years of Experience in Supply Chain", 2),
 ("years", "Minimum Years of Work Experience: 2 Preferred Years of Work Experience: No additional years", 2),
 ("years", "Minimum Years of Work Experience: 0 Preferred Years of Work Experience: No additional", 0),
 ("years", "NVIDIA: More than 12 years of pertinent experience in business systems analysis", 12),
 ("years", "For more than 25 years we have led the industry. 1+ years in SQL.", 1),
 ("years", "Founded more than 30 years ago, we build software. Entry level role.", 0),
 ("years", "Work Experience: Typically less than 2 years with bachelor's or equivalent.", 1),
 ("years", "at least one-year of statistical programming experience in analytic work", 1),
 ("yany", "Preferred Qualifications: 3+ years of experience in SQL, Tableau preferred", 3),
 ("yany", "Bachelor's degree required. 2-5 years of finance experience preferred.", 5),
 ("title_ok", "Business Operations Associate", True),
 ("title_ok", "Revenue Operations Analyst", True),
 ("title_ok", "Sales Operations Analyst", True),
 ("title_ok", "Strategy & Operations Associate", True),
 ("title_ok", "Finance Rotational Program - 2027", True),
 ("title_ok", "Leadership Development Program, Operations", True),
 ("title_ok", "Associate Consultant", True),
 ("title_ok", "Strategy Associate", True),
 ("title_ok", "Finance Associate", True),
 ("title_ok", "Operations Associate", True),
 ("title_ok", "Associate, Strategy and Operations", True),
 ("title_ok", "Business Development Analyst", True),
 ("title_ok", "Senior Business Operations Manager", False),
 ("title_ok", "Sales Associate", False),
 ("title_ok", "Warehouse Operations Associate", False),
 ("title_ok", "Retail Store Operations Associate", False),
 ("title_ok", "Customer Service Operations Associate", False),
 ("title_ok", "Sales Representative", False),
 ("title_ok", "Operations Manager", False),
 ("title_ok", "Production Associate", False),
 ("title_ok", "AI Engineer, New Grad", True),
 ("title_ok", "Associate Generative AI Developer", True),
 ("title_ok", "Senior AI Engineer", False),
 ("title_ok", "AI Engineer", False),
 ("title_ok", "Forward Deployed Engineer - New Grad 2026", True),
 ("title_ok", "Staff LLM Engineer", False),
 ("years", "State Street: Strong experience (6 + years) in Product Analysis.", 6),
 ("years", "NVIDIA: for more than 25 years. What we need to see: * 8+ years in management consulting at a strategy firm.", 8),
 ("years", "Vercel: About you: 8+ years in Sales Strategy & Operations, Revenue Operations, or GTM Strategy at a high-growth company, with SQL preferred; able to", 8),
 ("years", "Centene: 2+ years of experience working with large databases, data verification.", 2),
 ("years", "2+ years required. 5+ years in consulting preferred.", 2),
 ("years", "Requirements: 2+ years of SQL. Preferred Qualifications: 5+ years in finance.", 2),
 ("years", "Unum: Master's is preferred 4 years of professional experience or equivalent relevant work experience preferred", None),
 ("years", "For over 100 years we have served clients. 1+ years in analytics.", 1),
 ("years", "Minimum of 5 years experience in FP&A.", 5),
 ("years", "At least five years of relevant experience.", 5),
 ("years", "Turn/River: Qualifications * 2-4 years of experience in SaaS FP&A or strategic finance.", 4),
 ("years", "1-3 years of experience in analytics.", 1),
 ("years", "2-3 years of SQL experience.", 2),
 ("years", "0-2 years of experience; new grads welcome.", 0),
 ("years", "Zoox: BA/BS degree, preferably in Finance, Economics, Accounting, Data Science, or a quantitative field 6+ years experience in FP&A, marketing finance 2+ years of direct experience building driver-based models", 6),
 ("years", "Jefferson: Experience - Required 2 years or of clinical/healthcare experience. Serves patients at 32 hospitals campuses.", 2),
 ("years", "2 years or more of experience in analytics.", 2),
 ("years", "Amazon: Even if you do not meet all of the preferred qualifications, apply. Basic qualifications: - 3+ years of analyzing and interpreting data with Redshift", 3),
 ("years", "U.S. Bank: Basic qualifications - bachelor's degree, and eight or more years of relevant experience", 8),
 ("years", "U.S. Bank: 4-5+ years of experience in SQL query development", 5),
 ("years", "Sony: 3 years’ experience working with relational databases", 3),
 ("years", "Medical College: Minimum required experience: 5 years in a healthcare finance or financial environment Preferred Education: Master's", 5),
 ("years", "Primient: Bachelor's degree in related field preferred 3- 5 years of relevant systems experience", 5),
 ("years", "Home Depot: Minimum Qualifications: must be eighteen years of age or older. Preferred Qualifications: 3+ years of experience in business intelligence", None),
 ("years", "KLA: Minimum of five (5) years of relevant experience with a Bachelor's degree, three (3) years of relevant experience with a Master's degree, or no (0) years of relevant experience with a Doctorate.", 3),
 ("years", "Bachelor's degree and 4+ years of experience, or Master's degree and 2+ years of experience.", 2),
 ("years", "AIG: What we are looking for * BS in Actuarial Science * +5 years of actuarial experience, A&H pricing experience preferred.", 5),
 ("years", "Ideally 3+ years in analytics. 1+ years of SQL required.", 1),
 ("senior", "Zoox: As a Senior Financial Analyst supporting Marketing and Commercial, you will partner with key stakeholders", True),
 ("senior", "As a Data Analyst, you will partner with senior leaders across Finance.", False),
 ("senior", "Build varied experience and grow toward future opportunities such as Senior Product Analyst or Product Manager.", False),
 ("senior", "Drive special projects as a lead analyst based on needs. Recognized as senior leadership partner.", False),
 ("senior", "New Balance: As a Senior Data Scientist, you will join our forecasting team", True),
 ("senior", "Everest: Position Summary The Senior Actuarial Analyst will support the Global Reserving team", True),
 ("senior", "Huron: The Data & Analytics Product Owner, Senior Associate supports agile development teams", True),
 ("senior", "TKO: Working closely with the Senior Financial Analyst, event P&L leads, you will", False),
 ("senior", "You will present to senior leadership and support the lead data scientist.", False),
 ("reqgap", ("F5: Responsibilities: connect our SharePoint, Salesforce, Snowflake systems. Qualifications: 2-3 years in data analytics. Experience working with CRM data such as Salesforce is a plus.", ["salesforce", "crm"]), []),
 ("reqgap", ("David AI: Requirements: SQL and Python. BONUS POINTS IF YOU HAVE - Hands-on experience building ETL pipelines (e.g., dbt, Airflow, Dagster).", ["dbt", "airflow"]), []),
 ("reqgap", ("Molina: Required qualifications: Experience with Microsoft Azure, Amazon Web Services (AWS), or Hadoop.", ["azure", "aws"]), []),
 ("reqgap", ("Requirements: 2+ years of experience building reports in Power BI.", ["power bi"]), ["power bi"]),
 ("reqgap", ("Qualifications: Proficiency with Salesforce reporting and dashboards required.", ["salesforce"]), ["salesforce"]),
 ("roleexp", "Amazon Music: - 1+ years of SQL experience - 2+ years of data/research scientist, statistician or quantitative analyst in an internet-based company experience - 1+ years of creating or contributing to mathematical textbooks, research papers, or educational content experience", True),
 ("roleexp", "Amazon OTS: - 3+ years of data querying languages experience - 3+ years of data scientist experience", True),
 ("roleexp", "Requirements: 2+ years of experience in data analysis, data science or a related field.", False),
 ("roleexp", "Preferred qualifications: 2+ years of data scientist experience.", False),
 ("roleexp", "You will partner with data scientists. Requirements: 1+ years of SQL or Python.", False),
 ("domain", "2-4 years of experience in technology investment banking or strategy consulting with software clients", True),
 ("domain", "Jerry: 1+ year of experience at a consulting firm, bank or tech company.", False),
 ("domain", "3+ years in management consulting or investment banking required.", True),
 ("domain", "2+ years of experience in analytics, consulting or a related analytical role.", False),
 ("domain", "Preferred qualifications: 2+ years in investment banking.", False),
 ("title_ok", "AI Research Resident (Algorithms Codesign)", False),
 ("title_ok", "AI/ML Researcher", False),
 ("title_ok", "Research Analyst - Oil & Chemicals", True),
 ("title_ok", "AI Analyst", True),
 ("title_ok", "Sr. Business Analyst - US Card", True),
 ("title_ok", "Senior Data Analyst - US Card", True),
 ("title_ok", "Senior Data Scientist", False),
 ("title_ok", "Sr. Business Analyst II", False),
 ("years", "Capital One: Basic Qualifications: At least 2 years of professional experience performing analysis. Preferred Qualifications: 2+ years of experience in business analysis 1+ years of experience in consulting", 2),
 ("title_ok", "Associate Actuary – A&H Pricing, North America", False),
 ("title_ok", "Economist, Customer Experience and Business Trends", False),
 ("title_ok", "Military SkillBridge – Social Impact Data & Insights Analyst", False),
 ("eng", "Normal Computing: Strong Python skills, plus some experience with a systems language (C++, Rust, or similar); validate ideas against our simulators and FPGA prototypes and against silicon", True),
 ("eng", "Data Analyst: SQL, Python, Tableau; build dashboards for leadership.", False),
 ("degree", "Flagship: REQUIRED QUALIFICATIONS PhD in biomedical engineering, physiology, or a related field, or an MD/PhD PREFERRED QUALIFICATIONS Published work", True),
 ("degree", "Requirements: Master's or PhD in Statistics, Computer Science or related field.", False),
 ("degree", "Requirements: Bachelor's degree. Preferred Qualifications: PhD in Economics.", False),
 ("degree", "Qualifications: PhD in a quantitative field or equivalent experience.", False),
 ("degree", "Requirements: Active CPA license required.", True),
 ("degree", "Preferred qualifications: active CPA license.", False),
 ("sponsor", "Centene: Must be authorized to work in the U.S. without the need for employment-based visa sponsorship now or in the future. Sponsorship and future sponsorship are not available for this opportunity, including H-1B, F-1, OPT, or CPT.", True),
 ("sponsor", "iHeartMedia: Benefits: Employer sponsored medical, dental and vision with a variety of coverage options. No relocation.", False),
 ("sponsor", "We consider all qualified applicants without regard to race, citizenship, immigration status or national origin.", False),
 ("sponsor", "You may opt out of marketing emails at any time; we do not share data.", False),
 ("timing", "Equifax: * Availability for full-time employment on June 7, 2027 (Spring 2027 graduation dates)", True),
 ("timing", "Candidates graduating in December 2026 are encouraged to apply.", False),
 ("timing", "We sponsor visas. Start date: February 2027. Open to students graduating between December 2026 and May 2027.", False),
]
GEO = [("Dubai, United Arab Emirates", "AE"), ("Abu Dhabi, UAE", "AE"), ("San Diego, CA", "US"), ("Remote - United States", "US"),
       ("London, United Kingdom", None), ("Bengaluru, India", None), ("Dubai", "AE"), ("New York, NY", "US"), ("Toronto, Canada", None)]
for loc, want in GEO:
    got = "AE" if ns["uae"](loc) else "US" if ns["us"](loc) else None
    assert got == want, f"geo FAIL {loc!r}: expected {want} got {got}"
assert ns["job"]("X", "Data Analyst", "http://x/1", "2026-11-20", "Dubai, UAE", "SQL and Excel.", "t")["region"] == "AE"
assert ns["job"]("X", "Data Analyst", "http://x/2", "2026-11-20", "Austin, TX", "SQL and Excel.", "t")["region"] == "US"
assert __import__("re").search(ns["UAE_NATIONALS"], "This position is open to UAE Nationals only.", 2)
assert not __import__("re").search(ns["UAE_NATIONALS"], "Join our Dubai analytics team. Visa and relocation provided.", 2)
print("geo tests passed:", len(GEO) + 4)
_re = __import__("re")
assert ns["maxage"]("Dubai, United Arab Emirates") == ns["MAX_AGE_AE"] and ns["maxage"]("New York, NY") == ns["MAX_AGE"]
assert _re.search(ns["UAE_NATIONALS_TITLE"], "Sales Operations Analyst - UAE National", 2) and _re.search(ns["UAE_NATIONALS_TITLE"], "Associate Data Scientist (Emirati National)", 2)
assert not _re.search(ns["UAE_NATIONALS_TITLE"], "Data Analyst, UAE", 2)
assert ns["perm_posting"]("Must have a Bachelor's Degree or foreign equivalent degree in Data Science and two (2) years of related work experience. Salary: $124,000. 40 hrs/week 100% Telecommuting permitted. Multiple Positions Available. #LI-DNI")
assert not ns["perm_posting"]("Bachelor's degree or equivalent experience. 2+ years of experience with SQL. Remote work is permitted. We sponsor visas.")
for _t, _w in [("Prompt Engineer", True), ("Associate Product Manager, AI", True), ("Conversation Designer", True), ("Automation Specialist", True), ("Senior Prompt Engineer", False), ("QA Automation Specialist", False), ("Product Manager", False)]:
    assert bool(ns["relevant"](_t)) == _w, f"nocode-ai title FAIL {_t}"
assert ns["no_sponsorship"]("Right to Work Requirements: This role is limited to persons with indefinite right to work in the United States.")
assert not ns["no_sponsorship"]("You must have the right to work in the United States. We sponsor visas.")
fails = 0
for kind, text, want in CASES:
    got = {"years": lambda t: Y(t), "perm": lambda t: ns["perm_posting"](t), "yany": lambda t: Y(t, True), "degree": lambda t: bool(D(t)), "sponsor": lambda t: bool(NS(t)), "timing": lambda t: bool(TP(t)), "domain": lambda t: bool(DOM(t)), "eng": lambda t: bool(ENG(t)), "title_ok": lambda t: bool(REL(t)), "roleexp": lambda t: bool(ns["role_experience_problem"](t)), "reqgap": lambda t: RG(t[0], t[1]), "senior": lambda t: bool(ns["senior_in_jd"]("Financial Analyst", t))}[kind](text)
    ok = got == want; fails += not ok
    print(("PASS " if ok else "FAIL ") + f"{kind:7} expected {want!s:5} got {got!s:5} | {str(text)[:80]}")
print(f"{len(CASES) - fails}/{len(CASES)} rule tests passed")
sys.exit(1 if fails else 0)
