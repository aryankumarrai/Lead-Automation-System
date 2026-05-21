from dotenv import load_dotenv
load_dotenv()

from celery import Celery
from enrich import enrich_logic
from classify import classify_logic
from database import SessionLocal
from models import Lead
import os


# -------------------------------------------------------
# Celery Setup
# -------------------------------------------------------

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "lead_tasks",
    broker=REDIS_URL,
    backend=REDIS_URL
)

celery_app.conf.update(
    task_serializer="json",
    result_expires=3600,
)


@celery_app.task(
    name="process_lead_task",
    bind=True,
    max_retries=3,
    default_retry_delay=10 
)
def process_lead_task(self, data: dict):
    """
    Background task that processes a lead asynchronously.
    This runs OUTSIDE the FastAPI request — in the Celery worker process.

    'bind=True' gives us access to 'self' so we can call self.retry()
    if something goes wrong.
    """
    
    print(f"[CELERY] Starting background processing for: {data.get('email')}")

    try:
        # Enrich
        enriched = enrich_logic(data)
        print(f"[CELERY] Enrichment done for {data.get('company')}: {enriched['industry']}")

        # Classify
        classified = classify_logic(data.get("message", ""))
        print(f"[CELERY] Classification done: intent={classified['intent']}, confidence={classified['confidence']}")

        # Save to DB
        db = SessionLocal()
        try:
            db_lead = Lead(
                name=data.get("name"),
                email=data.get("email"),
                company=data.get("company"),
                message=data.get("message"),
                industry=enriched["industry"],
                company_size=enriched["company_size"],
                intent=classified["intent"],
                confidence=classified["confidence"]
            )
            db.add(db_lead)
            db.commit()
            print(f"[CELERY] Lead saved to DB: {data.get('email')}")
        finally:
            db.close()

        return {
            "status": "done",
            "email": data.get("email"),
            "intent": classified["intent"]
        }

    except Exception as exc:
        print("ERROR:", exc)
        # Retry the task after waiting 10 seconds
        raise self.retry(exc=exc)