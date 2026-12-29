# C2C Recruitment & Outreach Automation

A Python command-line tool that finds recruiter posts on LinkedIn, tailors a candidate's resume to each job description with an LLM, sends the application by Gmail, and tracks follow-ups and replies. It is built for Corp-to-Corp (C2C) contract outreach.

## Features

- **LinkedIn search:** scrapes hiring posts and job listings with Playwright, reusing the saved login session.
- **Search expansion:** an LLM expands each job title into related titles and skills.
- **Filters:** location, employment type, experience level, posting date and remote preference. Titles are fuzzy-matched, and unwanted domains are marked as mismatched.
- **Resume tailoring:** rewrites the summary, experience/project and skills sections of a DOCX or PDF resume, then exports to PDF.
- **LLM fallback:** Gemini → Groq → OpenRouter.
- **Email outreach:** templated Gmail SMTP messages with the resume attached, CC to candidate/lead and BCC to admin.
- **Safeguards:** test mode (mails only yourself), typed `SEND` confirmation, daily limit and duplicate-contact checks.
- **Follow-ups and replies:** threaded follow-ups and IMAP reply detection.
- **Analytics:** HTML report with sends, failures, follow-ups and reply rate.

## Pipeline

```mermaid
flowchart LR
    A[Search LinkedIn] --> B[(CSV storage)]
    B --> C[Tailor resume]
    C --> D[Send email]
    D --> E[Follow up]
    D --> F[Check replies]
    E --> G[Analytics report]
    F --> G
```

## Tech stack

Python, Playwright, pandas, python-docx, pdf2docx, docx2pdf / LibreOffice, Requests, Rich, smtplib, imaplib, unittest.

## Setup

Requires Python 3, a Gmail account with 2-Step Verification, a LinkedIn account and at least one LLM API key. PDF export needs Microsoft Word (Windows) or LibreOffice.

```bash
pip install -r requirements.txt
playwright install chromium
cp .env.example .env      # Windows: copy .env.example .env
```

| Variable | Purpose |
|---|---|
| `LINKEDIN_EMAIL`, `LINKEDIN_PASSWORD` | LinkedIn login |
| `GMAIL_EMAIL`, `GMAIL_APP_PASSWORD` | Sending and reading mail (16-character App Password) |
| `BCC_EMAIL` | Optional admin copy |
| `FOLLOWUP_DAYS` | Days before a follow-up (default 7) |
| `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` | At least one is needed for AI features |
| `GEMINI_MODEL`, `GROQ_MODEL`, `OPENROUTER_MODEL` | Model names. Use a currently supported one, e.g. `GEMINI_MODEL=gemini-3.8-flash` (`gemini-2.0-flash` has been shut down) |

Then edit `client_config.py` (candidate profile, roles, domains to avoid, resume path) and `templates/email.txt`.

## Usage

```bash
python main.py
```

| Option | Action |
|---|---|
| 1 | Select client |
| 2 | Set up LinkedIn login |
| 3 | Scrape recruiters and jobs |
| 4 | Send outreach emails |
| 5 | Send follow-ups |
| 6 | Check replies |
| 7 | Generate analytics report |
| 8 | Run the full batch for all candidates |

For a first run, use option 2, then 3, then 4 in **Test** mode.

## Project structure

```
main.py                     CLI menu and pipeline
linkedin.py                 Login, search URLs, scraping, filtering
search_query_generator.py   LLM-based title and skill expansion
ai.py                       LLM provider fallback chain
resume_customizer.py        Resume tailoring and PDF export
emailer.py                  Email rendering and sending
followup_sender.py          Threaded follow-ups
imap_reply_detector.py      Reply detection
analytics.py                Statistics and HTML report
db.py                       CSV storage with header migration
lock_util.py                Lock for Word PDF conversion
config.py, client_config.py Settings and candidate profiles
templates/                  Email template
test_*.py                   Unit tests
```

## Tests

```bash
python -m unittest test_db test_linkedin test_search_query_generator
```

## Limitations

- LinkedIn page changes can break the scraper.
- Only posts that contain an email address are saved for outreach.
- Follow-ups are due only on the exact day set by `FOLLOWUP_DAYS`, and attach the original resume, not the tailored one.
- Reply detection matches the sender address in the Gmail inbox.
- If AI tailoring fails, the resume is sent without changes. Check the terminal output.

## Responsible use

Automated scraping can violate LinkedIn's Terms of Service and may get an account restricted. Keep volumes low, email only relevant contacts and honour opt-out requests.

## Security

Never commit `.env`, `session.json`, the CSV files, real resumes or `scratch/`. Suggested `.gitignore`:

```
.env
session.json
*.csv
scratch/
clients/
__pycache__/
analytics_report.html
```
