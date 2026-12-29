"""Pipeline stats + dark-themed HTML dashboard."""
import db

def stats():
    r, h = db.load_recruiters(), db.load_history()
    sent = h[h.email_sent_status == "sent"]
    replied = int((sent.replied.astype(int) == 1).sum())
    s = {"Scraped records": len(r), "Pending": int((r.email_sent_status == "pending").sum()),
         "Mismatched roles": int((r.email_sent_status == "mismatched_role").sum()),
         "Emails sent": len(sent), "Failed": int((h.email_sent_status == "failed").sum()),
         "Follow-ups sent": int((sent.followup_count.astype(int) > 0).sum()), "Replies": replied,
         "Reply rate": f"{(replied / len(sent) * 100 if len(sent) else 0):.1f}%"}
    per = sent.groupby("candidate").agg(sent=("recruiter_email", "count"), replied=("replied", lambda x: (x.astype(int) == 1).sum())).reset_index() if len(sent) else None
    return s, per


def export_html(path="analytics_report.html"):
    s, per = stats()
    cards = "".join(f"<div class=c><b>{v}</b><span>{k}</span></div>" for k, v in s.items())
    rows = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in per.values) if per is not None else "<tr><td colspan=3>No data yet</td></tr>"
    open(path, "w", encoding="utf-8").write(f"""<!doctype html><meta charset=utf-8><title>C2C Analytics</title><style>
body{{background:#0f1220;color:#e8eaf6;font-family:Segoe UI,sans-serif;margin:0;padding:32px}}h1{{margin:0 0 24px}}
.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:16px}}
.c{{background:#1a1f36;border:1px solid #2a3150;border-radius:12px;padding:20px}}.c b{{display:block;font-size:30px;color:#7c9cff}}.c span{{color:#9aa3c7;font-size:13px}}
table{{margin-top:28px;border-collapse:collapse;width:100%;background:#1a1f36;border-radius:12px;overflow:hidden}}th,td{{padding:12px 16px;text-align:left;border-bottom:1px solid #2a3150}}th{{color:#7c9cff}}
</style><h1>C2C Outreach Analytics</h1><div class=g>{cards}</div>
<table><tr><th>Candidate</th><th>Sent</th><th>Replied</th></tr>{rows}</table>""")
    return path
