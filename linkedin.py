"""LinkedIn auto-login + post scraping (visible browser, Playwright)."""
import os, re, time, urllib.parse
from difflib import SequenceMatcher
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
import config as C
from rich.console import Console
console = Console()


def start_browser(p):
    """Visible (non-headless) Chromium; reuses saved session if present."""
    browser = p.chromium.launch(headless=False, slow_mo=80, args=["--start-maximized"])
    kw = {"no_viewport": True}
    if os.path.exists(C.SESSION_FILE):
        kw["storage_state"] = C.SESSION_FILE
    ctx = browser.new_context(**kw)
    return browser, ctx, ctx.new_page()


def _logged_in(page):
    return page.locator("nav.global-nav, #global-nav, input[placeholder*='Search']").count() > 0 \
        and "login" not in page.url and "checkpoint" not in page.url


def login(page, ctx):
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
    time.sleep(3)
    if _logged_in(page):
        console.print("[green]Already logged in (session reused).[/]")
        return True
    if not (C.LINKEDIN_EMAIL and C.LINKEDIN_PASSWORD):
        raise SystemExit("Set LINKEDIN_EMAIL and LINKEDIN_PASSWORD in .env")
    page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
    username = page.locator(
        "#username:visible, input[name='session_key']:visible, "
        "input[autocomplete~='username']:visible, input[type='email']:visible"
    ).first
    password = page.locator(
        "#password:visible, input[name='session_password']:visible, "
        "input[autocomplete='current-password']:visible, input[type='password']:visible"
    ).first
    try:
        username.wait_for(state="visible", timeout=15000)
        password.wait_for(state="visible", timeout=15000)
    except PlaywrightTimeoutError as ex:
        raise RuntimeError(
            f"LinkedIn login form was not available at {page.url}. "
            "Check the browser for a CAPTCHA, checkpoint, or unexpected redirect."
        ) from ex
    username.fill(C.LINKEDIN_EMAIL)
    password.fill(C.LINKEDIN_PASSWORD)
    sign_in = page.get_by_role("button", name="Sign in", exact=True)
    password.focus()
    for _ in range(4):
        page.keyboard.press("Tab")
    if not sign_in.evaluate("(button) => button === document.activeElement"):
        raise RuntimeError("LinkedIn sign-in button was not reached after tabbing from the password field.")
    page.keyboard.press("Enter")
    console.print("[yellow]If LinkedIn shows CAPTCHA / 2FA, complete it in the open window (waiting up to 3 min)...[/]")
    for _ in range(90):
        time.sleep(2)
        if _logged_in(page):
            ctx.storage_state(path=C.SESSION_FILE)
            console.print("[green]Login successful, session saved.[/]")
            return True
    raise SystemExit("Login not completed in time.")


EMPLOYMENT_TYPE_CODES = {"full-time": "F", "part-time": "P", "internship": "I"}
EXPERIENCE_LEVEL_CODES = {"fresher": "2", "junior": "2,3", "mid-level": "4", "senior": "4"}
REMOTE_TYPE_CODES = {"remote": "2", "exclude_remote": "1,3"}
POSTING_DATE_FILTERS = {
    "24h": ("past-24h", "r86400"),
    "week": ("past-week", "r604800"),
    "month": ("past-month", "r2592000"),
    "any": (None, None),
}
EXPERIENCE_TERMS = {
    "fresher": ["fresher", "entry level", "graduate", "0-1 years"],
    "junior": ["junior", "associate", "1-2 years"],
    "mid-level": ["mid-level", "intermediate", "2-5 years"],
    "senior": ["senior", "lead", "5+ years"],
}
HIRING_POST_TERMS = [
    "hiring", "we're hiring", "we are hiring", "immediate opening",
    "urgent requirement", "job opening", "vacancy", "looking for",
    "walk-in interview", "multiple openings",
]


