"""Job Hunt Agent: reads your CV, finds remote jobs (any field) you can apply to,
scores the fit, and drafts a cover letter. Free: no paid AI API.

Run:  streamlit run app.py
"""
import time
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from agent import cv, letter, match, sources

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Job Hunt Agent", page_icon="🎯", layout="wide")

DEFAULT_ROLES = "data analyst, business analyst, data scientist, machine learning, business intelligence, junior data"
EXAMPLES = ("graphic designer, video editor, digital marketing, accountant, customer support, "
            "software engineer, content writer, virtual assistant, teacher, project manager")


@st.cache_data(show_spinner=False)
def load_profile(data: bytes, filename: str, extra: str):
    text = cv.read_text(data, filename)
    if extra.strip():
        text += "\nPROJECTS\n" + extra.strip()
    return cv.parse(text)


@st.cache_data(show_spinner=False, ttl=3600)
def get_jobs(queries: tuple, country: str, force_token: int):
    return sources.fetch_all(list(queries), force=force_token > 0, log=lambda *_: None, country=country)


# ---------------- sidebar: CV + search settings ----------------
with st.sidebar:
    st.header("1 · Your CV")
    up = st.file_uploader("Upload CV (PDF, DOCX or TXT)", type=["pdf", "docx", "txt"])
    default = next((p for p in ROOT.glob("my_cv.*")), None)
    use_sample = st.checkbox("No CV handy? Try with a sample CV", key="sample")
    if up:
        cv_bytes, cv_name = up.getvalue(), up.name
    elif use_sample:
        cv_bytes, cv_name = (ROOT / "agent" / "sample_cv.txt").read_bytes(), "sample_cv.txt"
        st.caption("Using a made-up sample CV.")
    elif default:
        cv_bytes, cv_name = default.read_bytes(), default.name
        st.caption(f"Using saved CV: `{default.name}`")
    else:
        cv_bytes = None
    extra = st.text_area("Anything new that is not in the CV yet? (optional)",
                         placeholder="e.g. Built a sales dashboard (Power BI, SQL): "
                                     "tracked monthly revenue for 3 branches.",
                         height=110)

    st.header("2 · What to look for")
    roles_text = st.text_area("Job titles to search (any field, comma separated)", DEFAULT_ROLES, height=90)
    st.caption("Any field works, e.g. " + EXAMPLES)
    roles = [r.strip().lower() for r in roles_text.replace("\n", ",").split(",") if r.strip()][:10]
    country = st.text_input("I live in (for 'can I apply?' check)", "Bangladesh")
    only_ok = st.checkbox("Only jobs open to my country", True)
    hide_senior = st.checkbox("Hide senior / 5+ years jobs", True)
    min_score = st.slider("Minimum match score", 0, 100, 45, 5)
    refresh = st.button("🔄 Fetch fresh jobs now")

st.title("🎯 Job Hunt Agent")
st.caption("Reads your CV → finds remote jobs (any field) you are allowed to apply for → scores the fit → "
           "drafts a cover letter from your own CV. Free: no paid AI.")
st.caption("🔒 Your CV is read only while this page is open. It is not saved or sent anywhere.")

if not cv_bytes:
    st.button("▶ Try it now with a sample CV", type="primary",
              on_click=lambda: st.session_state.update(sample=True))
    st.info("👈 Upload your CV in the left panel to start, or tick **Try with a sample CV**. "
            "On a phone, tap **>>** at the top-left to open the panel.")
    st.stop()

profile = load_profile(cv_bytes, cv_name, extra)

if "force" not in st.session_state:
    st.session_state.force = 0
if refresh:
    st.session_state.force = int(time.time())

tab_find, tab_paste, tab_cv = st.tabs(["🔎 Find jobs for me", "📋 Paste a job (bdjobs, LinkedIn…)", "📄 What I read in your CV"])

# ---------------- tab: CV ----------------
with tab_cv:
    st.subheader(profile.name)
    st.write(profile.headline)
    c1, c2 = st.columns(2)
    c1.markdown("**Skills found**  \n" + " ".join(f"`{s}`" for s in sorted(profile.skills)))
    if profile.learning:
        c1.markdown("**Marked as learning**  \n" + " ".join(f"`{s}`" for s in sorted(profile.learning)))
    c2.markdown("**Facts the cover letter can use** (only these, nothing invented)")
    for e in profile.evidence:
        c2.markdown(f"- {e}")

