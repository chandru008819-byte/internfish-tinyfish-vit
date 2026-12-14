import os
import re
import json
from datetime import datetime, timezone
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from tinyfish import TinyFish, CompleteEvent

try:
    from tinyfish import StreamingUrlEvent
except ImportError:
    StreamingUrlEvent = None

load_dotenv()

ATS_DOMAINS = (
    "greenhouse.io",
    "lever.co",
    "workday.com",
    "myworkdayjobs.com",
    "smartrecruiters.com",
    "ashbyhq.com",
    "jobvite.com",
    "icims.com",
)

GENERIC_HOSTS = {"in", "www", "jobs", "careers", "apply", "boards", "hire"}


def get_client() -> TinyFish:
    return TinyFish(api_key=os.getenv("TINYFISH_API_KEY"))


def classify_source(url: str, target_companies: list[str]) -> str:
    domain = urlparse(url).netloc.lower()
    if any(ats in domain for ats in ATS_DOMAINS):
        return "Employer-linked ATS"
    for comp in target_companies:
        slug = re.sub(r"[^a-z0-9]", "", comp.lower())
        if slug and slug in domain:
            return "Official career site"
    return "Job platform"


def build_queries(profile: dict) -> list[str]:
    mode = profile["search_mode"]
    roles = profile.get("preferred_roles") or ["Software Engineering Intern"]
    primary_role = roles[0].strip()
    companies = [c.strip() for c in profile.get("target_companies", []) if c.strip()]

    queries = []
    if mode in ("My target companies", "Hybrid") and companies:
        for comp in companies[:3]:
            queries.append(
                f'"{comp}" intern (site:boards.greenhouse.io OR site:jobs.lever.co OR site:jobs.ashbyhq.com OR site:myworkdayjobs.com OR careers)'
            )

    if mode in ("Discover for me", "Hybrid"):
        queries.append(
            f'site:boards.greenhouse.io "{primary_role}" OR "Software Engineer Intern" 2026'
        )
        queries.append(
            f'site:jobs.lever.co "{primary_role}" OR "Intern" India OR Remote'
        )
        queries.append(
            f'site:jobs.ashbyhq.com "{primary_role}" OR "Intern"'
        )

    return queries[:5]


def discover_candidates(client: TinyFish, profile: dict) -> tuple[list[dict], list[dict]]:
    queries = build_queries(profile)
    candidates = []
    errors = []
    seen_urls = set()

    for q in queries:
        try:
            resp = client.search.query(q)
            results = getattr(resp, "results", []) or []
            for item in results[:5]:
                url = getattr(item, "url", "") or ""
                title = getattr(item, "title", "") or ""
                snippet = getattr(item, "snippet", "") or ""
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                candidates.append(
                    {
                        "url": url,
                        "search_title": title,
                        "snippet": snippet,
                        "source_type": classify_source(url, profile.get("target_companies", [])),
                        "domain": urlparse(url).netloc.lower(),
                    }
                )
        except Exception as e:
            errors.append({"stage": "Discovery", "query": q, "reason": str(e)})

    return candidates[:10], errors


