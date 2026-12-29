"""Flat-CSV databases with automatic header migration."""
import os, pandas as pd, config as C
REC_COLS = ["recruiter_name", "recruiter_email", "role", "post_url", "job_description", "email_sent_status", "timestamp",
            "candidate"]
HIST_COLS = ["recruiter_name", "recruiter_email", "role", "post_url", "candidate", "email_sent_status", "timestamp",
             "subject", "message_id", "followup_count", "last_followup_at", "replied"]
JOB_COLS = ["job_title", "company", "location", "job_url", "job_description", "employment_type_filter",
            "search_role", "candidate", "timestamp"]

def _load(path, cols):
    if os.path.exists(path):
        try:
            df = pd.read_csv(path, dtype=str).fillna("")
        except pd.errors.EmptyDataError:
            df = pd.DataFrame(columns=cols)
    else:
        df = pd.DataFrame(columns=cols)
    for c in cols:
        if c not in df: df[c] = "0" if c in ("followup_count", "replied") else ""
    return df[cols]

def _newest_first(df):
    if "timestamp" not in df.columns:
        return df
    return df.sort_values(
        "timestamp",
        key=lambda values: pd.to_datetime(values, errors="coerce"),
        ascending=False,
        na_position="last",
        kind="stable",
    )

def load_recruiters(): return _load(C.RECRUITERS_CSV, REC_COLS)
def load_history():    return _load(C.HISTORY_CSV, HIST_COLS)
def load_jobs():       return _load(C.JOBS_CSV, JOB_COLS)
def save_recruiters(df): _newest_first(df).to_csv(C.RECRUITERS_CSV, index=False)
def save_history(df):    _newest_first(df).to_csv(C.HISTORY_CSV, index=False)
def save_jobs(df):       _newest_first(df).to_csv(C.JOBS_CSV, index=False)
