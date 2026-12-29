"""Sync recruiter replies from the Gmail inbox into the history DB."""
import imaplib, email
from email.utils import parseaddr
from datetime import datetime, timedelta
import config as C, db
from rich.console import Console
console = Console()


def check_replies():
    h = db.load_history()
    open_ = h[(h.email_sent_status == "sent") & (h.replied.astype(int) == 0)]
    if open_.empty:
        console.print("[yellow]No unreplied emails to check.[/]"); return 0
    oldest = min(datetime.strptime(t, "%Y-%m-%d %H:%M:%S") for t in open_.timestamp if t) if open_.timestamp.any() else datetime.now() - timedelta(days=30)
    since = (oldest - timedelta(days=1)).strftime("%d-%b-%Y")
    M = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    M.login(C.GMAIL_EMAIL, C.GMAIL_APP_PASSWORD); M.select("INBOX", readonly=True)
    _, data = M.search(None, f"SINCE {since}")
    ids, senders = data[0].split(), set()
    for i in range(0, len(ids), 100):
        batch = b",".join(ids[i:i + 100])
        _, parts = M.fetch(batch, "(BODY.PEEK[HEADER.FIELDS (FROM)])")
        for p in parts:
            if isinstance(p, tuple):
                senders.add(parseaddr(email.message_from_bytes(p[1]).get("From", ""))[1].lower())
    M.logout()
    hit = h.recruiter_email.str.lower().isin(senders) & (h.email_sent_status == "sent")
    n = int((hit & (h.replied.astype(int) == 0)).sum())
    h.loc[hit, "replied"] = "1"; db.save_history(h)
    console.print(f"[green]{n} new replies detected (scanned {len(ids)} inbox emails since {since}).[/]")
    return n
