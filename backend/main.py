"""
FastAPI backend — POST /enrich  |  GET /results  |  GET / (frontend)
Uses GEMINI_API_KEY environment variable.
"""

import json
import os
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .enricher import enrich_company

RESULTS_FILE = Path("results.json")
API_KEY = os.getenv("GEMINI_API_KEY", "")
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

app = FastAPI(title="ProspectIQ — Prospect Research API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_results() -> list:
    if RESULTS_FILE.exists():
        try:
            return json.loads(RESULTS_FILE.read_text())
        except Exception:
            return []
    return []


def _save_results(data: list) -> None:
    RESULTS_FILE.write_text(json.dumps(data, indent=2))


class EnrichRequest(BaseModel):
    url: str
    website_name: str = ""


class CompanyProfile(BaseModel):
    website_name: str
    company_name: str
    address: str
    mobile_number: str
    mail: List[str]
    core_service: str
    target_customer: str
    probable_pain_point: str
    outreach_opener: str


@app.post("/enrich", response_model=CompanyProfile)
def enrich(req: EnrichRequest):
    if not API_KEY:
        raise HTTPException(500, "GEMINI_API_KEY not configured on server.")
    if not req.url.startswith("http"):
        raise HTTPException(400, "URL must start with http:// or https://")
    try:
        profile = enrich_company(req.url, API_KEY)
    except Exception as exc:
        raise HTTPException(500, f"Enrichment failed: {str(exc)}")

    if req.website_name:
        profile["website_name"] = req.website_name

    results = _load_results()
    existing_urls = [r.get("_url", "") for r in results]
    profile["_url"] = req.url
    if req.url in existing_urls:
        results[existing_urls.index(req.url)] = profile
    else:
        results.append(profile)
    _save_results(results)
    return profile


@app.get("/results")
def get_results():
    results = _load_results()
    return [{k: v for k, v in r.items() if k != "_url"} for r in results]


@app.get("/health")
def health():
    return {"status": "ok", "ai": "gemini-1.5-flash"}


@app.get("/")
def serve_index():
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "API running. Use /enrich and /results."}