def infer_company_name(url: str, search_title: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower().replace("www.", "")
    path_parts = [p for p in parsed.path.split("/") if p]

    # 1. Extract company slug from ATS URLs (e.g., boards.greenhouse.io/razorpay -> Razorpay)
    if any(ats in host for ats in ("greenhouse.io", "lever.co", "ashbyhq.com", "smartrecruiters.com")) and path_parts:
        slug = path_parts[0]
        if slug not in ("embed", "jobs", "apply", "v1"):
            return slug.replace("-", " ").title()

    # 2. Extract company from Workday (e.g., nvidia.wd5.myworkdayjobs.com -> Nvidia)
    if "myworkdayjobs.com" in host:
        first_label = host.split(".")[0]
        if first_label and first_label not in GENERIC_HOSTS:
            return first_label.replace("-", " ").title()

    # 3. Extract from "Role at Company" or "Role - Company" in search title
    at_match = re.search(r"\bat\s+([A-Z][A-Za-z0-9&. ]{1,30})(?:\s[\|\-–]|$)", search_title)
    if at_match:
        return at_match.group(1).strip()

    # 4. Clean domain fallback (skip country prefixes like in.indeed.com)
    parts = [p for p in host.split(".") if p not in GENERIC_HOSTS and len(p) > 2]
    if parts:
        return parts[0].replace("-", " ").title()

    return host


def extract_listing_details(
    client: TinyFish, candidate: dict, profile: dict, use_agent: bool = False
) -> dict:
    url = candidate["url"]
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    page_text = ""
    agent_data = {}
    streaming_url = None

    if use_agent:
        goal = (
            "Read this internship posting and return a JSON object with keys: "
            "company, role_title, location, work_mode, duration, stipend, eligibility, "
            "skills_required (list of strings), deadline, apply_url, is_open (boolean), is_internship (boolean). "
            "If a field is missing, set it to 'not stated'."
        )
        with client.agent.stream(url=url, goal=goal) as stream:
            for event in stream:
                if StreamingUrlEvent and isinstance(event, StreamingUrlEvent):
                    streaming_url = getattr(event, "streaming_url", None)
                elif getattr(event, "type", "") == "STREAMING_URL":
                    streaming_url = getattr(event, "streaming_url", None)
                elif isinstance(event, CompleteEvent) or getattr(event, "type", "") == "COMPLETE":
                    raw = getattr(event, "result_json", None) or getattr(event, "result", None)
                    if isinstance(raw, dict):
                        agent_data = raw
                    elif isinstance(raw, str):
                        try:
                            agent_data = json.loads(raw)
                        except Exception:
                            page_text = raw
    else:
        fetch_resp = client.fetch.get_contents(
            urls=[url],
            format="markdown",
            purpose="Extract internship title, company, skills, stipend, duration, eligibility, and application deadline",
            per_url_timeout_ms=25000,
        )
        if getattr(fetch_resp, "errors", None):
            err = fetch_resp.errors[0]
            raise RuntimeError(getattr(err, "error", "Fetch error"))
        if getattr(fetch_resp, "results", None):
            page = fetch_resp.results[0]
            page_text = getattr(page, "text", "") or ""

    if not agent_data and not page_text.strip():
        raise RuntimeError("Empty or blocked page content")

    combined = (
        f"{candidate['search_title']}\n{candidate['snippet']}\n{page_text[:4500]}"
    ).lower()
     # Reject root marketing homepages (e.g., razorpay.com/) that lack a career/job path or title
    parsed_check = urlparse(url)
    title_low = candidate["search_title"].lower()
    if not parsed_check.path.strip("/") and not any(w in title_low for w in ("intern", "career", "job", "hiring")):
        raise RuntimeError("Filtered out: root marketing homepage")
    # Reject clearly non-internship pages
    is_intern = agent_data.get("is_internship")
    if is_intern is None:
        is_intern = any(
            k in combined for k in ("intern", "internship", "trainee", "apprentice", "summer analyst")
        )
    if not is_intern:
        raise RuntimeError("Filtered out: not an internship listing")

    # Detect closed/expired indicators
    closed_markers = (
        "no longer accepting applications",
        "job has expired",
        "position has been filled",
        "applications are closed",
        "this job is no longer available",
    )
    is_closed = any(m in combined for m in closed_markers) or (agent_data.get("is_open") is False)

    # Extract skills matched against user skills + common tech keywords
    user_skills = [s.strip() for s in profile.get("skills", []) if s.strip()]
    common_vocab = [
        "Python", "Java", "C++", "JavaScript", "TypeScript", "React", "FastAPI",
        "Streamlit", "SQL", "Machine Learning", "Deep Learning", "PyTorch",
        "TensorFlow", "Docker", "Git", "AWS", "Linux", "IoT", "Embedded C",
        "REST API", "Data Structures", "Algorithms", "Pandas", "Node.js", "Go", "Rust"
    ]
    vocab = list(dict.fromkeys(user_skills + common_vocab))
    raw_skills = agent_data.get("skills_required")
    if isinstance(raw_skills, list) and raw_skills:
        extracted_skills = [str(s) for s in raw_skills]
    else:
        extracted_skills = [
            skill for skill in vocab if re.search(rf"\b{re.escape(skill.lower())}\b", combined)
        ]

    # Infer work mode
    work_mode = agent_data.get("work_mode") or "not stated"
    if work_mode == "not stated":
        if "remote" in combined:
            work_mode = "Remote"
        elif "hybrid" in combined:
            work_mode = "Hybrid"
        elif any(w in combined for w in ("on-site", "onsite", "in-office")):
            work_mode = "On-site"

    # Extract stipend if mentioned
    stipend = agent_data.get("stipend") or "not stated"
    if stipend == "not stated":
        m = re.search(
            r"(₹\s?[\d,]+(?:\s?-\s?₹?\s?[\d,]+)?\s*(?:/month|per month|pm)?|\$\s?[\d,]+(?:/hr|/month)?)",
            page_text,
            re.I,
        )
        if m:
            stipend = m.group(1).strip()

    # Extract duration if mentioned
    duration = agent_data.get("duration") or "not stated"
    if duration == "not stated":
        m = re.search(
            r"(\b\d+\s*(?:to|-)\s*\d+\s*months?\b|\b(?:2|3|4|6|8|12)\s*months?\b|\b\d+\s*weeks?\b)",
            page_text,
            re.I,
        )
        if m:
            duration = m.group(1).strip()

    # Extract deadline if mentioned
    deadline = agent_data.get("deadline") or "not stated"
    if deadline == "not stated":
        m = re.search(
            r"(?:deadline|apply by|last date)[:\s]+([A-Za-z0-9,\-\/ ]{6,25})",
            page_text,
            re.I,
        )
        if m:
            deadline = m.group(1).strip()
        elif "rolling" in combined:
            deadline = "rolling"

    # Extract eligibility snippet if mentioned
    eligibility = agent_data.get("eligibility") or "not stated"
    if eligibility == "not stated":
        m = re.search(
            r"([^\n.]*(?:2026|2027|2028|b\.tech|b\.e|undergraduate|final year|pre-final|pursuing)[^\n.]*)",
            page_text,
            re.I,
        )
        if m:
            eligibility = m.group(1).strip()[:180]

    company = agent_data.get("company")
    if not company or company == "not stated":
        company = infer_company_name(url, candidate["search_title"])

    raw_title = agent_data.get("role_title")
    if not raw_title or raw_title == "not stated":
        raw_title = candidate["search_title"]
    role_title = re.split(r"\s[\|\-–@]\s", raw_title)[0].strip()

    return {
        "search_mode": profile["search_mode"],
        "company": company,
        "role_title": role_title,
        "source_type": candidate["source_type"],
        "source_url": url,
        "location": agent_data.get("location") or profile.get("location") or "not stated",
        "work_mode": work_mode,
        "duration": duration,
        "stipend": stipend,
        "eligibility": eligibility,
        "skills_required": extracted_skills,
        "deadline": deadline,
        "apply_url": agent_data.get("apply_url") if agent_data.get("apply_url") not in (None, "not stated") else url,
        "preferred_source": url,
        "all_source_urls": [url],
        "retrieved_at": retrieved_at,
        "status": "Closed" if is_closed else "Open",
        "confidence": 0.9 if candidate["source_type"] != "Job platform" else 0.75,
        "streaming_url": streaming_url,
        "_raw_text": combined[:2000],
    }


def score_and_rank(records: list[dict], profile: dict) -> list[dict]:
    user_skills = [s.strip() for s in profile.get("skills", []) if s.strip()]
    user_skills_lower = {s.lower(): s for s in user_skills}
    preferred_roles = [r.strip().lower() for r in profile.get("preferred_roles", []) if r.strip()]
    pref_mode = (profile.get("work_mode") or "Any").lower()
    target_comps = [c.strip().lower() for c in profile.get("target_companies", []) if c.strip()]

    for rec in records:
        req_lower = {s.lower(): s for s in rec.get("skills_required", [])}
        matched = [
            orig
            for low, orig in user_skills_lower.items()
            if low in req_lower or low in rec["_raw_text"]
        ]
        missing = [orig for low, orig in req_lower.items() if low not in user_skills_lower]

        # 1. Skill score (up to 55 pts)
        if user_skills:
            skill_ratio = len(matched) / len(user_skills)
            skill_pts = round(skill_ratio * 55)
        else:
            skill_pts = 30

        # 2. Role alignment (up to 20 pts)
        title_low = rec["role_title"].lower()
        role_pts = 20 if any(r in title_low for r in preferred_roles) else 8

        # 3. Source authority & target company bonus (up to 15 pts)
        auth_pts = 15 if rec["source_type"] in ("Official career site", "Employer-linked ATS") else 7
        if any(tc in rec["company"].lower() or tc in rec["source_url"].lower() for tc in target_comps):
            auth_pts = min(15, auth_pts + 5)

        # 4. Work mode preference (up to 10 pts)
        if pref_mode == "any" or pref_mode == rec["work_mode"].lower():
            mode_pts = 10
        elif rec["work_mode"] == "not stated":
            mode_pts = 5
        else:
            mode_pts = 0

        total_score = min(100, skill_pts + role_pts + auth_pts + mode_pts)
        if rec["status"] == "Closed":
            total_score = max(0, total_score - 40)

        rec["matched_skills"] = matched
        rec["missing_skills"] = missing[:6]
        rec["match_score"] = total_score
        rec["match_rationale"] = (
            f"Matched {len(matched)}/{len(user_skills)} profile skills"
            + (f" ({', '.join(matched[:4])})" if matched else "")
            + f"; {rec['source_type']} source; status: {rec['status']}."
        )

    records.sort(key=lambda x: x["match_score"], reverse=True)
    return records


def deduplicate(records: list[dict]) -> list[dict]:
    merged = {}
    for rec in records:
        key = (
            re.sub(r"[^a-z0-9]", "", rec["company"].lower())[:12],
            re.sub(r"[^a-z0-9]", "", rec["role_title"].lower())[:20],
        )
        if key not in merged:
            merged[key] = rec
        else:
            existing = merged[key]
            for u in rec["all_source_urls"]:
                if u not in existing["all_source_urls"]:
                    existing["all_source_urls"].append(u)
            if rec["source_type"] != "Job platform" and existing["source_type"] == "Job platform":
                existing["preferred_source"] = rec["source_url"]
                existing["apply_url"] = rec["apply_url"]
                existing["source_type"] = rec["source_type"]
    return list(merged.values())


def verify_shortlist(client: TinyFish, records: list[dict], top_n: int = 3) -> list[dict]:
    """Re-open top shortlisted links to verify they are live and open."""
    shortlist = records[:top_n]
    urls = [r["apply_url"] for r in shortlist]
    if not urls:
        return records
    try:
        check = client.fetch.get_contents(urls=urls, format="markdown", per_url_timeout_ms=15000)
        ok_urls = {getattr(p, "url", "") for p in (getattr(check, "results", []) or [])}
        for rec in shortlist:
            if rec["apply_url"] in ok_urls:
                if rec["status"] != "Closed":
                    rec["status"] = "Open"
                rec["confidence"] = round(min(0.98, rec["confidence"] + 0.05), 2)
            else:
                rec["status"] = "Unverified"
                rec["confidence"] = 0.5
    except Exception:
        for rec in shortlist:
            rec["status"] = "Unverified"
    return records


def run_internship_pipeline(profile: dict, use_deep_agent: bool = False) -> dict:
    client = get_client()
    candidates, errors = discover_candidates(client, profile)

    extracted = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {
            pool.submit(
                extract_listing_details,
                client,
                cand,
                profile,
                use_agent=(use_deep_agent and idx < 2),
            ): cand
            for idx, cand in enumerate(candidates)
        }
        for fut in as_completed(futures):
            cand = futures[fut]
            try:
                rec = fut.result()
                extracted.append(rec)
            except Exception as e:
                errors.append({"stage": "Extraction", "url": cand["url"], "reason": str(e)})

    deduped = deduplicate(extracted)
    ranked = score_and_rank(deduped, profile)
    verified = verify_shortlist(client, ranked, top_n=3)

    for r in verified:
        r.pop("_raw_text", None)

    return {
        "results": verified,
        "errors": errors,
        "candidate_count": len(candidates),
    }