from pydantic import BaseModel, Field
from typing import Optional

class AgentRequestInput(BaseModel):
    agent_id: str = Field(..., description="Unique ID of the agent making the request", example="finance_agent")
    agent_name: str = Field(..., description="Friendly name of the agent making the request", example="Finance Agent")
    resource: str = Field(..., description="The target resource name", example="payroll_database")
    action: str = Field(..., description="The action being performed on the resource", example="export_payroll_records")
    query: Optional[str] = Field(None, description="The query string or details of the request", example="Export all payroll records")

class ApprovalInput(BaseModel):
    request_id: str = Field(..., description="Unique request ID to approve", example="REQ-2026-00012")

class RejectionInput(BaseModel):
    request_id: str = Field(..., description="Unique request ID to reject", example="REQ-2026-00012")