def _quoted(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def build_query(
    keywords,
    location="",
    employment_types=(),
    experience_level="",
    remote_preference="",
    hiring_posts=False,
):
    role_terms = " OR ".join(_quoted(keyword) for keyword in keywords)
    clauses = [f"({role_terms})"]
    if location:
        clauses.append(_quoted(location))
    if employment_types:
        type_terms = " OR ".join(_quoted(value.title()) for value in employment_types)
        clauses.append(f"({type_terms})")
    if experience_level:
        experience_terms = " OR ".join(_quoted(value) for value in EXPERIENCE_TERMS[experience_level])
        clauses.append(f"({experience_terms})")
    if remote_preference == "remote":
        clauses.append(_quoted("Remote"))
    if hiring_posts:
        hiring_terms = " OR ".join(_quoted(value) for value in HIRING_POST_TERMS)
        clauses.append(f"({hiring_terms})")
    return " AND ".join(clauses)


def build_url(
    keywords,
    location="",
    employment_types=(),
    experience_level="",
    remote_preference="",
    posting_date="any",
):
    params = {
        "keywords": build_query(
            keywords,
            location,
            employment_types,
            experience_level,
            remote_preference,
            hiring_posts=True,
        ),
        "sortBy": '"date_posted"',
        "origin": "GLOBAL_SEARCH_HEADER",
    }
    content_date, _ = POSTING_DATE_FILTERS[posting_date]
    if content_date:
        params["datePosted"] = f'"{content_date}"'
    return "https://www.linkedin.com/search/results/content/?" + urllib.parse.urlencode(params)


def build_jobs_url(
    keywords,
    location="",
    employment_types=(),
    experience_level="",
    remote_preference="",
    posting_date="any",
):
    params = {
        "keywords": " OR ".join(_quoted(keyword) for keyword in keywords),
    }
    _, jobs_date = POSTING_DATE_FILTERS[posting_date]
    if jobs_date:
        params["f_TPR"] = jobs_date
    if location:
        params["location"] = location
    if employment_types:
        params["f_JT"] = ",".join(EMPLOYMENT_TYPE_CODES[value] for value in employment_types)
    if experience_level:
        params["f_E"] = EXPERIENCE_LEVEL_CODES[experience_level]
    if remote_preference in REMOTE_TYPE_CODES:
        params["f_WT"] = REMOTE_TYPE_CODES[remote_preference]
    return "https://www.linkedin.com/jobs/search/?" + urllib.parse.urlencode(params)


def parse_keywords(value):
    keywords, seen = [], set()
    for part in value.split(","):
        keyword = part.strip()
        normalized = keyword.casefold()
        if keyword and normalized not in seen:
            keywords.append(keyword)
            seen.add(normalized)
    if not keywords:
        raise ValueError("Enter at least one comma-separated job-title keyword.")
    return keywords


def parse_employment_types(value):
    aliases = {
        "full-time": "full-time",
        "full time": "full-time",
        "fulltime": "full-time",
        "part-time": "part-time",
        "part time": "part-time",
        "parttime": "part-time",
        "internship": "internship",
        "internships": "internship",
    }
    selected = []
    for item in value.split(","):
        normalized = re.sub(r"\s+", " ", item.strip().lower().replace("_", " "))
        if not normalized:
            continue
        if normalized not in aliases:
            raise ValueError(
                f"Unsupported employment type '{item.strip()}'. Choose full-time, part-time, or internship."
            )
        selected.append(aliases[normalized])
    return list(dict.fromkeys(selected))


def parse_experience_level(value):
    aliases = {
        "fresher": "fresher",
        "entry level": "fresher",
        "graduate": "fresher",
        "junior": "junior",
        "associate": "junior",
        "mid-level": "mid-level",
        "mid level": "mid-level",
        "intermediate": "mid-level",
        "senior": "senior",
        "lead": "senior",
    }
    normalized = re.sub(r"\s+", " ", value.strip().lower())
    if not normalized:
        return ""
    if normalized not in aliases:
        raise ValueError("Choose fresher, junior, mid-level, senior, or leave blank for any level.")
    return aliases[normalized]


def parse_posting_date(value):
    aliases = {
        "24h": "24h",
        "24 hours": "24h",
        "past 24 hours": "24h",
        "week": "week",
        "past week": "week",
        "month": "month",
        "past month": "month",
        "any": "any",
        "any time": "any",
    }
    normalized = re.sub(r"\s+", " ", value.strip().lower())
    if not normalized:
        return "any"
    if normalized not in aliases:
        raise ValueError("Choose 24h, week, month, or any.")
    return aliases[normalized]


def parse_remote_preference(value):
    aliases = {
        "": "any",
        "any": "any",
        "remote": "remote",
        "yes": "remote",
        "remote only": "remote",
        "exclude remote": "exclude_remote",
        "no remote": "exclude_remote",
        "no": "exclude_remote",
    }
    normalized = re.sub(r"\s+", " ", value.strip().lower())
    if normalized not in aliases:
        raise ValueError("Choose remote, exclude remote, any, or leave blank for any work arrangement.")
    return aliases[normalized]


def _fuzzy_matches(keyword, title, threshold=0.75):
    keyword_words = re.findall(r"[a-z0-9]+", keyword.lower())
    title_words = re.findall(r"[a-z0-9]+", title.lower())
    if not keyword_words or len(title_words) < len(keyword_words):
        return False
    target = " ".join(keyword_words)
    width = len(keyword_words)
    return any(
        SequenceMatcher(None, target, " ".join(title_words[i:i + width])).ratio() >= threshold
        for i in range(len(title_words) - width + 1)
    )


def title_matches_keywords(title, keywords):
    return bool(title and keywords) and any(_fuzzy_matches(keyword, title) for keyword in keywords)


# ---------- filters ----------
def matches_location(text, location):
    return not location or location.casefold() in text.casefold()


def matches_employment_type(text, employment_types):
    return not employment_types or any(
        _fuzzy_matches(employment_type.replace("-", " "), text)
        for employment_type in employment_types
    )


def matches_experience_level(text, experience_level):
    return not experience_level or any(
        _fuzzy_matches(term, text) for term in EXPERIENCE_TERMS[experience_level]
    )


def matches_remote_preference(text, remote_preference):
    has_remote = "remote" in text.casefold()
    return (
        remote_preference in {"", "any"}
        or (remote_preference == "remote" and has_remote)
        or (remote_preference == "exclude_remote" and not has_remote)
    )


def extract_emails(text, card):
    found = set(C.EMAIL_RE.findall(text))
    for a in card.query_selector_all("a[href^='mailto:']"):
        found.add(a.get_attribute("href").replace("mailto:", "").split("?")[0])
    return sorted(e.lower() for e in found if not e.lower().endswith(("linkedin.com", ".png", ".jpg")))


def title_of(text):
    """Declared job title: explicit 'Role:/Position:' line, else a 'hiring/looking for' line."""
    for l in (x.strip() for x in text.split("\n")):
        m = re.match(r"^(job title|role|position|title)\s*[:\-]\s*(.+)", l, re.I)
        if m: return m.group(2)
    for l in (x.strip() for x in text.split("\n")):
        if re.search(r"hiring|looking for|opening|requirement", l, re.I): return l
    return ""


def matching_title(text, keywords):
    title = title_of(text)
    if title_matches_keywords(title, keywords):
        return title
    return next(
        (line.strip() for line in text.splitlines() if title_matches_keywords(line.strip(), keywords)),
        "",
    )


def domain_mismatch(text, cfg, search_roles=None, title=None):
    title = (title if title is not None else title_of(text)).lower()
    wanted = " ".join(search_roles or cfg["search_roles"]).lower()
    return any(re.search(rf"\b{re.escape(d)}\b", title) and d not in wanted for d in cfg["avoid_domains"])


# ---------- scraping ----------
CARD_SEL = "main div[role='listitem'][componentkey^='update-card']"


def _expand_posts(page):
    for b in page.query_selector_all("button"):
        try:
            label = re.sub(r"\s+", " ", b.inner_text() or "").strip().lower()
            if label in {"… more", "... more", "see more", "…more"}:
                b.click(timeout=400)
        except Exception:
            pass


def _post_url(card):
    for a in card.query_selector_all("a[href]"):
        href = a.get_attribute("href") or ""
        m = re.search(r"activity(?:%3A|:)(\d+)", href)
        if m:
            return f"https://www.linkedin.com/feed/update/urn:li:activity:{m.group(1)}/"
    return ""


def scrape_roles(
    page,
    cfg,
    keywords,
    candidate,
    location="",
    employment_types=(),
    experience_level="",
    remote_preference="any",
    posting_date="any",
):
    query = build_query(
        keywords, location, employment_types, experience_level, remote_preference, hiring_posts=True
    )
    console.print(f"[cyan]Search query:[/] {query}")
    page.goto(
        build_url(keywords, location, employment_types, experience_level, remote_preference, posting_date),
        wait_until="domcontentloaded",
    )
    try:
        page.wait_for_selector(CARD_SEL, timeout=20000)
    except PlaywrightTimeoutError:
        console.print("[yellow]Search page loaded with no post cards.[/]")
    for _ in range(C.SCROLLS):
        page.mouse.wheel(0, 4000)
        time.sleep(1.5)
        _expand_posts(page)

    cards = page.query_selector_all(CARD_SEL)
    console.print(f"[cyan]{', '.join(keywords)}:[/] {len(cards)} post cards found")
    rows, seen = [], set()
    rejected_title = rejected_email = rejected_location = rejected_type = 0
    rejected_experience = rejected_remote = 0
    for card in cards:
        try:
            text = card.inner_text()
            title = matching_title(text, keywords)
            if not title:
                rejected_title += 1
                continue
            if not matches_location(text, location):
                rejected_location += 1
                continue
            if not matches_employment_type(text, employment_types):
                rejected_type += 1
                continue
            if not matches_experience_level(text, experience_level):
                rejected_experience += 1
                continue
            if not matches_remote_preference(text, remote_preference):
                rejected_remote += 1
                continue
            url = _post_url(card)
            emails = extract_emails(text, card)
            if not emails:
                rejected_email += 1
                continue
            if url and url in seen:
                continue
            seen.add(url)
            author = card.query_selector("a[href*='/in/'] span[aria-hidden='true'], a[href*='/in/']")
            name = (author.inner_text().split("\n")[0].strip() if author else "") or "there"
            for em in emails:
                rows.append({"recruiter_name": name, "recruiter_email": em, "role": title,
                             "candidate": candidate, "post_url": url,
                             "job_description": re.sub(r"\s+", " ", text)[:3000],
                             "email_sent_status": "mismatched_role" if domain_mismatch(text, cfg, keywords, title) else "pending",
                             "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")})
        except Exception as ex:
            console.print(f"[dim]skip card: {ex}[/]")
    console.print(
        f"[dim]Filtered out: {rejected_title} without a matching title, "
        f"{rejected_location} outside the selected location, "
        f"{rejected_type} without a selected employment type, "
        f"{rejected_experience} without the selected experience level, "
        f"{rejected_remote} without remote work, "
        f"{rejected_email} without an email.[/]"
    )
    console.print(f"[green]{', '.join(keywords)}: {len(rows)} valid recruiter records[/]")
    return rows


