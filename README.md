# InternFish â€” Live Web Internship Discovery & Verification Agent

Built solo by **Chandru Velkumar** for **TinyFish Ã— GDG Build Day** at VIT Vellore (Bounty 1: Internship Finder).

## What Makes InternFish Different
- **Zero Static Datasets:** Discovers, extracts, and verifies live internship openings in real time using **TinySearch**, **TinyFetch**, and **TinyAgent**.
- **ATS-First Deduplication:** Automatically merges duplicate listings across job boards and promotes official career sites or employer-linked ATS boards (`Greenhouse`, `Lever`, `Ashby`, `Workday`).
- **Runtime Link Verification:** Re-opens shortlisted apply URLs before rendering to confirm live `Open`, `Closed`, or `Unverified` status with UTC timestamps.
- **Resume Parsing & Skill-Gap Analytics:** Extracts technical skills from uploaded `.pdf`, `.txt`, or `.md` resumes, ranks openings (`0â€“100`), charts top missing market skills, drafts tailored application notes, and exports `.csv`, `.json`, and `.ics` calendar deadlines.
- **Transparent Audit Trail:** Logs every blocked or non-internship URL and provides live `TinyAgent` cloud browser replay links.

## 7-Stage Pipeline Architecture
1. **Profile & Resume Input (`app.py`)**: Captures candidate skills, uploaded resume text, target roles, graduation year, and discovery mode (`Hybrid`, `Discover for me`, or `My target companies`).
2. **Multi-Source Discovery (`pipeline.py` -> `discover_candidates`)**: Queries `TinySearch` (`client.search.query`) across ATS domains and official company career pages.
3. **Structured Extraction (`pipeline.py` -> `extract_listing_details`)**: Uses `TinyFetch` (`client.fetch.get_contents`) for fast parallel extraction and `TinyAgent` (`client.agent.stream`) for deep browser extraction with live replay URLs.
4. **Normalisation & Filtering (`pipeline.py`)**: Filters out root marketing homepages and non-internship pages while marking missing fields explicitly as `not stated`.
5. **Authority Deduplication (`pipeline.py` -> `deduplicate`)**: Consolidates duplicate company/role entries and prioritizes official ATS links.
6. **Profile-Sensitive Scoring (`pipeline.py` -> `score_and_rank`)**: Scores roles (`0â€“100`) across skill overlap, role alignment, source authority, and work-mode fit.
7. **Shortlist Verification & Export (`verify_shortlist` + `app.py`)**: Re-fetches top apply links at runtime and renders interactive filters, analytics charts, audit logs, and CSV/JSON/`.ics` downloads.

## Local Setup & Run
``````powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt

