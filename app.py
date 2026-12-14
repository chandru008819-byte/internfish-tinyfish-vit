import io
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
import pandas as pd
import streamlit as st
from pipeline import run_internship_pipeline

st.set_page_config(
    page_title="InternFish — Live Web Internship Agent",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

SKILL_VOCAB = [
    "Python", "Java", "C++", "C", "JavaScript", "TypeScript", "React", "Next.js",
    "Node.js", "FastAPI", "Flask", "Django", "Streamlit", "SQL", "PostgreSQL",
    "MongoDB", "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow",
    "Scikit-learn", "Pandas", "NumPy", "Docker", "Kubernetes", "Git", "AWS",
    "GCP", "Linux", "IoT", "Embedded C", "Microcontroller", "Sensors",
    "REST API", "GraphQL", "Data Structures", "Algorithms", "Go", "Rust", "Flutter"
]


def extract_skills_from_resume(uploaded_file, fallback_text: str) -> tuple[list[str], str]:
    """Extract text and matching technical skills from an uploaded PDF/TXT/MD resume."""
    raw_text = fallback_text or ""
    if uploaded_file is not None:
        file_bytes = uploaded_file.read()
        name_low = uploaded_file.name.lower()
        if name_low.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(file_bytes))
                pdf_pages = [page.extract_text() or "" for page in reader.pages]
                raw_text = "\n".join(pdf_pages) + "\n" + raw_text
            except Exception:
                # Lightweight ASCII text fallback if pypdf is not installed
                ascii_chunks = re.findall(rb"[A-Za-z0-9\+\#\.\-\s]{4,}", file_bytes)
                raw_text = " ".join(c.decode("latin-1", errors="ignore") for c in ascii_chunks) + "\n" + raw_text
        else:
            raw_text = file_bytes.decode("utf-8", errors="ignore") + "\n" + raw_text

    found = []
    text_low = raw_text.lower()
    for skill in SKILL_VOCAB:
        if re.search(rf"\b{re.escape(skill.lower())}\b", text_low):
            found.append(skill)
    return found, raw_text.strip()


def build_application_pitch(role: dict, user_skills: list[str], degree: str, grad_year: str) -> str:
    """Create a tailored, compliant application note for the student to paste into the ATS form."""
    matched = role.get("matched_skills") or user_skills[:4]
    skills_phrase = ", ".join(matched[:5]) if matched else "software engineering and problem-solving"
    return (
        f"Hi {role['company']} Hiring Team,\n\n"
        f"I am a {degree} student (Class of {grad_year}) excited to apply for the {role['role_title']} position. "
        f"My hands-on experience in {skills_phrase} aligns directly with your team's requirements.\n\n"
        f"I have built end-to-end projects combining clean architecture, real-time data pipelines, and rapid prototyping, "
        f"and I would love the opportunity to contribute to {role['company']}'s engineering team.\n\n"
        f"Best regards,\n[Your Name] | [GitHub / Portfolio Link]"
    )


