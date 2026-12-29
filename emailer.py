"""Cold outreach: per-client, AI-tailored resume, JD-keyword hook, CC client/lead, BCC admin."""
import smtplib, ssl, time, os, mimetypes
from email.message import EmailMessage
from email.utils import make_msgid
import config as C, db, resume_customizer
from client_config import CLIENTS, CANDIDATE_ROLES
from rich.console import Console
console = Console()


def jd_hook(jd):
    hits = [k for k in C.JD_KEYWORDS if k.lower() in jd.lower()][:3]
    if not hits: return "My background closely matches the requirements in your post"
    lst = hits[0] if len(hits) == 1 else ", ".join(hits[:-1]) + " and " + hits[-1]
    return f"My hands-on experience with {lst} maps directly to what you are looking for"


def render(rec, cl):
    subject, body = open("templates/email.txt", encoding="utf-8").read().split("\n---\n", 1)
    first = (rec["recruiter_name"].split() or ["there"])[0]
    ctx = {**cl, "recruiter_name": first, "role": rec["role"], "hook": jd_hook(rec.get("job_description", ""))}
    return subject.replace("Subject:", "").strip().format(**ctx), body.format(**ctx)


def smtp_connect():
    pw = C.GMAIL_APP_PASSWORD or ""
    if len(pw) != 16 or not pw.isalnum():
        raise RuntimeError(
            "GMAIL_APP_PASSWORD is not a Gmail App Password. Create one at "
            "https://myaccount.google.com/apppasswords (Security → 2-Step Verification → "
            "App passwords) and put the 16-character password in .env. "
            "The normal Gmail password makes smtp.gmail.com close the connection."
        )
    try:
        s = smtplib.SMTP("smtp.gmail.com", 587, timeout=30)
        s.ehlo()
        s.starttls(context=ssl.create_default_context())
        s.ehlo()
    except Exception:
        s = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30, context=ssl.create_default_context())
    try:
        s.login(C.GMAIL_EMAIL, pw)
    except smtplib.SMTPException as ex:
        raise RuntimeError(
            "Gmail rejected the SMTP login. Use a current 16-character App Password "
            "from https://myaccount.google.com/apppasswords in .env."
        ) from ex
    return s


def attach(msg, path, cl, stamp=True):
    name = cl["name"].replace(" ", "_") + "_Resume" + (f"_{int(time.time())}" if stamp else "") + os.path.splitext(path)[1]
    name = name.encode("ascii", "ignore").decode()
    ct = (mimetypes.guess_type(path)[0] or "application/octet-stream").split("/")
    msg.add_attachment(open(path, "rb").read(), maintype=ct[0], subtype=ct[1], filename=name)


def recipients(msg, cl, test):
    if test: return [C.GMAIL_EMAIL]
    cc = [x for x in (cl["email"], cl.get("lead_email")) if x]
    if cc: msg["Cc"] = ", ".join(cc)
    return [msg["To"]] + cc + ([C.BCC_EMAIL] if C.BCC_EMAIL else [])


def pending_for(key, limit):
    cl, cfg = CLIENTS[key], CANDIDATE_ROLES[key]
    rec, hist = db.load_recruiters(), db.load_history()
    contacted = set(hist[hist.candidate == cl["name"]].recruiter_email.str.lower())
    owned = (rec.candidate == key) | ((rec.candidate == "") & rec.role.isin(cfg["search_roles"]))
    p = rec[(rec.email_sent_status == "pending") & owned & ~rec.recruiter_email.str.lower().isin(contacted)]
    return p.drop_duplicates("recruiter_email").head(limit)


def send_outreach(key, limit=10, test_mode=True, confirm=True, smtp=None):
    cl = CLIENTS[key]
    pend = pending_for(key, limit)
    if pend.empty:
        console.print(f"[yellow]{cl['name']}: nothing pending.[/]"); return 0
    console.print(f"[bold]{cl['name']}: {len(pend)} emails ready ({'TEST -> mailed to yourself' if test_mode else 'LIVE'}).[/]")
    if confirm and input("Type SEND to continue: ").strip() != "SEND":
        console.print("Cancelled."); return 0
    own = smtp is None
    smtp = smtp or smtp_connect()
    rec, hist, sent = db.load_recruiters(), db.load_history(), 0
    for _, r in pend.iterrows():
        console.print(f"-> {r.recruiter_email} ({r.role})")
        pdf = resume_customizer.customize_resume(cl["resume"], r.job_description, r.role, f"{key}_{int(time.time())}")
        subject, body = render(r, cl)
        msg = EmailMessage(); msg["From"], msg["Subject"], msg["To"] = C.GMAIL_EMAIL, subject, (C.GMAIL_EMAIL if test_mode else r.recruiter_email)
        mid = make_msgid(domain="gmail.com"); msg["Message-ID"] = mid
        msg.set_content(body); attach(msg, pdf, cl)
        to = recipients(msg, cl, test_mode)
        try:
            smtp.send_message(msg, to_addrs=to); status = "sent"; sent += 1
        except Exception as ex:
            status = "failed"; console.print(f"[red]failed: {ex}[/]")
        if not test_mode:
            hist.loc[len(hist)] = [r.recruiter_name, r.recruiter_email, r.role, r.post_url, cl["name"], status,
                                   time.strftime("%Y-%m-%d %H:%M:%S"), subject, mid, "0", "", "0"]
            owned = (rec.candidate == key) | (
                (rec.candidate == "") & rec.role.isin(CANDIDATE_ROLES[key]["search_roles"])
            )
            rec.loc[(rec.recruiter_email == r.recruiter_email) & owned, "email_sent_status"] = status
            db.save_history(hist); db.save_recruiters(rec)
        time.sleep(3)
    if own: smtp.quit()
    return sent