def _first_text(card, selectors):
    for selector in selectors:
        element = card.query_selector(selector)
        if element:
            text = re.sub(r"\s+", " ", element.inner_text() or "").strip()
            if text:
                return text
    return ""


def scrape_jobs(
    page,
    keywords,
    location="",
    employment_types=(),
    candidate="",
    original_role="",
    experience_level="",
    remote_preference="any",
    posting_date="any",
):
    query = " OR ".join(_quoted(keyword) for keyword in keywords)
    console.print(f"[cyan]LinkedIn Jobs query:[/] {query}")
    date_label = {
        "24h": "last 24 hours",
        "week": "last week",
        "month": "last month",
        "any": "any date",
    }[posting_date]
    console.print(
        f"[cyan]Jobs filters:[/] location={location or 'Any'}, "
        f"employment types={', '.join(employment_types) if employment_types else 'Any'}, "
        f"experience={experience_level or 'Any'}, remote={remote_preference}, posted={date_label}"
    )
    jobs_url = build_jobs_url(
        keywords, location, employment_types, experience_level, remote_preference, posting_date
    )
    console.print(f"[dim]LinkedIn Jobs search URL:[/] {jobs_url}")
    page.goto(jobs_url, wait_until="domcontentloaded")
    job_card_selector = "div.job-card-container"
    try:
        page.wait_for_selector(job_card_selector, timeout=20000)
    except PlaywrightTimeoutError:
        console.print("[yellow]Jobs page loaded with no job cards.[/]")
    for _ in range(C.SCROLLS):
        page.mouse.wheel(0, 3000)
        time.sleep(1)

    cards = page.query_selector_all(job_card_selector)
    if not cards:
        cards = page.query_selector_all("li.jobs-search-results__list-item")
    console.print(f"[cyan]LinkedIn Jobs:[/] {len(cards)} job cards found")
    rows, seen = [], set()
    for card in cards:
        try:
            text = card.inner_text()
            title_element = card.query_selector(
                "a.job-card-list__title, a.job-card-container__link, .job-card-list__title"
            )
            title = _first_text(card, [
                "a.job-card-list__title",
                "a.job-card-container__link",
                ".job-card-list__title",
            ])
            if not title:
                title = next(
                    (line.strip() for line in text.splitlines()
                     if title_matches_keywords(line.strip(), keywords)),
                    "",
                )
            if not title or not title_matches_keywords(title, keywords):
                continue
            company = _first_text(card, [
                ".artdeco-entity-lockup__subtitle",
                ".job-card-container__primary-description",
            ])
            job_location = _first_text(card, [
                ".job-card-container__metadata-item",
                ".artdeco-entity-lockup__caption",
            ])
            if location and not matches_location(job_location or text, location):
                continue
            href = title_element.get_attribute("href") if title_element else ""
            url = urllib.parse.urljoin("https://www.linkedin.com", href) if href else ""
            key = url or (title.casefold(), company.casefold(), job_location.casefold())
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "job_title": title,
                "company": company,
                "location": job_location,
                "job_url": url,
                "job_description": re.sub(r"\s+", " ", text)[:3000],
                "employment_type_filter": ", ".join(employment_types),
                "search_role": original_role,
                "candidate": candidate,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
        except Exception as ex:
            console.print(f"[dim]skip job card: {ex}[/]")
    console.print(f"[green]LinkedIn Jobs: {len(rows)} matching listings[/]")
    return rows
