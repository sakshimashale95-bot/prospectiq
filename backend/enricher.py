"""
AI enrichment using Google Gemini API (free tier).
"""

import json
import re
import requests
from .scraper import scrape_relevant_pages, extract_emails_from_text, extract_phones_from_text

SYSTEM_PROMPT = """You are a precise B2B company research analyst.
You extract ONLY factual information explicitly stated in the provided website text.
You NEVER hallucinate, invent, or assume contact details, addresses, or services.
If a field is not found in the text, return "" (empty string) or [] (empty array).
Always respond with valid JSON only — no markdown, no explanation."""

EXTRACTION_PROMPT = """Analyze the following website content and extract a company profile.

WEBSITE URL: {url}

WEBSITE CONTENT:
{content}

ALSO EXTRACTED BY REGEX:
Emails found: {emails}
Phones found: {phones}

Return ONLY a valid JSON object with exactly these fields:
{{
  "website_name": "Short brand/site name as displayed on the site",
  "company_name": "Full legal or trading company name",
  "address": "Full physical address if stated, else \\"\\"",
  "mobile_number": "Primary phone/mobile number if stated, else \\"\\"",
  "mail": ["list", "of", "email", "addresses"],
  "core_service": "One sentence describing the primary service/product offered",
  "target_customer": "Who the company primarily serves (industry, company size, persona)",
  "probable_pain_point": "The most likely business challenge their customers face, inferred from services",
  "outreach_opener": "A 2-sentence personalised cold outreach opener referencing something specific from the site"
}}

STRICT RULES:
- Use ONLY information from the content above
- For mail: use the regex-extracted emails if confirmed on the site
- For mobile_number: use the first number from phones list if found, else ""
- For address: copy verbatim from site if present
- outreach_opener must mention the company name and a specific detail from their site
- Return ONLY the JSON object, nothing else"""


def enrich_with_ai(url: str, content: str, api_key: str) -> dict:
    """Call Gemini API with cleaned content, return parsed profile dict."""

    emails = extract_emails_from_text(content)
    phones = extract_phones_from_text(content)

    prompt = SYSTEM_PROMPT + "\n\n" + EXTRACTION_PROMPT.format(
        url=url,
        content=content[:12000],
        emails=", ".join(emails) if emails else "none found",
        phones=", ".join(phones) if phones else "none found",
    )

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-1.5-flash:generateContent?key={api_key}"
    )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 1200,
        }
    }

    resp = requests.post(endpoint, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    raw = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    raw = re.sub(r"```json|```", "", raw).strip()

    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            result = json.loads(match.group())
        else:
            raise ValueError(f"Could not parse JSON from AI response: {raw[:200]}")

    schema_defaults = {
        "website_name": "", "company_name": "", "address": "",
        "mobile_number": "", "mail": [], "core_service": "",
        "target_customer": "", "probable_pain_point": "", "outreach_opener": "",
    }
    for key, default in schema_defaults.items():
        if key not in result or result[key] is None:
            result[key] = default

    if isinstance(result["mail"], str):
        result["mail"] = [result["mail"]] if result["mail"] else []

    return result


def enrich_company(url: str, api_key: str) -> dict:
    """Full pipeline: scrape → clean → AI enrich → return profile."""
    content = scrape_relevant_pages(url)
    if not content:
        content = f"Could not retrieve content from {url}"
    return enrich_with_ai(url, content, api_key)
