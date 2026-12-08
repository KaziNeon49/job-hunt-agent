// Matching engine: skills, CV parsing, role suggestions, scoring, deadlines.
// A JavaScript port of agent/*.py so the website needs no server and no Python.
import { SKILLS, SOFT as SOFT_LIST, ROLES } from "./data.js";

export const SOFT = new Set(SOFT_LIST);
const SKILL_RX = Object.fromEntries(
  Object.entries(SKILLS).map(([k, a]) => [k, new RegExp(a.map((x) => `(?:${x})`).join("|"), "i")])
);
const SKILL_RX_G = Object.fromEntries(
  Object.entries(SKILLS).map(([k, a]) => [k, new RegExp(a.map((x) => `(?:${x})`).join("|"), "gi")])
);

export function findSkills(text = "") {
  const out = new Set();
  for (const [k, rx] of Object.entries(SKILL_RX)) if (rx.test(text)) out.add(k);
  return out;
}

const inter = (a, b) => new Set([...a].filter((x) => b.has(x)));
const minus = (a, b) => new Set([...a].filter((x) => !b.has(x)));

// ---------------------------------------------------------------- CV
const HEADINGS = {
  summary: /^((professional )?summary|profile|about me|objective)$/i,
  skills: /^((technical )?skills|core competencies)$/i,
  experience: /^((work |professional )?experience|employment( history)?)$/i,
  projects: /^(projects?|portfolio)$/i,
  education: /^(education|academic background)$/i,
  other: /^(volunteer.*|achievements?|certifications?|awards?|languages|references|activities)$/i,
};
const DATE_RANGE = /(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\.? \d{4}\s*[–-]/i;
const ACTION = new Set(["built", "found", "showed", "led", "ran", "made", "won", "wrote", "drew", "taught", "set", "grew", "cut"]);
const isTitle = (s) => s.split(/\s+/).every((w) => !/[a-z]/.test(w[0] || "") );

function heading(line) {
  const s = line.trim().replace(/:$/, "").trim();
  if (!s || s.length > 40) return null;
  for (const [k, rx] of Object.entries(HEADINGS)) {
    if (rx.test(s) && (s === s.toUpperCase() || isTitle(s) || line.trim().endsWith(":"))) return k;
  }
  return null;
}

export function parseCV(text) {
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const titleCase = (s) => s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
  const name = lines[0] ? titleCase(lines[0]) : "Applicant";
  const headline = lines[1] && !lines[1].includes("@") ? lines[1] : "";
  const sections = { header: [] };
  let cur = "header";
  for (const l of lines) {
    const h = heading(l);
    if (h) { cur = h; sections[cur] ||= []; continue; }
    (sections[cur] ||= []).push(l);
  }
  const evidence = [], context = {};
  for (const key of ["experience", "projects"]) {
    let project = "";
    for (const l of sections[key] || []) {
      const s = l.replace(/^[-•●▪*]\s*/, "").trim();
      const words = s.split(/\s+/);
      if (key === "projects" && words.length <= 8 && !s.includes("|") && !s.endsWith(".")) {
        project = s.replace(/\s*\(.*?\)\s*$/, "").trim();
        continue;
      }
      if (s.includes("\t") || DATE_RANGE.test(s) || /github\.com|\|\s*\S+\.com/.test(s)) continue;
      const first = (words[0] || "").toLowerCase();
      if (words.length >= 7 && (first.endsWith("ed") || ACTION.has(first) || s.includes("):"))) {
        const e = s.replace(/\.$/, "") + ".";
        evidence.push(e);
        if (project && !s.includes("):") && !project.toLowerCase().startsWith("academic")) context[e] = project;
      }
    }
  }
  const links = [...new Set(text.match(/(?:https?:\/\/)?(?:www\.)?(?:github\.com|linkedin\.com)\/[\w\-/]+/g) || [])];
  const learning = new Set();
  for (const m of text.matchAll(/([^,;:\n]+?)\s*\((?:learning|beginner|basic)\)/gi)) findSkills(m[1]).forEach((s) => learning.add(s));
  const skills = minus(findSkills(text), learning);
  return { name, headline, text, skills, learning, sections, evidence, links, context };
}

// ---------------------------------------------------------------- roles
const TITLE_WORDS = /\b(analyst|scientist|engineer|developer|designer|editor|writer|manager|marketer|accountant|teacher|tutor|assistant|specialist|consultant|officer|executive|administrator|architect|programmer|researcher|trainer|recruiter|representative)\b/i;

export function suggestRoles(p, k = 6) {
  const have = new Set([...p.skills, ...p.learning]);
  const scored = [];
  for (const [role, list] of Object.entries(ROLES)) {
    const keys = new Set(list);
    const core = minus(keys, SOFT);
    if (!inter(core, have).size) continue;
    const hit = inter(core, p.skills).size + 0.5 * inter(core, p.learning).size + 0.3 * inter(inter(keys, SOFT), have).size;
    if (hit >= 2 || (hit >= 1 && core.size <= 2)) scored.push([hit / Math.sqrt(keys.size), role]);
  }
  const picks = [];
  for (let part of (p.headline || "").split(/[|/,•·;]| - | – /)) {
    part = part.replace(/\b(senior|junior|sr\.?|jr\.?|aspiring|freelance)\b/gi, "").trim().toLowerCase();
    if (part && part.split(/\s+/).length <= 4 && TITLE_WORDS.test(part)) picks.push(part);
  }
  scored.sort((a, b) => b[0] - a[0]);
  for (const [, role] of scored) {
    if (picks.length >= k) break;
    if (!picks.some((x) => x.includes(role) || role.includes(x))) picks.push(role);
  }
  return picks.length ? picks.slice(0, k) : ["analyst", "assistant", "support"];
}

// ---------------------------------------------------------------- TF-IDF
const STOP = new Set(("a about above after again against all am an and any are as at be because been before being below between both but by can could did do does doing down during each few for from further had has have having he her here hers herself him himself his how i if in into is it its itself just me more most my myself no nor not now of off on once only or other our ours ourselves out over own same she should so some such than that the their theirs them themselves then there these they this those through to too under until up very was we were what when where which while who whom why will with you your yours yourself yourselves also may must within across etc per via upon would").split(" "));

function tokens(text) {
  const w = (text.toLowerCase().match(/\b\w\w+\b/g) || []).filter((t) => !STOP.has(t));
  const out = [...w];
  for (let i = 0; i < w.length - 1; i++) out.push(w[i] + " " + w[i + 1]);
  return out;
}

export function tfidfSimilarity(query, docs, maxDf = 1.0) {
  const all = [...docs, query].map(tokens);
  const n = all.length, df = new Map();
  for (const t of all) for (const term of new Set(t)) df.set(term, (df.get(term) || 0) + 1);
  const vec = (t) => {
    const tf = new Map();
    for (const term of t) tf.set(term, (tf.get(term) || 0) + 1);
    const v = new Map(); let norm = 0;
    for (const [term, c] of tf) {
      const d = df.get(term);
      if (d / n > maxDf) continue;
      const x = (1 + Math.log(c)) * (Math.log((1 + n) / (1 + d)) + 1);
      v.set(term, x); norm += x * x;
    }
    norm = Math.sqrt(norm) || 1;
    for (const [term, x] of v) v.set(term, x / norm);
    return v;
  };
  const q = vec(all[n - 1]);
  return all.slice(0, -1).map((t) => {
    const v = vec(t); let s = 0;
    for (const [term, x] of q) if (v.has(term)) s += x * v.get(term);
    return s;
  });
}

// ---------------------------------------------------------------- scoring
const SENIOR = /\b(senior|sr\.?|lead|staff|principal|head|director|manager|vp|chief|architect|executive)\b/i;
const JUNIOR = /\b(junior|jr\.?|entry|graduate|intern(ship)?|trainee|associate|assistant)\b/i;
const YEARS = /(\d{1,2})\s*\+?\s*(?:(?:-|–|to)\s*(\d{1,2})\s*)?years?(?:'|’)?\s+(?:of\s+)?(?:\w+\s+){0,3}experience/gi;
const PRIOR = 3;

export const eligible = (job, country) =>
  !job.locations?.length || job.locations.some((l) => l.toLowerCase().includes(country.toLowerCase()));

function levelFit(job) {
  const found = [...job.description.slice(0, 6000).matchAll(YEARS)]
    .map((m) => [+m[1], m[2] ? +m[2] : null]).filter((x) => x[0] <= 20);
  const [need, upto] = found.length ? found.reduce((a, b) => (b[0] < a[0] ? b : a)) : [null, null];
  const asks = upto != null ? `${need}–${upto}` : `${need}+`;
  let fit, why;
  if (SENIOR.test(job.title) || /senior|executive|director/i.test(job.seniority || "")) [fit, why] = [0.25, "Senior level"];
  else if (JUNIOR.test(`${job.title} ${job.seniority || ""}`) || /entry/i.test(job.seniority || "")) [fit, why] = [1, "Entry / junior"];
  else [fit, why] = [0.7, "Mid level"];
  if (need != null) {
    if (need >= 5) [fit, why] = [Math.min(fit, 0.25), `${asks} yrs experience`];
    else if (need >= 3) [fit, why] = [Math.min(fit, 0.55), `${asks} yrs experience`];
    else if (need <= 1) [fit, why] = [Math.max(fit, 0.9), `${asks} yrs experience`];
  }
  return [fit, why];
}

export function scoreJobs(p, jobs, country) {
  if (!jobs.length) return [];
  const sims = tfidfSimilarity(p.text, jobs.map((j) => `${j.title} ${j.title} ${j.description}`), jobs.length > 5 ? 0.8 : 1);
  const best = Math.max(...sims) || 1;
  return jobs.map((j, i) => {
    const need = findSkills(`${j.title}\n${j.description}`);
    const have = inter(need, p.skills), half = inter(need, p.learning);
    const missing = [...minus(minus(need, p.skills), p.learning)].filter((s) => !SOFT.has(s)).sort();
    const w = (s) => (SOFT.has(s) ? 0.5 : 1);
    const total = [...need].reduce((a, s) => a + w(s), 0);
    const got = [...have].reduce((a, s) => a + w(s), 0) + 0.5 * [...half].reduce((a, s) => a + w(s), 0);
    const skill = (got + 0.3 * PRIOR) / (total + PRIOR);
    const [lvl, lvlWhy] = levelFit(j);
    const sim = sims[i] / best;
    return { ...j, score: Math.round(100 * (0.4 * skill + 0.35 * sim + 0.25 * lvl)), skillPct: Math.round(100 * skill),
      similarity: Math.round(100 * sim), levelFit: lvl, level: lvlWhy, matched: [...have].sort(),
      learning: [...half].sort(), missing, eligible: eligible(j, country) };
  }).sort((a, b) => b.score - a.score);
}

export function skillGaps(scored, top = 30) {
  const c = new Map();
  for (const r of scored.slice(0, top)) for (const s of [...r.missing, ...r.learning]) c.set(s, (c.get(s) || 0) + 1);
  return [...c].sort((a, b) => b[1] - a[1]).slice(0, 6);
}

// ---------------------------------------------------------------- deadlines
const BN_DIGITS = { "০": 0, "১": 1, "২": 2, "৩": 3, "৪": 4, "৫": 5, "৬": 6, "৭": 7, "৮": 8, "৯": 9 };
const BN_MONTHS = { "জানুয়ারি": "Jan", "জানুয়ারী": "Jan", "ফেব্রুয়ারি": "Feb", "ফেব্রুয়ারী": "Feb", "মার্চ": "Mar", "এপ্রিল": "Apr",
  "মে": "May", "জুন": "Jun", "জুলাই": "Jul", "আগস্ট": "Aug", "সেপ্টেম্বর": "Sep", "অক্টোবর": "Oct", "নভেম্বর": "Nov", "ডিসেম্বর": "Dec" };
const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const CUE = /(deadline|last date|closing date|apply (?:before|by)|application (?:ends|closes)|valid (?:till|until)|শেষ তারিখ|আবেদনের সময়সীমা|সময়সীমা)/gi;
const MON = "(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\\.?";

function mkDate(y, m, d) {
  const dt = new Date(Date.UTC(y, m, d));
  return dt.getUTCMonth() === m && dt.getUTCDate() === d ? dt : null;
}

function parseDate(t) {
  let m;
  if ((m = t.match(new RegExp(`(\\d{1,2})(?:st|nd|rd|th)?[\\s\\-]+${MON}[\\s,\\-]+(\\d{4})`, "i"))))
    return mkDate(+m[3], MONTHS.indexOf(m[2].toLowerCase().slice(0, 3)), +m[1]);
  if ((m = t.match(new RegExp(`${MON}\\s+(\\d{1,2})(?:st|nd|rd|th)?,?\\s+(\\d{4})`, "i"))))
    return mkDate(+m[3], MONTHS.indexOf(m[1].toLowerCase().slice(0, 3)), +m[2]);
  if ((m = t.match(/(\d{4})-(\d{1,2})-(\d{1,2})/))) return mkDate(+m[1], +m[2] - 1, +m[3]);
  if ((m = t.match(/(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})/))) return mkDate(+m[3], +m[2] - 1, +m[1]); // day first, as in Bangladesh
  return null;
}

export function findDeadline(text = "") {
  let t = text.replace(/[০-৯]/g, (c) => BN_DIGITS[c]);
  for (const [bn, en] of Object.entries(BN_MONTHS)) t = t.split(bn).join(en);
  for (const m of t.matchAll(CUE)) {
    const d = parseDate(t.slice(m.index + m[0].length, m.index + m[0].length + 60));
    if (d) return d;
  }
  return null;
}

export function daysLeft(d) {
  if (!d) return null;
  const now = new Date();
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((d.getTime() - today) / 86400000);
}

// ---------------------------------------------------------------- cover letter
const join = (a) => (a.length > 1 ? a.slice(0, -1).join(", ") + " and " + a.at(-1) : a[0] || "");
const plain = (s) => (s.includes(" ") && s.split(" ").every((w) => w.length < 2 || w.slice(1) === w.slice(1).toLowerCase()) ? s.toLowerCase() : s);
const PROJECT = /^([^():]+?)\s*\(([^)]*)\):\s*(.+)$/;