st.markdown(
    """<style>
.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2.5rem;
}

/* Styled Deep Slate & Teal Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0b1120 0%, #0f172a 65%, #112a2e 100%) !important;
    border-right: 1px solid rgba(45, 212, 191, 0.25) !important;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span {
    color: #f1f5f9 !important;
}
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea,
section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
    background-color: #1e293b !important;
    color: #ffffff !important;
    border: 1px solid #334155 !important;
}
section[data-testid="stSidebar"] section[data-testid="stFileUploaderDropzone"] {
    background-color: rgba(30, 41, 59, 0.85) !important;
    border: 1px dashed #2dd4bf !important;
}

.hero-box {
    background: linear-gradient(135deg, #090d16 0%, #111827 55%, #0d9488 100%) !important;
    border: 1px solid rgba(45, 212, 191, 0.45) !important;
    border-radius: 16px;
    padding: 1.75rem 2rem;
    margin-bottom: 1.4rem;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.28);
}
.hero-badge {
    display: inline-block;
    background: rgba(20, 184, 166, 0.24) !important;
    color: #5eead4 !important;
    border: 1px solid rgba(94, 234, 212, 0.5);
    padding: 0.24rem 0.75rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    margin-bottom: 0.7rem;
}
.hero-title-text {
    font-size: 2.15rem !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    margin: 0 0 0.45rem 0 !important;
    line-height: 1.18 !important;
    letter-spacing: -0.02em;
}
.hero-accent {
    color: #2dd4bf !important;
}
.hero-sub, .hero-sub * {
    color: #f1f5f9 !important;
    font-size: 1rem !important;
    margin: 0 !important;
    line-height: 1.5;
}
.hero-sub strong {
    color: #5eead4 !important;
    font-weight: 700 !important;
}
.kpi-card {
    background: #0f172a !important;
    border: 1px solid #1e293b !important;
    border-radius: 14px;
    padding: 1.05rem 1.25rem;
    text-align: left;
    box-shadow: 0 4px 14px rgba(0,0,0,0.16);
}
.kpi-label {
    color: #cbd5e1 !important;
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 0.3rem;
}
.kpi-value {
    color: #ffffff !important;
    font-size: 1.8rem;
    font-weight: 800;
}
.role-card {
    background: #0f172a !important;
    border: 1px solid #1e293b !important;
    border-left: 5px solid #14b8a6 !important;
    border-radius: 12px;
    padding: 1.2rem 1.45rem;
    margin-bottom: 0.75rem;
}
.role-card p, .role-card div, .role-card span {
    color: #f1f5f9 !important;
}
.role-card strong {
    color: #ffffff !important;
    font-weight: 700 !important;
}
.pill {
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    margin-right: 0.35rem;
    margin-bottom: 0.25rem;
}
.pill-score-high { background: rgba(16, 185, 129, 0.22); color: #34d399 !important; border: 1px solid rgba(52, 211, 153, 0.45); }
.pill-score-mid { background: rgba(245, 158, 11, 0.22); color: #fbbf24 !important; border: 1px solid rgba(251, 191, 36, 0.45); }
.pill-score-low { background: rgba(148, 163, 184, 0.22); color: #f1f5f9 !important; border: 1px solid rgba(148, 163, 184, 0.4); }
.pill-source { background: rgba(56, 189, 248, 0.2); color: #7dd3fc !important; border: 1px solid rgba(56, 189, 248, 0.45); }
.pill-skill-ok { background: rgba(34, 197, 94, 0.2); color: #86efac !important; }
.pill-skill-miss { background: rgba(244, 63, 94, 0.2); color: #fda4af !important; }
</style>""",
    unsafe_allow_html=True,
)

# Hero Banner
st.markdown(
    """<div class="hero-box">
<div class="hero-badge">TINYFISH × GDG BUILD DAY • LIVE WEB AGENT</div>
<div class="hero-title-text">Intern<span class="hero-accent">Fish</span> — Verified Internship Discovery</div>
<p class="hero-sub">
Autonomous multi-source discovery, ATS verification, skill-gap scoring, and live browser execution powered by
<strong>TinySearch</strong>, <strong>TinyFetch</strong> &amp; <strong>TinyAgent</strong>.
</p>
</div>""",
    unsafe_allow_html=True,
)

PRESETS = {
    "Custom Profile": {
        "skills": "Python, FastAPI, Streamlit, Machine Learning, SQL, Git",
        "roles": "Software Engineering Intern, AI Intern",
        "degree": "B.Tech IT / CSE",
        "grad_year": "2028",
        "location": "Bengaluru, India",
        "work_mode": "Any",
        "targets": "Razorpay, Zerodha, Postman",
    },
    "Demo A: AI & Python Builder (VIT 3rd Year)": {
        "skills": "Python, Machine Learning, PyTorch, FastAPI, Streamlit, Pandas, Git",
        "roles": "AI/ML Intern, Software Engineering Intern",
        "degree": "B.Tech Information Technology",
        "grad_year": "2028",
        "location": "Bengaluru, India",
        "work_mode": "Hybrid",
        "targets": "Sarvam AI, Razorpay, Postman",
    },
    "Demo B: Embedded & IoT Systems Engineer": {
        "skills": "C++, Embedded C, IoT, Linux, Python, Sensors, Microcontroller",
        "roles": "Embedded Systems Intern, Firmware Intern, Hardware Intern",
        "degree": "B.Tech Electronics / IT",
        "grad_year": "2028",
        "location": "Chennai, India",
        "work_mode": "On-site",
        "targets": "Qualcomm, Texas Instruments, Bosch",
    },
}


