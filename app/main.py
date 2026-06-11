import logging
from contextlib import asynccontextmanager
from typing import List
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

# Database & Config
from app.database import init_db_pool, close_db_pool, get_db
from app.config import settings

# Models
from app.models.request import AgentRequestInput, ApprovalInput, RejectionInput
from app.models.response import (
    GovernanceResponse, ActionResponse, AuditLogItem, AlertItem, 
    StatsResponse, AgentStatusItem
)

# Services
from app.services.intent_service import IntentAnalysisService
from app.services.risk_service import RiskScoringService
from app.services.policy_service import PolicyService
from app.services.decision_service import DecisionService
from app.services.access_service import ResourceAccessService
from app.services.audit_service import AuditService
from app.services.alert_service import AlertService
from app.services.email_service import EmailService
from app.services.ws_manager import manager as ws_manager
from app.services.governance import GovernanceService

# Logger configuration
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sentinelai.main")

# Instantiate Services (Singletons)
intent_service = IntentAnalysisService()
risk_service = RiskScoringService()
policy_service = PolicyService()
decision_service = DecisionService()
access_service = ResourceAccessService()
audit_service = AuditService()
alert_service = AlertService()
email_service = EmailService()

governance_service = GovernanceService(
    intent_service=intent_service,
    risk_service=risk_service,
    policy_service=policy_service,
    decision_service=decision_service,
    access_service=access_service,
    audit_service=audit_service,
    alert_service=alert_service,
    email_service=email_service
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB Pool
    logger.info("SentinelAI Backend starting up. Initializing PostgreSQL pool...")
    await init_db_pool()
    yield
    # Shutdown: Close DB Pool
    logger.info("SentinelAI Backend shutting down. Closing PostgreSQL pool...")
    await close_db_pool()

app = FastAPI(
    title="SentinelAI Governance Backend",
    description="SentinelAI is an AI Governance Platform that sits between AI agents and enterprise resources.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Configuration for external agent & dashboard access
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://secure-agent-view.lovable.app",
        "https://cogno-crew.lovable.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# WEBSOCKET ENGINE
# ==========================================
@app.websocket("/ws/dashboard")
async def websocket_dashboard(websocket: WebSocket):
    """
    WebSocket channel for the live admin dashboard streaming events.
    """
    await ws_manager.connect(websocket)
    try:
        # Loop to keep connection open and detect client disconnects
        while True:
            data = await websocket.receive_text()
            logger.debug(f"Received socket message: {data}")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket exception: {e}")
        ws_manager.disconnect(websocket)

# ==========================================
# MAIN API GOVERNANCE ROUTE
# ==========================================
@app.post("/api/v1/request", response_model=GovernanceResponse)
async def process_agent_request(payload: AgentRequestInput, db=Depends(get_db)):
    """
    Evaluates an AI agent request through the 10-step governance workflow.
    """
    logger.info(f"Received request from agent {payload.agent_id} targeting resource {payload.resource}")
    try:
        response = await governance_service.evaluate_request(db, payload)
        return response
    except Exception as e:
        logger.error(f"Error processing agent request: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal Governance Pipeline Error")

# ==========================================
# ADMINISTRATIVE APPROVAL FLOWS
# ==========================================
@app.post("/api/v1/approve", response_model=ActionResponse)
async def approve_request(payload: ApprovalInput, db=Depends(get_db)):
    """
    Approve a pending SOFT_BLOCK request, authorizing data return.
    """
    logger.info(f"Received admin approval for request {payload.request_id}")
    success = await audit_service.update_approval(db, payload.request_id, "APPROVED")
    if not success:
        raise HTTPException(status_code=404, detail="Approval request not found or state update failed")
    
    return ActionResponse(
        success=True,
        message="Request has been successfully approved.",
        request_id=payload.request_id
    )

@app.post("/api/v1/reject", response_model=ActionResponse)
async def reject_request(payload: RejectionInput, db=Depends(get_db)):
    """
    Reject a pending SOFT_BLOCK request, finalizing block status.
    """
    logger.info(f"Received admin rejection for request {payload.request_id}")
    success = await audit_service.update_approval(db, payload.request_id, "REJECTED")
    if not success:
        raise HTTPException(status_code=404, detail="Approval request not found or state update failed")
        
    return ActionResponse(
        success=True,
        message="Request has been successfully rejected.",
        request_id=payload.request_id
    )

# ==========================================
# AUDIT LOGS, ALERTS, STATS, & AGENTS
# ==========================================
@app.get("/api/v1/logs", response_model=List[AuditLogItem])
async def get_audit_logs(db=Depends(get_db)):
    """
    Fetch the latest audit logs, newest first.
    """
    try:
        rows = await db.fetch("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 100")
        result = []
        for r in rows:
            result.append(AuditLogItem(
                id=str(r["id"]),
                request_id=r["request_id"],
                agent_id=r["agent_id"],
                agent_name=r["agent_name"],
                action=r["action"],
                resource=r["resource"],
                risk_score=r["risk_score"],
                decision=r["decision"],
                reason=r["reason"],
                created_at=r["created_at"]
            ))
        return result
    except Exception as e:
        logger.error(f"Error fetching audit logs: {e}")
        raise HTTPException(status_code=500, detail="Database query error")

@app.get("/api/v1/alerts", response_model=List[AlertItem])
async def get_active_alerts(db=Depends(get_db)):
    """
    Fetch active, unresolved security alerts.
    """
    try:
        rows = await db.fetch("SELECT * FROM alerts WHERE resolved = FALSE ORDER BY created_at DESC")
        result = []
        for r in rows:
            result.append(AlertItem(
                id=str(r["id"]),
                request_id=r["request_id"],
                agent_id=r["agent_id"],
                severity=r["severity"],
                title=r["title"],
                description=r["description"],
                resolved=r["resolved"],
                created_at=r["created_at"]
            ))
        return result
    except Exception as e:
        logger.error(f"Error fetching active alerts: {e}")
        raise HTTPException(status_code=500, detail="Database query error")

@app.get("/api/v1/stats", response_model=StatsResponse)
async def get_dashboard_stats(db=Depends(get_db)):
    """
    Retrieve aggregated platform metrics for the dashboard.
    """
    try:
        row = await db.fetchrow(
            """
            SELECT 
                (SELECT COUNT(*) FROM requests)::int as total,
                (SELECT COUNT(*) FROM requests WHERE status = 'ALLOW' OR status = 'APPROVED')::int as allowed,
                (SELECT COUNT(*) FROM requests WHERE status = 'SOFT_BLOCK' OR status = 'PENDING')::int as soft_blocked,
                (SELECT COUNT(*) FROM requests WHERE status = 'BLOCK' OR status = 'REJECTED')::int as blocked,
                (SELECT COUNT(*) FROM alerts WHERE severity = 'CRITICAL')::int as critical
            """
        )
        return StatsResponse(
            total_requests=row["total"] or 0,
            allowed_requests=row["allowed"] or 0,
            soft_blocked_requests=row["soft_blocked"] or 0,
            blocked_requests=row["blocked"] or 0,
            critical_alerts=row["critical"] or 0
        )
    except Exception as e:
        logger.error(f"Error fetching aggregated stats: {e}")
        raise HTTPException(status_code=500, detail="Database query error")

@app.get("/api/v1/agents", response_model=List[AgentStatusItem])
async def get_agent_activity_summary(db=Depends(get_db)):
    """
    Fetch summary list of registered AI agents with their status, volume, and last activity.
    """
    try:
        rows = await db.fetch(
            """
            SELECT 
                a.agent_name,
                a.department,
                a.status,
                COALESCE(COUNT(r.id), 0)::int as request_count,
                MAX(r.created_at) as last_activity
            FROM agents a
            LEFT JOIN requests r ON a.agent_id = r.agent_id
            GROUP BY a.agent_id, a.agent_name, a.department, a.status
            ORDER BY a.agent_name
            """
        )
        result = []
        for r in rows:
            result.append(AgentStatusItem(
                agent_name=r["agent_name"],
                department=r["department"],
                status=r["status"],
                request_count=r["request_count"],
                last_activity=r["last_activity"]
            ))
        return result
    except Exception as e:
        logger.error(f"Error fetching agent summaries: {e}")
        raise HTTPException(status_code=500, detail="Database query error")
