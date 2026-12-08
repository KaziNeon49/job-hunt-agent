"""Job Hunt Agent: reads your CV, finds remote jobs (any field) you can apply to,
scores the fit, and drafts a cover letter. Free: no paid AI API.

Run:  streamlit run app.py
"""
import time
from urllib.parse import quote_plus
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from agent import cv, letter, match, sources
from agent import deadline
from agent import roles as roles_mod

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Job Hunt Agent", page_icon="🎯", layout="wide")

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


st.title("🎯 Job Hunt Agent")
st.caption("Upload your CV → it works out which jobs suit you → finds every remote job you are allowed to "
           "apply for → scores the fit → drafts a cover letter from your own CV. Free, any field.")
st.caption("🔒 Your CV is read only while this page is open. It is not saved or sent anywhere.")

# ---------------- CV (main area, so it is easy on phones too) ----------------
up = st.file_uploader("📄 Upload your CV (PDF, DOCX or TXT)", type=["pdf", "docx", "txt"])
default = next((p for p in ROOT.glob("my_cv.*")), None)
if up:
    cv_bytes, cv_name = up.getvalue(), up.name
elif st.session_state.get("sample"):
    cv_bytes, cv_name = (ROOT / "agent" / "sample_cv.txt").read_bytes(), "sample_cv.txt"
    st.caption("Using a made-up sample CV. Upload yours above to see your own jobs.")
elif default:
    cv_bytes, cv_name = default.read_bytes(), default.name
    st.caption(f"Using saved CV: `{default.name}`")
else:
    cv_bytes = None

if not cv_bytes:
    st.button("▶ No CV handy? Try it with a sample CV", type="primary",
              on_click=lambda: st.session_state.update(sample=True))
    st.stop()

with st.expander("➕ Anything new that is not in your CV yet? (optional)"):
    extra = st.text_area("Write it like a CV line", placeholder="e.g. Built a sales dashboard (Power BI, SQL): "
                         "tracked monthly revenue for 3 branches.", height=90, label_visibility="collapsed")

profile = load_profile(cv_bytes, cv_name, extra)
suggested = roles_mod.suggest(profile)

# ---------------- sidebar: search settings ----------------
with st.sidebar:
    st.header("What to look for")
    st.caption("🤖 Picked from your CV. Add or remove titles as you like.")
    roles_text = st.text_area("Job titles to search (comma separated)", ", ".join(suggested), height=110,
                              key=f"roles_{hash((cv_name, len(cv_bytes), extra))}")
    st.caption("Any field works, e.g. " + EXAMPLES)
    roles = [r.strip().lower() for r in roles_text.replace("\n", ",").split(",") if r.strip()][:10]
    country = st.text_input("I live in (for 'can I apply?' check)", "Bangladesh")
    only_ok = st.checkbox("Only jobs open to my country", True)
    hide_senior = st.checkbox("Hide senior / 5+ years jobs", False)
    min_score = st.slider("Minimum match score", 0, 100, 0, 5)
    refresh = st.button("🔄 Fetch fresh jobs now")

st.success("🤖 From your CV, you suit these jobs: **" + ", ".join(roles or suggested) + "**. "
           "(Change the list in the left panel, or tap **>>** on a phone.)")

cv_key = hash((cv_name, len(cv_bytes), extra, tuple(roles), country))
if st.button("🔍 Check jobs for my CV", type="primary", use_container_width=True):
    st.session_state.checked = cv_key
if st.session_state.get("checked") != cv_key:
    st.info("Press **Check jobs for my CV** to see every remote job and Bangladeshi circular that matches you.")
    st.stop()

if "force" not in st.session_state:
    st.session_state.force = 0
if refresh:
    st.session_state.force = int(time.time())

tab_find, tab_bd, tab_paste, tab_cv = st.tabs(["🌍 Remote jobs", "🇧🇩 Bangladesh circulars",
                                               "📋 Check a circular + deadline", "📄 What I read in your CV"])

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
        d3.link_button("Open the circular ↗" if r["source"] == "pasted" else f"Open & apply on {r['source']} ↗", r["url"])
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
        k3.metric("Jobs you can apply to", len(view))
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

