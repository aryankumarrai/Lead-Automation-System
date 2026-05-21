import re


INDUSTRY_HINTS = {
    "tech": "Technology",
    "software": "Technology",
    "labs": "Technology",
    "ai": "Artificial Intelligence",
    "bank": "Finance",
    "finance": "Finance",
    "capital": "Finance",
    "health": "Healthcare",
    "pharma": "Healthcare",
    "media": "Media & Entertainment",
    "retail": "Retail",
    "shop": "Retail",
    "store": "Retail",
    "consult": "Consulting",
    "agency": "Marketing",
    "school": "Education",
    "edu": "Education",
    "university": "Education",
}

def enrich_logic(data: dict) -> dict:
    """
    Takes lead data and returns enriched company info.
    Uses the company name to guess industry intelligently.
    """
    company = data.get("company", "").lower()
    email = data.get("email", "")
    name = data.get("name", "")

    # --- Guess Industry ---
    industry = "General Business"  # default
    for keyword, industry_name in INDUSTRY_HINTS.items():
        if keyword in company:
            industry = industry_name
            break

    # --- Guess Company Size ---
    # We look at email domain — free emails = likely small/solo
    free_email_domains = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com"]
    email_domain = email.split("@")[-1] if "@" in email else ""

    if email_domain in free_email_domains:
        company_size = "1-10 (Freelancer/Solo)"
    elif "inc" in company or "corp" in company or "ltd" in company:
        company_size = "200-500"
    elif "labs" in company or "studio" in company:
        company_size = "10-50"
    else:
        company_size = "50-200"

    # --- Build LinkedIn URL guess ---
    # Sanitize company name for URL (remove special chars, replace spaces)
    company_slug = re.sub(r"[^a-z0-9\s]", "", company).strip().replace(" ", "-")
    linkedin_url = f"https://linkedin.com/company/{company_slug}" if company_slug else "N/A"

    return {
        "linkedin_url": linkedin_url,
        "company_size": company_size,
        "industry": industry
    }