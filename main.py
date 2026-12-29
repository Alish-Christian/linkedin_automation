"""C2C Recruitment & Outreach Automation - interactive CLI."""
import os, sys
from playwright.sync_api import sync_playwright
import pandas as pd
import config as C, db, linkedin, emailer, followup_sender, imap_reply_detector, analytics
from client_config import CLIENTS, CANDIDATE_ROLES
import search_query_generator
from rich.console import Console
console = Console()


def validate(key):
    cl, miss = CLIENTS[key], []
    if not (C.LINKEDIN_EMAIL and C.LINKEDIN_PASSWORD): miss.append("LinkedIn creds in .env")
    if not (C.GMAIL_EMAIL and C.GMAIL_APP_PASSWORD): miss.append("Gmail creds in .env")
    if not os.path.exists(cl["resume"]): miss.append(f"resume {cl['resume']}")
    if not os.path.exists("templates/email.txt"): miss.append("templates/email.txt")
    if miss: console.print(f"[red]Setup incomplete: {', '.join(miss)}[/]")
    return not miss


def scrape(key, page=None, ctx=None):
    cfg, rows, jobs = CANDIDATE_ROLES[key], [], []
    job_titles = linkedin.parse_keywords(input("Job-title keywords (comma-separated): "))
    location = input("Location (optional; press Enter for any location): ").strip()
    employment_types = linkedin.parse_employment_types(input(
        "Employment types (full-time, part-time, internship; comma-separated, blank for any): "
    ))
    experience_level = linkedin.parse_experience_level(input(
        "Experience level (fresher, junior, mid-level, senior; optional): "
    ))
    posting_date = linkedin.parse_posting_date(
        input("Posting date [24h/week/month/any] (blank for any): ")
    )
    remote_preference = linkedin.parse_remote_preference(
        input("Remote preference [remote/exclude remote/any] (blank for any): ")
    )
    try:
        role_groups = search_query_generator.expand_role_groups(job_titles)
    except RuntimeError:
        console.print(
            "[yellow]AI keyword expansion failed; using exact titles. "
            "Check AI provider keys and connectivity.[/]"
        )
        role_groups = search_query_generator.exact_role_groups(job_titles)

    def run(pg, cx):
        linkedin.login(pg, cx)
        for group in role_groups:
            original_role = group["original"]
            keywords = list(dict.fromkeys([
                original_role,
                *group["alternative_titles"],
                *group["related_skills"],
            ]))
            console.print(f"[bold]Search group:[/] {original_role}")
            console.print(
                f"[dim]Alternatives: {', '.join(group['alternative_titles']) or 'none'}; "
                f"related skills: {', '.join(group['related_skills']) or 'none'}[/]"
            )
            rows.extend(linkedin.scrape_roles(
                pg, cfg, keywords, key, location, employment_types,
                experience_level, remote_preference, posting_date,
            ))
            jobs.extend(linkedin.scrape_jobs(
                pg, keywords, location, employment_types, key, original_role,
                experience_level, remote_preference, posting_date,
            ))
    if page: run(page, ctx)
    else:
        with sync_playwright() as p:
            b, cx, pg = linkedin.start_browser(p); run(pg, cx); b.close()
    old, new = db.load_recruiters(), pd.DataFrame(rows, columns=db.REC_COLS)
    allr = pd.concat([old, new]).drop_duplicates(["candidate", "recruiter_email", "role"], keep="first")
    db.save_recruiters(allr)
    old_jobs = db.load_jobs()
    new_jobs = pd.DataFrame(jobs, columns=db.JOB_COLS)
    all_jobs = pd.concat([old_jobs, new_jobs])
    all_jobs["_dedupe_key"] = all_jobs["job_url"]
    no_url = all_jobs["_dedupe_key"] == ""
    all_jobs.loc[no_url, "_dedupe_key"] = all_jobs.loc[
        no_url, ["search_role", "job_title", "company", "location"]
    ].astype(str).agg("|".join, axis=1)
    all_jobs = all_jobs.drop_duplicates(
        ["candidate", "search_role", "_dedupe_key"], keep="first"
    ).drop(columns="_dedupe_key")
    db.save_jobs(all_jobs)
    console.print(f"[bold green]{key}: {len(new)} scraped this run, {len(allr)} total in {C.RECRUITERS_CSV}[/]")
    console.print(f"[bold green]{len(jobs)} job listings scraped, {len(all_jobs)} total in {C.JOBS_CSV}[/]")


def pick_client():
    keys = list(CLIENTS)
    for i, k in enumerate(keys, 1): console.print(f" {i}. {CLIENTS[k]['name']} ({CANDIDATE_ROLES[k]['primary_role']})")
    return keys[int(input("Select client #: ") or 1) - 1]


def mode():
    live = input("Mode - [T]est (mail yourself) / [L]ive: ").lower().startswith("l")
    return not live, int(input("Daily limit [10]: ") or 10)


def batch():
    test, limit = mode()
    total = 0
    with sync_playwright() as p:
        b, ctx, page = linkedin.start_browser(p)
        smtp = emailer.smtp_connect()
        for key in CLIENTS:
            if not validate(key): continue
            console.rule(CLIENTS[key]["name"])
            scrape(key, page, ctx)
            total += emailer.send_outreach(key, max(0, limit - total), test, confirm=False, smtp=smtp)
            if total >= limit: console.print("[yellow]Daily limit reached.[/]"); break
        smtp.quit(); b.close()


MENU = """
[bold cyan]C2C Recruitment & Outreach Automation[/]
 1. Select client            5. Send follow-ups
 2. Setup LinkedIn login     6. Check replies (IMAP)
 3. Scrape recruiters        7. Analytics report (HTML)
 4. Send outreach emails     8. Run FULL pipeline for ALL candidates
 0. Exit"""

def main():
    key = list(CLIENTS)[0]
    while True:
        console.print(MENU + f"\n Current client: [green]{CLIENTS[key]['name']}[/]")
        c = input("Choice: ").strip()
        try:
            if c == "1": key = pick_client()
            elif c == "2":
                with sync_playwright() as p:
                    b, cx, pg = linkedin.start_browser(p); linkedin.login(pg, cx); b.close()
            elif c == "3" and validate(key): scrape(key)
            elif c == "4" and validate(key):
                t, l = mode(); emailer.send_outreach(key, l, t)
            elif c == "5": followup_sender.send_followups(test_mode=mode()[0])
            elif c == "6": imap_reply_detector.check_replies()
            elif c == "7":
                s, _ = analytics.stats(); [console.print(f" {k}: {v}") for k, v in s.items()]
                console.print(f"[green]Saved {analytics.export_html()}[/]")
            elif c == "8": batch()
            elif c == "0": break
        except KeyboardInterrupt: console.print("\nInterrupted.")
        except Exception as e: console.print(f"[red]Error: {e}[/]")


if __name__ == "__main__":
    main()
