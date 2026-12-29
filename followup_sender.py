"""Threaded follow-ups for unanswered outreach."""
import time
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import make_msgid
import config as C, db, ai, emailer
from client_config import CLIENTS
from rich.console import Console
console = Console()


def value_prop(cl, jd):
    try:
        return ai.ask(f"Write ONE or TWO concise sentences (no greeting, no sign-off) linking this candidate's skills "
                      f"({cl['experience']} experience, {cl['work_auth']}) to this job post:\n{jd[:1500]}")
    except Exception:
        return "I remain very interested and my background is a strong match for this role."


def eligible(days=None):
    days = days if days is not None else C.FOLLOWUP_DAYS
    h = db.load_history()
    ts = h.timestamp.apply(lambda x: datetime.strptime(x, "%Y-%m-%d %H:%M:%S") if x else datetime.now())
    m = (h.email_sent_status == "sent") & (h.followup_count.astype(int) == 0) & (h.replied.astype(int) == 0) \
        & (ts.dt.date == (datetime.now() - timedelta(days=days)).date())
    return h[m]


def send_followups(days=None, test_mode=True, confirm=True):
    todo = eligible(days)
    if todo.empty:
        console.print("[yellow]No follow-ups due.[/]"); return 0
    console.print(f"[bold]{len(todo)} follow-ups due ({'TEST' if test_mode else 'LIVE'}).[/]")
    if confirm and input("Type SEND to continue: ").strip() != "SEND": return 0
    by_name = {c["name"]: c for c in CLIENTS.values()}
    hist, smtp, n = db.load_history(), emailer.smtp_connect(), 0
    rec = db.load_recruiters()
    for i, r in todo.iterrows():
        cl = by_name.get(r.candidate)
        if not cl: continue
        jd = rec[rec.recruiter_email == r.recruiter_email].job_description.head(1).tolist()
        body = (f"Hi {(r.recruiter_name.split() or ['there'])[0]},\n\nJust following up on my earlier note about the {r.role} role. "
                f"{value_prop(cl, jd[0] if jd else r.role)}\n\nMy resume is attached again. Happy to connect whenever suits you.\n\n"
                f"Best regards,\n{cl['name']}\n{cl['phone']}\n{cl['linkedin']}")
        msg = EmailMessage()
        msg["From"], msg["To"] = C.GMAIL_EMAIL, (C.GMAIL_EMAIL if test_mode else r.recruiter_email)
        msg["Subject"] = r.subject if r.subject.lower().startswith("re:") else "Re: " + r.subject
        if r.message_id: msg["In-Reply-To"] = msg["References"] = r.message_id
        msg["Message-ID"] = make_msgid(domain="gmail.com")
        msg.set_content(body)
        try:
            import os; pdf = cl["resume"]
            if os.path.exists(pdf): emailer.attach(msg, pdf, cl, stamp=False)
        except Exception: pass
        try:
            smtp.send_message(msg, to_addrs=emailer.recipients(msg, cl, test_mode)); n += 1
            if not test_mode:
                hist.loc[i, "followup_count"] = "1"; hist.loc[i, "last_followup_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                db.save_history(hist)
            console.print(f"[green]follow-up -> {r.recruiter_email}[/]")
        except Exception as ex:
            console.print(f"[red]failed {r.recruiter_email}: {ex}[/]")
        time.sleep(3)
    smtp.quit(); return n