def build_ics_calendar(records: list[dict]) -> str:
    now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    default_date = (datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y%m%d")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//InternFish//TinyFish GDG Build Day//EN",
    ]
    for idx, r in enumerate(records, start=1):
        raw_dl = str(r.get("deadline", "not stated")).strip()
        date_str = default_date
        m = pd.to_datetime(raw_dl, errors="coerce")
        if pd.notna(m):
            date_str = m.strftime("%Y%m%d")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:internfish-{idx}-{now_stamp}@vit",
            f"DTSTAMP:{now_stamp}",
            f"DTSTART;VALUE=DATE:{date_str}",
            f"SUMMARY:Apply: {r['role_title']} @ {r['company']}",
            f"DESCRIPTION:Match Score {r['match_score']}/100 | Deadline: {raw_dl} | Link: {r['apply_url']}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)


with st.sidebar:
    st.markdown("### Candidate Profile")
    preset_choice = st.selectbox("Quick Demo Preset", list(PRESETS.keys()))
    preset = PRESETS[preset_choice]

    uploaded_resume = st.file_uploader(
        "Upload Resume (PDF / TXT / MD)",
        type=["pdf", "txt", "md"],
        help="Automatically extracts your skills and merges them into your search profile.",
    )

    search_mode = st.radio(
        "Discovery Strategy",
        ["Hybrid", "Discover for me", "My target companies"],
        index=0,
        help="Hybrid combines broad live ATS discovery with your target employers.",
    )

    skills_input = st.text_area("Technical Skills", value=preset["skills"], height=72)
    roles_input = st.text_input("Target Roles", value=preset["roles"])

    c1, c2 = st.columns(2)
    with c1:
        degree = st.text_input("Degree", value=preset["degree"])
    with c2:
        grad_year = st.text_input("Grad Year", value=preset["grad_year"])

    target_companies_input = st.text_input("Target Companies", value=preset["targets"])

    with st.expander("Preferences & Agent Controls", expanded=True):
        location = st.text_input("Preferred Location", value=preset["location"])
        work_mode = st.selectbox("Work Mode", ["Any", "Remote", "Hybrid", "On-site"], index=0)
        resume_text = st.text_area("Additional Resume Notes", placeholder="Optional projects or coursework...", height=55)
        use_deep_agent = st.checkbox(
            "Enable TinyAgent live browser on top 2 links",
            value=False,
            help="Streams a real cloud browser session (~20-40s) and captures a live replay URL.",
        )

    run_btn = st.button("Find & Verify Live Internships", type="primary", use_container_width=True)

if "last_output" not in st.session_state:
    st.session_state.last_output = None
if "run_history" not in st.session_state:
    st.session_state.run_history = []
if "active_skills" not in st.session_state:
    st.session_state.active_skills = []

if run_btn:
    skills_list = [s.strip() for s in skills_input.split(",") if s.strip()]
    resume_skills, _ = extract_skills_from_resume(uploaded_resume, resume_text)
    for sk in resume_skills:
        if sk.lower() not in {x.lower() for x in skills_list}:
            skills_list.append(sk)

    st.session_state.active_skills = skills_list

    profile = {
        "search_mode": search_mode,
        "skills": skills_list,
        "preferred_roles": [r.strip() for r in roles_input.split(",") if r.strip()],
        "degree": degree,
        "grad_year": grad_year,
        "target_companies": [c.strip() for c in target_companies_input.split(",") if c.strip()],
        "location": location,
        "work_mode": work_mode,
    }

    with st.status("Running 7-Stage TinyFish Live Web Pipeline...", expanded=True) as status:
        if resume_skills:
            st.write(f"**Resume Parsed:** Detected {len(resume_skills)} skills ({', '.join(resume_skills[:6])}).")
        st.write("**Stage 1–2:** Querying TinySearch across ATS boards & official career sites...")
        out = run_internship_pipeline(profile, use_deep_agent=use_deep_agent)
        st.write("**Stage 3–6:** Extracting fields, deduplicating & re-verifying shortlist links...")
        status.update(label="Live pipeline completed!", state="complete", expanded=False)

    st.session_state.last_output = out
    top_hit = out["results"][0] if out["results"] else None
    st.session_state.run_history.append({
        "Profile": f"{preset_choice}" + (" + Resume" if uploaded_resume else ""),
        "Mode": search_mode,
        "Verified Matches": len(out["results"]),
        "Top Role": f"{top_hit['role_title']} @ {top_hit['company']}" if top_hit else "None",
        "Top Score": top_hit["match_score"] if top_hit else 0,
        "Matched Skills": ", ".join(top_hit["matched_skills"]) if top_hit else "-",
    })

