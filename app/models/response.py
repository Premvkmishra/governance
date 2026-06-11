from pydantic import BaseModel
from typing import Optional, Any, List
from datetime import datetime

class GovernanceResponse(BaseModel):
    request_id: str
    decision: str
    risk_score: int
    reason: str
    data: Optional[Any] = None

class ActionResponse(BaseModel):
    success: bool
    message: str
    request_id: str

class AuditLogItem(BaseModel):
    id: str
    request_id: str
    agent_id: str
    agent_name: str
    action: str
    resource: str
    risk_score: int
    decision: str
    reason: Optional[str] = None
    created_at: datetime

class AlertItem(BaseModel):
    id: str
    request_id: Optional[str] = None
    agent_id: Optional[str] = None
    severity: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    resolved: Optional[bool] = None
    created_at: datetime

class StatsResponse(BaseModel):
    total_requests: int
    allowed_requests: int
    soft_blocked_requests: int
    blocked_requests: int
    critical_alerts: int

class AgentStatusItem(BaseModel):
    agent_name: str
    department: Optional[str] = None
    status: Optional[str] = None
    request_count: int
    last_activity: Optional[datetime] = None
