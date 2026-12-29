"""Registered client candidates + their search/filter profiles. Add new clients here."""
CLIENTS = {
    "sample": {
        "name": "Jane Doe", "email": "unknowngamer5383@gmail.com", "phone": "555-019-2834",
        "linkedin": "https://www.linkedin.com/in/janedoe", "location": "Dallas, TX", "relocation": "Yes",
        "work_auth": "H1B", "availability": "Immediate", "experience": "5+ Years",
        "lead_email": "",                                  # team lead (CC)
        "resume": "clients/sample_resume.docx",            # .docx or .pdf
    },
}
CANDIDATE_ROLES = {
    "sample": {
        "primary_role": "Java Developer",
        "search_roles": ["Java Developer"],
        "avoid_domains": ["qa", "sdet", "devops", "salesforce", "sap", "tester", "data scientist"],
    },
}
