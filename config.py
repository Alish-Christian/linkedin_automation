import os, re
from dotenv import load_dotenv
load_dotenv()
E = os.getenv
LINKEDIN_EMAIL, LINKEDIN_PASSWORD = E("LINKEDIN_EMAIL", ""), E("LINKEDIN_PASSWORD", "")
GMAIL_EMAIL, GMAIL_APP_PASSWORD = E("GMAIL_EMAIL", ""), E("GMAIL_APP_PASSWORD", "").replace(" ", "")
BCC_EMAIL = E("BCC_EMAIL", "")          # admin

SESSION_FILE, RECRUITERS_CSV, HISTORY_CSV = "session.json", "recruiters.csv", "email_sent_history.csv"
JOBS_CSV, SCROLLS = "linkedin_jobs.csv", 6
FOLLOWUP_DAYS = int(E("FOLLOWUP_DAYS", "7"))

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
JD_KEYWORDS = ["Java", "Spring Boot", "Spring", "Hibernate", "Microservices", "REST", "Kafka", "AWS", "Azure", "GCP",
               "Docker", "Kubernetes", "PostgreSQL", "MySQL", "MongoDB", "React", "Angular", "Python", "Django",
               "Flask", "Node.js", "SQL", "Jenkins", "CI/CD", "Terraform", "Spark", "Snowflake", "Scala", "Go", ".NET"]
