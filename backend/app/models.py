"""Pydantic request and response schemas for the platform API."""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class CreateConversationRequest(BaseModel):
    title: Optional[str] = None
    user_name: str = "ops_user"
    role: str = "reporter"


class SendMessageRequest(BaseModel):
    message: str = Field(..., min_length=1)
    user_name: str = "ops_user"
    role: str = "reporter"


class PRReviewRequest(BaseModel):
    reviewer_name: str
    role: str
    comment: str = ""


class PRDApprovalRequest(BaseModel):
    approver_name: str
    role: str
    decision: str = Field(..., pattern="^(approved|changes_requested)$")
    comment: str = ""


class ResolveConflictRequest(BaseModel):
    resolver_name: str
    role: str
    winning_claim_id: Optional[int] = None
    resolution_note: str


class TicketValidationRequest(BaseModel):
    user_name: str
    role: str
    validated: bool
    feedback: str = ""


class FeedbackRequest(BaseModel):
    user_name: str
    role: str
    conversation_id: Optional[str] = None
    title: str
    correction: str
    tags: str = "ai_correction"


class KnowledgeDocRequest(BaseModel):
    user_name: str
    role: str
    doc_type: str = "business_rule"
    title: str
    content: str
    tags: str = ""


class UpdateTicketRequest(BaseModel):
    user_name: str
    role: str
    status: Optional[str] = None
    blocker_note: Optional[str] = None
    resolution_note: Optional[str] = None
