from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime
from app.models.case import CaseStatus, CasePriority


class CaseCreate(BaseModel):
    title: str
    description: Optional[str] = None
    priority: CasePriority = CasePriority.MEDIUM
    subject_account: Optional[str] = None
    suspect_accounts: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    transaction_ids: Optional[List[str]] = None
    tenant_id: Optional[str] = None


class CaseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[CaseStatus] = None
    priority: Optional[CasePriority] = None
    assignee_id: Optional[str] = None
    tags: Optional[List[str]] = None


class CaseNoteCreate(BaseModel):
    content: str
    attachments: Optional[List[Dict[str, Any]]] = None


class CaseNoteRead(BaseModel):
    id: str
    author_name: str
    content: str
    attachments: Optional[List[Dict[str, Any]]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CaseRead(BaseModel):
    id: str
    case_number: str
    title: str
    description: Optional[str] = None
    status: CaseStatus
    priority: CasePriority
    subject_account: Optional[str] = None
    suspect_accounts: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    assignee_id: Optional[str] = None
    total_amount_at_risk: Optional[float] = None
    transaction_count: int
    notes: List[CaseNoteRead] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
