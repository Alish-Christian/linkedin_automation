"""Tailor a client's resume to a JD with an LLM, preserving formatting, then export PDF."""
import os, re, shutil, subprocess, time
from docx import Document
import ai
from lock_util import word_lock

SUMMARY = {"summary", "professional summary", "profile", "career summary", "objective"}
EXPERIENCE = {"experience", "projects", "project experience", "professional experience", "work experience"}
SKILLS = {"skills", "technical skills", "key skills", "core competencies"}
STOP = {"education", "certifications", "certification", "achievements", "awards", "references"}


def to_docx(path):
    if path.lower().endswith(".pdf"):
        from pdf2docx import Converter
        out = os.path.join("scratch", f"_src_{int(time.time())}.docx")
        cv = Converter(path); cv.convert(out); cv.close()
        return out
    return path


def find_sections(doc):
    """-> {'summary': [idx], 'exp': [idx], 'skills': [idx]} of non-empty body paragraphs."""
    out, cur = {"summary": [], "exp": [], "skills": []}, None
    for i, p in enumerate(doc.paragraphs):
        t = re.sub(r"[^a-z ]", "", p.text.lower()).strip()
        if t and len(t) < 40 and t in SUMMARY: cur = "summary"; continue
        if t and len(t) < 40 and t in EXPERIENCE: cur = "exp"; continue
        if t and len(t) < 40 and t in SKILLS: cur = "skills"; continue
        if t and len(t) < 40 and t in STOP: cur = None; continue
        if cur and p.text.strip():
            out[cur].append(i)
    return out


def set_text(par, new):
    """Overwrite text but keep the first run's formatting (and a bold 'Label:' lead-in if present)."""
    runs = par.runs
    if not runs: par.add_run(new); return
    k = next((j for j, r in enumerate(runs[:3]) if ":" in r.text), None)
    if k is not None and ":" in new and k + 1 < len(runs):
        runs[k].text = runs[k].text.split(":")[0] + ":"
        runs[k + 1].text = " " + new.split(":", 1)[1].strip()
        for r in runs[k + 2:]: r.text = ""
    else:
        runs[0].text = new
        for r in runs[1:]: r.text = ""


def build_prompt(jd, role, parts):
    return f"""You tailor a resume to a job description for a {role} (Corp-to-Corp contract).
Rewrite the resume content so it aligns with the JD: weave the JD's key technologies 2-3 times per project
where truthful, keep every employer/date/metric, keep bullet counts, do NOT change 'Label:' prefixes in skills lines.
Return ONLY JSON with keys rewritten_summary (list of strings), rewritten_paragraphs (list of strings),
rewritten_skills (list of strings). Each list MUST have exactly the same length as its input.

JOB DESCRIPTION:
{jd[:3500]}

INPUT:
{{"summary": {parts['summary']}, "paragraphs": {parts['exp']}, "skills": {parts['skills']}}}"""


def customize_resume(resume_path, jd, role, out_name):
    """Returns path of tailored PDF (or DOCX if PDF export unavailable)."""
    os.makedirs("scratch", exist_ok=True)
    src = to_docx(resume_path)
    work = os.path.join("scratch", f"{out_name}.docx")
    shutil.copy(src, work)
    doc = Document(work)
    idx = find_sections(doc)
    parts = {k: [doc.paragraphs[i].text for i in v] for k, v in idx.items()}
    if any(parts.values()):
        try:
            res = ai.ask(build_prompt(jd, role, parts), as_json=True)
            for key, k2 in (("summary", "rewritten_summary"), ("exp", "rewritten_paragraphs"), ("skills", "rewritten_skills")):
                new = res.get(k2) or []
                if len(new) == len(idx[key]):          # only apply when structure matches
                    for i, t in zip(idx[key], new): set_text(doc.paragraphs[i], str(t))
        except Exception as e:
            print(f"  [resume] AI tailoring skipped: {e}")
    doc.save(work)
    return to_pdf(work)


def to_pdf(docx_path):
    pdf = docx_path[:-5] + ".pdf"
    try:
        if os.name == "nt":
            from docx2pdf import convert
            with word_lock():
                try: convert(docx_path, pdf)
                except Exception:
                    subprocess.run("taskkill /f /im winword.exe", shell=True, capture_output=True)
                    convert(docx_path, pdf)
        else:
            subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", os.path.dirname(docx_path), docx_path],
                           check=True, capture_output=True, timeout=120)
        if os.path.exists(pdf): return pdf
    except Exception as e:
        print(f"  [resume] PDF export failed ({e}); attaching DOCX instead")
    return docx_path
