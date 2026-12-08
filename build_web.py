"""Build the static web version (runs in the visitor's browser with stlite).

    python build_web.py      -> web/ folder, ready for Netlify (or any static host)

The Python app runs in the browser via Pyodide; web/_redirects makes Netlify
proxy the job APIs so the browser is allowed to call them.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
STLITE = "1.13.0"
REQUIREMENTS = ["pandas", "scikit-learn", "requests", "pypdf", "python-docx"]

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no" />
<title>Job Hunt Agent: CV → matching Data/AI jobs + cover letters</title>
<meta name="description" content="Free tool: upload your CV, find remote Data/AI jobs you can apply for, see your match score and missing skills, and get a cover letter draft." />
<link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🎯</text></svg>" />
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@stlite/browser@{v}/build/stlite.css" />
<style>
  #boot {{ font-family: system-ui, sans-serif; max-width: 560px; margin: 18vh auto; text-align: center; color: #333; }}
  #boot h1 {{ font-size: 30px; margin-bottom: 6px; }}
  #boot p {{ color: #666; line-height: 1.5; }}
</style>
</head>
<body>
<div id="boot"><h1>🎯 Job Hunt Agent</h1>
<p>Loading… The first visit takes 20–40 seconds because the whole app runs inside your browser.<br>
Your CV never leaves your computer.</p></div>
<div id="root"></div>
<script type="module">
import {{ mount }} from "https://cdn.jsdelivr.net/npm/@stlite/browser@{v}/build/stlite.js";
document.getElementById("boot").style.display = "block";
const ctl = mount({{
  requirements: {req},
  entrypoint: "app.py",
  files: {files},
}}, document.getElementById("root"));
const obs = new MutationObserver(() => {{
  if (document.querySelector("#root [data-testid=stApp]")) {{ document.getElementById("boot").remove(); obs.disconnect(); }}
}});
obs.observe(document.getElementById("root"), {{ childList: true, subtree: true }});
</script>
</body>
</html>
"""

REDIRECTS = """/proxy/himalayas/*  https://himalayas.app/:splat  200
/proxy/jobicy/*     https://jobicy.com/:splat     200
/proxy/remoteok/*   https://remoteok.com/:splat   200
/proxy/remotive/*   https://remotive.com/:splat   200
"""


def main():
    if WEB.exists():
        shutil.rmtree(WEB)
    (WEB / "agent").mkdir(parents=True)
    names = ["app.py"] + [f"agent/{p.name}" for p in sorted((ROOT / "agent").glob("*.py"))] + ["agent/sample_cv.txt"]
    for n in names:
        shutil.copy(ROOT / n, WEB / n)
    files = {n: {"url": f"./{n}"} for n in names}
    (WEB / "index.html").write_text(
        PAGE.format(v=STLITE, req=json.dumps(REQUIREMENTS), files=json.dumps(files, indent=4)), encoding="utf-8")
    (WEB / "_redirects").write_text(REDIRECTS, encoding="utf-8")
    print(f"Built {WEB} with {len(names)} Python files")


if __name__ == "__main__":
    main()