# ---------------- helpers ----------------
def show_job(r, key):
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Match score", f"{r['score']}/100")
    c2.metric("Skills covered", f"{r['skill_pct']}%")
    c3.metric("Wording similarity", f"{r['similarity']}%")
    c4.metric("Level fit", f"{round(100 * r['level_fit'])}%")
    st.markdown(f"🎚️ **Level:** {r['level_reason']}" + (f" · 💰 {r['salary']}" if r.get("salary") else ""))
    st.markdown("✅ **You have:** " + (" ".join(f"`{s}`" for s in r["matched"]) or "–"))
    if r["learning"]:
        st.markdown("📘 **You are learning:** " + " ".join(f"`{s}`" for s in r["learning"]))
    st.markdown("❌ **Missing from your CV:** " + (" ".join(f"`{s}`" for s in r["missing"]) or "nothing important 🎉"))
    if not r["eligible"]:
        st.warning(f"This job is limited to: {', '.join(r['locations'][:8])}")

    text = st.text_area("✉️ Cover letter draft (edit before sending)", letter.draft(profile, r),
                        height=420, key=f"letter_{key}")
    fn = f"Cover_Letter_{(r['company'] or 'company').replace(' ', '_')[:30]}"
    d1, d2, d3 = st.columns([1, 1, 2])
    d1.download_button("⬇️ Word (.docx)", letter.to_docx(text), f"{fn}.docx", key=f"docx_{key}",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    d2.download_button("⬇️ Text (.txt)", text.encode("utf-8"), f"{fn}.txt", key=f"txt_{key}")
    if r.get("url"):
        d3.link_button(f"Open & apply on {r['source']} ↗", r["url"])
    with st.expander("Full job description"):
        st.text(r["description"][:8000])


# ---------------- tab: find jobs ----------------
with tab_find:
    if not roles:
        st.info("Type at least one job title in the left panel.")
    else:
        with st.spinner("Fetching jobs from Himalayas, Jobicy, Remote OK and Remotive…"):
            jobs, ts = get_jobs(tuple(sorted(roles)), country, st.session_state.force)
        scored = match.score_jobs(profile, jobs, country)
        view = [r for r in scored if (r["eligible"] or not only_ok)
                and not (hide_senior and r["level_fit"] <= 0.25) and r["score"] >= min_score]

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Matching jobs found", len(scored))
        k2.metric(f"Open to {country}", sum(r["eligible"] for r in scored))
        k3.metric("Shown after filters", len(view))
        k4.metric("Strong matches (≥ 65)", sum(r["score"] >= 65 for r in view))
        st.caption(f"Jobs fetched {time.strftime('%d %b %Y, %H:%M', time.localtime(ts))} · "
                   f"refreshed at most every {sources.CACHE_HOURS} h · "
                   "sources: [Himalayas](https://himalayas.app) · [Jobicy](https://jobicy.com) · "
                   "[Remote OK](https://remoteok.com) · [Remotive](https://remotive.com)")

        gaps = match.skill_gaps([r for r in scored if r["eligible"]])
        if gaps:
            st.markdown("**📈 Learn next:** skills your best-fit jobs ask for that your CV lacks: " +
                        " · ".join(f"**{s}** ({n} jobs)" for s, n in gaps[:6]))

        if not view:
            st.info("No jobs pass the filters. Lower the minimum score or untick 'Hide senior'.")
        else:
            df = pd.DataFrame([{
                "Score": r["score"], "Job title": r["title"], "Company": r["company"],
                "Level": r["level_reason"], "Missing skills": ", ".join(r["missing"][:4]),
                "Salary": r["salary"], "Posted": r["date"], "Source": r["source"], "Link": r["url"],
            } for r in view])
            st.dataframe(df, hide_index=True, use_container_width=True, height=420,
                         column_config={
                             "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d"),
                             "Link": st.column_config.LinkColumn("Apply", display_text="open ↗"),
                         })
            st.download_button("⬇️ Download this list (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                               f"job_matches_{date.today()}.csv")

            st.divider()
            labels = [f"{r['score']} · {r['title']} — {r['company']}" for r in view]
            pick = st.selectbox("Pick a job to see the details and the cover letter", range(len(view)),
                                format_func=lambda i: labels[i])
            show_job(view[pick], f"find_{pick}")

# ---------------- tab: paste a job ----------------
with tab_paste:
    st.write("Found a job somewhere else (bdjobs, LinkedIn, a company site)? Paste it here.")
    c1, c2 = st.columns(2)
    t = c1.text_input("Job title", placeholder="Junior Data Analyst")
    comp = c2.text_input("Company", placeholder="ABC Ltd.")
    desc = st.text_area("Job description", height=220, placeholder="Paste the full job post…")
    if st.button("Check my fit", type="primary") and desc.strip():
        st.session_state.pasted = {"source": "pasted", "title": t or "this role", "company": comp, "url": "",
                                   "description": desc, "locations": [], "seniority": "", "date": "", "salary": ""}
    if st.session_state.get("pasted"):
        # score against the fetched jobs too, so wording similarity has something to compare with
        pool = [st.session_state.pasted] + (get_jobs(tuple(sorted(roles)), country, st.session_state.force)[0]
                                            if roles else [])
        r = next(x for x in match.score_jobs(profile, pool, country) if x["source"] == "pasted")
        show_job(r, "paste")
