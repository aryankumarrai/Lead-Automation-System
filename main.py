from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from models import Lead, Base
from sqlalchemy.orm import Session
from database import engine, SessionLocal
from schemas import LeadRequest, LeadResponse
from enrich import enrich_logic
from classify import classify_logic
from logger import get_logger

logger = get_logger(__name__)

Base.metadata.create_all(bind=engine)
logger.info("Database tables created/verified on startup.")

app = FastAPI(
    title="Lead Automation API",
    description="Processes, enriches, and classifies incoming leads using AI.",
    version="1.0.0"
)


# -------------------------------------------------------
# Global Error Handler
# -------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error. Please try again later."}
    )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def home():
    logger.info("Health check called.")
    return {"message": "Lead Automation API is running"}


@app.post("/enrich")
def enrich(data: dict):
    if not data.get("company"):
        logger.warning(f"Enrich called with missing company field.")
        raise HTTPException(status_code=400, detail="Missing required field: company")

    logger.info(f"Enriching lead for company: {data.get('company')}")
    result = enrich_logic(data)
    logger.info(f"Enrichment result: {result}")
    return result


@app.post("/classify")
def classify(data: dict):
    message = data.get("message", "")
    if not message.strip():
        logger.warning("Classify called with empty message.")
        raise HTTPException(status_code=400, detail="Missing required field: message")

    logger.info(f"Classifying message (first 60 chars): '{message[:60]}'")
    result = classify_logic(message)
    logger.info(f"Classification result: {result}")
    return result


@app.post("/process-lead")
def process_lead(data: LeadRequest, db: Session = Depends(get_db)):
    email = data.email
    logger.info(f"Processing lead for: {email}")

    # -------------------------------------------------------
    # Idempotency Check
    # -------------------------------------------------------
    existing = db.query(Lead).filter(Lead.email == email).first()
    if existing:
        logger.warning(f"Duplicate lead blocked for: {email}")
        return {
            "status": "duplicate",
            "message": "Lead already processed.",
            "email": existing.email,
            "intent": existing.intent,
            "industry": existing.industry,
        }

    enriched = enrich_logic(data.model_dump())
    logger.info(f"Enriched: {data.company} → {enriched['industry']}")

    classified = classify_logic(data.message)
    logger.info(f"Classified: intent={classified['intent']}, confidence={classified['confidence']}")

    db_lead = Lead(
        name=data.name,
        email=data.email,
        company=data.company,
        message=data.message,
        industry=enriched["industry"],
        company_size=enriched["company_size"],
        intent=classified["intent"],
        confidence=classified["confidence"]
    )
    db.add(db_lead)
    db.commit()
    db.refresh(db_lead)

    logger.info(f"Lead saved to DB: {email}")

    return {
        "status": "success",
        "message": "Lead processed successfully",
        "name": data.name,
        "email": data.email,
        "company": data.company,
        "message": data.message,
        "industry": enriched["industry"],
        "company_size": enriched["company_size"],
        "linkedin_url": enriched["linkedin_url"],
        "intent": classified["intent"],
        "confidence": classified["confidence"]
    }


# -------------------------------------------------------
# Async Endpoint (Celery + Redis)
# -------------------------------------------------------
@app.post("/process-lead-async")
def process_lead_async(data: LeadRequest):

    try:
        from celery_worker import process_lead_task
        task = process_lead_task.delay(data.model_dump())
        logger.info(f"Lead queued for background processing: {data.email} | task_id={task.id}")
        return {"status": "queued", "task_id": task.id}
    except Exception as e:
        logger.error(f"Failed to queue task: {e}")
        raise HTTPException(status_code=500, detail="Could not queue task. Is Redis running?")


@app.get("/task-status/{task_id}")
def get_task_status(task_id: str):
    """Check if an async task is done. Status: PENDING / SUCCESS / FAILURE"""
    try:
        from celery_worker import celery_app
        task = celery_app.AsyncResult(task_id)
        return {
            "task_id": task_id,
            "status": task.status,
            "result": task.result if task.ready() else None
        }
    except Exception as e:
        logger.error(f"Error checking task {task_id}: {e}")
        raise HTTPException(status_code=500, detail="Could not check task status.")


@app.get("/leads", response_model=list[LeadResponse])
def get_leads(db: Session = Depends(get_db)):
    leads = db.query(Lead).all()
    logger.info(f"GET /leads → returned {len(leads)} records.")
    return leads