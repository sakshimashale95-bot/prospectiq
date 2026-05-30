# ProspectIQ — Prospect Research Agent
Hackathon submission using **Google Gemini API (free)**

## Local Run
```
pip install -r requirements.txt
set GEMINI_API_KEY=AIzaSy...YOUR_KEY   # Windows
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Open http://localhost:8000

## Render Deployment
- Build: `pip install -r requirements.txt`
- Start: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- Env var: `GEMINI_API_KEY = AIzaSy...YOUR_KEY`

## APIs
- POST /enrich  → `{"url": "https://...", "website_name": "Label"}`
- GET /results  → all enriched profiles
