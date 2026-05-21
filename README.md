# Lead Automation System 🤖

An AI-powered lead processing system that automatically enriches, classifies, and stores incoming leads — built with **FastAPI**, **Gemini AI**, **n8n**, and **Celery + Redis**.

---

## What It Does

When a lead comes in through a webhook (e.g. from a contact form or CRM):

1. **Validates** all required fields before doing anything
2. **Enriches** the lead with company info — industry, estimated size, LinkedIn URL
3. **Classifies intent** using Gemini AI — is this a sales enquiry, support request, or general message?
4. **Blocks duplicates** — same email coming in twice won't create a duplicate record
5. **Saves** everything to a PostgreSQL database
6. **Notifies** via Slack when a new lead is successfully processed
7. **Logs** every step with timestamps so you can trace exactly what happened

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend API | Python, FastAPI |
| AI Classification | Google Gemini API |
| Database | PostgreSQL + SQLAlchemy |
| Async Queue | Celery + Redis |
| Workflow Automation | n8n |
| Validation | Pydantic v2 |
| Logging | Python `logging` module |

---

## Project Structure

```
lead-pipeline/
├── main.py              # FastAPI app — all API endpoints
├── models.py            # SQLAlchemy DB model (Lead table)
├── schemas.py           # Pydantic request/response schemas
├── database.py          # DB engine + session setup
├── logger.py            # Centralized logging config
├── celery_worker.py     # Celery app + async task
├── classify.py          # Gemini AI classification logic
├── enrich.py            # Company enrichment logic
├── n8n-workflow.json    # n8n workflow — import this directly
├── requirements.txt     # Python dependencies
├── .env.example         # Example environment variables
└── README.md
```

---

## Setup

### 1. Clone and create virtual environment

```bash
git clone https://github.com/aryankumarrai/Lead-Automation-System.git
cd lead-pipeline

python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Set up environment variables

Copy `.env.example` to `.env` and fill in your values:

```env
# PostgreSQL — or use sqlite:///./leads.db for local testing
DATABASE_URL=postgresql://username:password@localhost/leads_db

# Gemini API key — get one free at https://aistudio.google.com/apikey
GEMINI_API_KEY=your-gemini-api-key-here

# Redis (default works if Redis is running locally)
REDIS_URL=redis://localhost:6379/0

# DEBUG / INFO / WARNING / ERROR
LOG_LEVEL=INFO
```

### 4. Start Redis

Run Redis via Docker:

```bash
docker run -d --name redis -p 6379:6379 redis:alpine
```

To stop/start it later:

```bash
docker stop redis
docker start redis
```

---

## Running

### Terminal 1 — API server

```bash
uvicorn main:app --reload
```

- API: `http://localhost:8000`
- Interactive docs: `http://localhost:8000/docs`

### Terminal 2 — Celery worker (for async endpoint)

```bash
docker run -d --name celery-worker \
  --network host \
  -e REDIS_URL=redis://localhost:6379/0 \
  -e GEMINI_API_KEY=your-gemini-api-key-here \
  -e DATABASE_URL=your-database-url-here \
  -v $(pwd):/app -w /app \
  python:3.11-slim sh -c "pip install -r requirements.txt -q && celery -A celery_worker worker --loglevel=info"
```

To stop/start it later:

```bash
docker stop celery-worker
docker start celery-worker
```

> Only needed if you're using `/process-lead-async`. The regular `/process-lead` works without it.

---

## API Reference

### `GET /`
Health check.

```json
{ "message": "Lead Automation API is running" }
```

---

### `POST /enrich`
Returns enriched company data based on the lead's info.

**Request:**
```json
{
  "name": "John Doe",
  "email": "john@acmeinc.com",
  "company": "Acme Inc"
}
```

**Response:**
```json
{
  "linkedin_url": "https://linkedin.com/company/acme-inc",
  "company_size": "200-500",
  "industry": "General Business"
}
```

---

### `POST /classify`
Classifies the intent of a message using Gemini AI.

**Request:**
```json
{ "message": "I'd like to know about your pricing plans" }
```

**Response:**
```json
{
  "intent": "sales_enquiry",
  "confidence": 0.94
}
```

| Intent | Meaning |
|--------|---------|
| `sales_enquiry` | Interested in pricing, demos, or buying |
| `support_request` | Has a bug, problem, or technical issue |
| `general` | General question or just exploring |

If Gemini is unavailable, falls back to keyword matching automatically.

---

### `POST /process-lead`
Main endpoint — runs the full pipeline synchronously.

**Request:**
```json
{
  "name": "Jane Smith",
  "email": "jane@techstartup.com",
  "company": "TechStartup Labs",
  "message": "Hi, I'm having trouble with the API integration"
}
```