function firstPerson(s, project) {
  const m = s.match(PROJECT);
  if (m) { const d = m[3].replace(/\.$/, ""); return `I also built ${m[1].trim()} (${m[2]}), a ${d[0].toLowerCase()}${d.slice(1)}.`; }
  const body = "I " + s[0].toLowerCase() + s.slice(1);
  return project ? `In my ${project.split(/ [–-] /)[0]} project, ${body}` : body;
}

export function coverLetter(p, job) {
  const company = job.company || "your company", title = job.title || "this role";
  const matched = job.matched.filter((s) => !SOFT.has(s))
    .sort((a, b) => (job.description.match(SKILL_RX_G[b]) || []).length - (job.description.match(SKILL_RX_G[a]) || []).length).slice(0, 4);
  const summary = (p.sections.summary || []).join(" ").trim();
  let intro = summary ? summary.split(/(?<=[.!?])\s/)[0].replace(/^(I am |I'm )/, "") : "";
  intro = intro ? (/^an? /i.test(intro) ? "I am " + intro[0].toLowerCase() + intro.slice(1) : "I am a " + intro)
    : `I am a ${p.headline || "motivated graduate"}.`;
  const paras = [`Dear Hiring Team at ${company},`, `I would like to apply for the ${title} position. ${intro}`];

  if (p.evidence.length) {
    const sims = tfidfSimilarity(`${job.title} ${job.description}`, p.evidence);
    const need = new Set([...job.matched, ...job.missing]);
    const pick = p.evidence.map((s, i) => [sims[i] + 0.15 * inter(findSkills(s), need).size + (/\d/.test(s) ? 0.1 : 0), i])
      .sort((a, b) => b[0] - a[0]).slice(0, 3).map((x) => x[1]).sort((a, b) => a - b);
    let last = null;
    const bullets = pick.map((i) => {
      const e = p.evidence[i], proj = p.context[e] || "";
      let b = firstPerson(e, proj && proj !== last ? proj : "");
      if (proj && proj === last) b = "In the same project, " + b;
      last = proj || null;
      return "- " + b;
    });
    const lead = matched.length ? `Your posting asks for ${join(matched)}, and my experience so far covers these:`
      : "Here is some of the work that I believe fits this role:";
    paras.push(lead + "\n" + bullets.join("\n"));
  }
  const honest = [];
  if (job.learning.length) honest.push(`I am currently learning ${join(job.learning.map(plain))}`);
  if (job.missing.length) honest.push(`I have not yet used ${join(job.missing.slice(0, 3).map(plain))} professionally, but I pick up new tools quickly and would be glad to start on them from day one`);
  if (honest.length) paras.push(honest.join(". ") + ".");
  const links = p.links.slice(0, 2).map((l) => (l.startsWith("http") ? l : "https://" + l));
  paras.push((links.length ? `You can see my projects here: ${links.join(" and ")}. ` : "") +
    "Thank you for your time. I would welcome the chance to discuss how I can help your team.");
  const header = (p.sections.header || []).join(" | ");
  const contact = [header.match(/\+?\d[\d\s-]{8,}\d/), header.match(/[\w.+-]+@[\w-]+\.[\w.]+/)].filter(Boolean).map((m) => m[0]);
  paras.push("Sincerely,\n" + [p.name, ...contact].join("\n"));
  return paras.join("\n\n");
}