output = st.session_state.last_output

if output:
    results = output["results"]
    errors = output["errors"]
    ats_count = sum(1 for r in results if r["source_type"] != "Job platform")
    avg_score = round(sum(r["match_score"] for r in results) / len(results)) if results else 0

    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        f'<div class="kpi-card"><div class="kpi-label">URLs Discovered</div><div class="kpi-value">{output["candidate_count"]}</div></div>',
        unsafe_allow_html=True,
    )
    k2.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Verified Matches</div><div class="kpi-value" style="color:#34d399 !important;">{len(results)}</div></div>',
        unsafe_allow_html=True,
    )
    k3.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Official / ATS Sources</div><div class="kpi-value" style="color:#38bdf8 !important;">{ats_count}</div></div>',
        unsafe_allow_html=True,
    )
    k4.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Avg Match Score</div><div class="kpi-value" style="color:#fbbf24 !important;">{avg_score}/100</div></div>',
        unsafe_allow_html=True,
    )

    st.write("")

    live_streams = [r["streaming_url"] for r in results if r.get("streaming_url")]
    if live_streams:
        st.success(f"**TinyAgent Live Browser Session Recorded:** [Open Live Cloud Browser Replay]({live_streams[0]})")

    tab_matches, tab_insights, tab_audit = st.tabs([
        f"Ranked Matches ({len(results)})",
        "Skill-Gap & Source Analytics",
        f"Verification Audit & Profile History ({len(errors)} filtered)",
    ])

    with tab_matches:
        if results:
            f1, f2, f3 = st.columns([2, 2, 1])
            with f1:
                status_filter = st.multiselect(
                    "Listing Status",
                    ["Open", "Closed", "Unverified"],
                    default=["Open", "Unverified"],
                )
            with f2:
                source_filter = st.multiselect(
                    "Source Category",
                    ["Official career site", "Employer-linked ATS", "Job platform"],
                    default=["Official career site", "Employer-linked ATS", "Job platform"],
                )
            with f3:
                min_score = st.slider("Min Score", 0, 100, 0, step=5)

            filtered = [
                r for r in results
                if r["status"] in status_filter
                and r["source_type"] in source_filter
                and r["match_score"] >= min_score
            ]

            for idx, r in enumerate(filtered, start=1):
                sc = r["match_score"]
                score_cls = "pill-score-high" if sc >= 65 else ("pill-score-mid" if sc >= 40 else "pill-score-low")
                matched_pills = "".join(
                    f'<span class="pill pill-skill-ok">✓ {s}</span>' for s in r["matched_skills"]
                ) or '<span class="pill pill-score-low">Role & Domain Match</span>'
                missing_pills = "".join(
                    f'<span class="pill pill-skill-miss">+ {s}</span>' for s in r["missing_skills"][:5]
                )

                st.markdown(
                    f"""<div class="role-card">
<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
<div>
<span style="color:#cbd5e1 !important; font-weight:700; font-size:0.9rem;">#{idx}</span>
<span style="color:#ffffff !important; font-size:1.15rem; font-weight:700; margin-left:0.4rem;">{r['role_title']}</span>
<span style="color:#2dd4bf !important; font-size:1.05rem; font-weight:700;"> @ {r['company']}</span>
</div>
<div>
<span class="pill {score_cls}">Match: {sc}/100</span>
<span class="pill pill-source">{r['source_type']}</span>
<span class="pill pill-score-low">{r['status']}</span>
</div>
</div>
<div style="color:#f1f5f9 !important; font-size:0.88rem; margin-top:0.5rem;">
Location: <strong>{r['location']}</strong> &nbsp;•&nbsp;
Mode: <strong>{r['work_mode']}</strong> &nbsp;•&nbsp;
Stipend: <strong>{r['stipend']}</strong> &nbsp;•&nbsp;
Deadline: <strong>{r['deadline']}</strong>
</div>
<div style="color:#cbd5e1 !important; font-size:0.85rem; margin-top:0.35rem;">
{r['match_rationale']}
</div>
<div style="margin-top:0.6rem;">
{matched_pills} {missing_pills}
</div>
</div>""",
                    unsafe_allow_html=True,
                )

                b1, b2, b3 = st.columns([1.4, 2.6, 1.4])
                with b1:
                    st.link_button("Apply on Verified Source ↗", r["apply_url"], use_container_width=True)
                with b2:
                    st.caption(f"Eligibility: {r['eligibility']} | Retrieved: {r['retrieved_at']}")
                with b3:
                    if r.get("streaming_url"):
                        st.link_button("Watch Browser Replay", r["streaming_url"], use_container_width=True)

                with st.expander(f"Prepare Quick Application Note for {r['company']}"):
                    pitch = build_application_pitch(r, st.session_state.active_skills, degree, grad_year)
                    st.code(pitch, language="text")

            st.divider()
            df = pd.DataFrame(filtered)
            exp1, exp2, exp3 = st.columns(3)
            with exp1:
                st.download_button(
                    "Export CSV",
                    data=df.to_csv(index=False).encode("utf-8"),
                    file_name="internships_verified.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            with exp2:
                st.download_button(
                    "Export JSON",
                    data=json.dumps(filtered, indent=2).encode("utf-8"),
                    file_name="internships_verified.json",
                    mime="application/json",
                    use_container_width=True,
                )
            with exp3:
                st.download_button(
                    "Export Deadlines (.ics)",
                    data=build_ics_calendar(filtered).encode("utf-8"),
                    file_name="internship_deadlines.ics",
                    mime="text/calendar",
                    use_container_width=True,
                )
        else:
            st.warning("No matching internships passed verification. Try Hybrid mode or broader role keywords.")

    with tab_insights:
        if results:
            c_left, c_right = st.columns(2)
            with c_left:
                st.subheader("Top Missing Skills (Resume Gap)")
                all_missing = Counter(skill for r in results for skill in r.get("missing_skills", []))
                if all_missing:
                    gap_df = pd.DataFrame(all_missing.most_common(8), columns=["Skill", "Job Mentions"]).set_index("Skill")
                    st.bar_chart(gap_df, color="#14b8a6")
                else:
                    st.info("Your profile already covers the extracted skills for these postings!")
            with c_right:
                st.subheader("Discovery Source Breakdown")
                src_counts = Counter(r["source_type"] for r in results)
                src_df = pd.DataFrame(src_counts.items(), columns=["Source Category", "Count"]).set_index("Source Category")
                st.bar_chart(src_df, color="#38bdf8")

            st.subheader("Structured Comparison Table")
            table_cols = [
                "match_score", "company", "role_title", "status", "source_type",
                "location", "work_mode", "stipend", "deadline", "apply_url"
            ]
            st.dataframe(
                pd.DataFrame(results)[table_cols],
                use_container_width=True,
                column_config={
                    "match_score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d"),
                    "apply_url": st.column_config.LinkColumn("Apply Link"),
                },
            )

    with tab_audit:
        if len(st.session_state.run_history) > 0:
            st.subheader("Profile-Sensitive Ranking Log")
            st.caption("Demonstrates how changing student skills and target companies shifts discovered roles and scores.")
            st.dataframe(pd.DataFrame(st.session_state.run_history), use_container_width=True)

        st.subheader(f"Filtered / Inaccessible Source Log ({len(errors)})")
        if errors:
            st.json(errors)
        else:
            st.success("All candidate URLs responded cleanly.")
else:
    st.markdown(
        """<div class="role-card" style="border-left-color:#38bdf8 !important;">
<div style="color:#ffffff !important; font-size:1.12rem; font-weight:700; margin-bottom:0.4rem;">Ready to Search the Live Web</div>
<p style="color:#f1f5f9 !important; margin:0; font-size:0.95rem; line-height:1.5;">
Upload your resume or choose a student preset in the sidebar, then click
<strong style="color:#5eead4 !important;">Find &amp; Verify Live Internships</strong> to run live discovery, ATS extraction, and link verification.
</p>
</div>""",
        unsafe_allow_html=True,
    )