**Response (new lead):**
```json
{
  "status": "success",
  "name": "Jane Smith",
  "email": "jane@techstartup.com",
  "company": "TechStartup Labs",
  "industry": "Technology",
  "company_size": "10-50",
  "linkedin_url": "https://linkedin.com/company/techstartup-labs",
  "intent": "support_request",
  "confidence": 0.91
}
```

**Response (duplicate email):**
```json
{
  "status": "duplicate",
  "message": "Lead already processed.",
  "email": "jane@techstartup.com",
  "intent": "support_request",
  "industry": "Technology"
}
```

---

### `POST /process-lead-async`
Same as above but non-blocking. Returns a `task_id` immediately and processes in the background via Celery.

**Response:**
```json
{
  "status": "queued",
  "task_id": "abc123-def456-..."
}
```

---

### `GET /task-status/{task_id}`
Check the result of an async task.

```json
{
  "task_id": "abc123-...",
  "status": "SUCCESS",
  "result": { "status": "done", "email": "jane@techstartup.com", "intent": "support_request" }
}
```

Possible statuses: `PENDING` → `SUCCESS` / `FAILURE` / `RETRY`

---

### `GET /leads`
Returns all leads stored in the database.

---

## n8n Workflow

Import `n8n-workflow.json` into your n8n instance to get the full workflow instantly.

### Flow

```
Webhook → if-invalid-details → /process-lead → if-not-duplicate → Slack notification
              ↓ (false)                              ↓ (false)
          Stop and Error                         Stop and Error
```

### Node Breakdown

| Node | What It Does |
|------|-------------|
| **Webhook** | Receives the incoming lead JSON via POST |
| **if-invalid-details** | Checks all required fields exist; blocks empty/invalid leads |
| **/process-lead** | HTTP POST to FastAPI — enriches, classifies, saves to DB |
| **if-not-duplicate** | Checks the API response `status` — passes only `"success"`, stops on `"duplicate"` |
| **Slack /lead-notification** | Sends a Slack message with the lead's name, company, and classified intent |
| **Stop and Error** | Terminates the workflow cleanly on validation failure or duplicate |

### Retry Strategy
Set **Retry on Fail → 3 attempts** on the `/process-lead` HTTP node. If the API is temporarily unavailable, n8n retries automatically. The idempotency check on the backend ensures that even if a retry succeeds after a partial failure, the lead is never saved twice.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      n8n Workflow                        │
│                                                          │
│  Webhook → Validate → /process-lead → Check → Slack     │
└────────────────────────┬────────────────────────────────┘
                         │ POST /process-lead
                         ▼
┌─────────────────────────────────────────────────────────┐
│                    FastAPI Backend                       │
│                                                          │
│   Idempotency check (email already exists?) ─→ return   │
│          │                                               │
│   ┌──────▼──────┐        ┌──────────────────────┐       │
│   │   Enrich    │        │   Classify (Gemini)   │       │
│   │  company →  │        │   message → intent    │       │
│   │  industry,  │        │   + confidence score  │       │
│   │  size, URL  │        │   (keyword fallback)  │       │
│   └──────┬──────┘        └──────────┬───────────┘       │
│          └──────────┬───────────────┘                    │
│                     ▼                                    │
│              Save to Database                            │
└──────────────────────────────────────────────────────────┘
          │                          │
┌─────────▼──────────┐   ┌──────────▼──────────┐
│    PostgreSQL DB    │   │    Redis + Celery    │
│   (lead records)   │   │   (async job queue)  │
└────────────────────┘   └─────────────────────┘
```

---

## Reliability & Scale

### Handling high volume

The default `/process-lead` is synchronous — fine for moderate traffic. For high volume, use `/process-lead-async`:

- n8n POSTs the lead → API queues it in Redis → returns `task_id` instantly
- Celery workers process jobs in parallel in the background
- Scale workers independently: `celery -A celery_worker worker --concurrency=4`

### Built-in reliability features

| Problem | How it's handled |
|---------|-----------------|
| Same lead submitted twice | Idempotency check on email — returns existing record |
| Gemini API goes down | Auto-fallback to keyword-based classification |
| Task fails mid-way | Celery retries up to 3 times with 10s delay |
| Bad request payload | Pydantic returns `400` with a clear error message |
| Unexpected server crash | Global exception handler logs full traceback, returns clean `500` |

### Logging

Every request is logged with a timestamp, level, and source file:

```
2024-01-15 10:30:45 | INFO    | main     | Processing lead for: john@acme.com
2024-01-15 10:30:46 | INFO    | main     | Enriched: Acme Inc → Technology
2024-01-15 10:30:47 | INFO    | main     | Classified: intent=sales_enquiry, confidence=0.92
2024-01-15 10:30:47 | WARNING | main     | Duplicate lead blocked for: john@acme.com
2024-01-15 10:30:47 | ERROR   | main     | Unhandled error on /process-lead: ...
```

Set `LOG_LEVEL=WARNING` in `.env` for production to reduce log noise.