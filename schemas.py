from pydantic import BaseModel, EmailStr
from datetime import datetime


class LeadRequest(BaseModel):
    name: str
    email: EmailStr
    company: str
    message: str


class LeadResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    company: str
    message: str
    industry: str
    company_size: str
    intent: str
    confidence: float
    created_at: datetime

    class Config:
        from_attributes = True