# ---------------- tab: Bangladesh circulars ----------------
with tab_bd:
    st.markdown("Bangladeshi job sites (bdjobs, LinkedIn, skill.jobs) don't allow other apps to copy their "
                "circulars, so instead here are **ready-made searches for the jobs that match your CV**. "
                "Open one, pick a circular, then paste it in **Check a circular + deadline** to get your match "
                "score, the deadline countdown and a cover letter.")
    for role in roles:
        q = quote_plus(role)
        st.markdown(
            f"**{role.upper() if len(role) <= 3 else role.title()}** &nbsp; "
            f"[LinkedIn ↗](https://www.linkedin.com/jobs/search/?keywords={q}&location=Bangladesh&sortBy=DD) · "
            f"[Google Jobs ↗](https://www.google.com/search?q={q}+job+circular+Bangladesh&ibp=htl;jobs) · "
            f"[skill.jobs ↗](https://skill.jobs/browse-jobs?search={q}) · "
            f"[bdjobs ↗](https://bdjobs.com/h/jobs)")
    st.caption("bdjobs opens its job list: type the job title in its search box. "
               "Government jobs: [alljobs.teletalk.com.bd](https://alljobs.teletalk.com.bd).")

# ---------------- tab: paste a circular ----------------
with tab_paste:
    st.write("Paste any circular (bdjobs, LinkedIn, Facebook, a company site, a newspaper) to check your fit, "
             "see the deadline, and get a cover letter. Checked circulars are kept in **My circulars** below.")
    c1, c2 = st.columns(2)
    t = c1.text_input("Job title", placeholder="Junior Data Analyst")
    comp = c2.text_input("Company", placeholder="ABC Ltd.")
    link = st.text_input("Link to the circular (optional)", placeholder="https://…")
    desc = st.text_area("Full circular text (include the deadline line)", height=220,
                        placeholder="Paste the full job post…")
    if st.button("Check my fit", type="primary") and desc.strip():
        st.session_state.pasted = {"source": "pasted", "title": t or "this role", "company": comp,
                                   "url": link.strip(), "description": desc, "locations": [], "seniority": "",
                                   "date": "", "salary": "", "deadline": deadline.find_deadline(desc)}
    if st.session_state.get("pasted"):
        p = st.session_state.pasted
        # score against the fetched jobs too, so wording similarity has something to compare with
        pool = [p] + (get_jobs(tuple(sorted(roles)), country, st.session_state.force)[0] if roles else [])
        r = next(x for x in match.score_jobs(profile, pool, country) if x["source"] == "pasted")
        d = p.get("deadline")
        n = deadline.days_left(d)
        msg = deadline.label(d)
        (st.error if n is not None and n < 0 else st.warning if n is not None and n <= 3
         else st.info)(msg + ("" if d else ". Check the circular for the last date."))
        saved = st.session_state.setdefault("saved", {})
        saved[(r["title"], r["company"])] = {"Deadline": d, "Days left": n, "Score": r["score"],
                                            "Job title": r["title"], "Company": r["company"], "Link": r["url"]}
        show_job(r, "paste")

    if st.session_state.get("saved"):
        st.divider()
        st.subheader("🗂️ My circulars (this visit)")
        rows = sorted(st.session_state.saved.values(),
                      key=lambda x: (x["Days left"] is None, x["Days left"] if x["Days left"] is not None else 0))
        sdf = pd.DataFrame(rows)
        st.dataframe(sdf, hide_index=True, use_container_width=True,
                     column_config={"Link": st.column_config.LinkColumn("Link", display_text="open ↗"),
                                    "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100,
                                                                             format="%d")})
        st.download_button("⬇️ Download my circulars (CSV)", sdf.to_csv(index=False).encode("utf-8-sig"),
                           f"my_circulars_{date.today()}.csv")
        st.caption("Not saved anywhere: download the CSV to keep this list.")
