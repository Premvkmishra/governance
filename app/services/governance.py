import logging
from datetime import datetime
import asyncpg
from typing import Dict, Any

from app.models.request import AgentRequestInput
from app.models.response import GovernanceResponse
from app.services.intent_service import IntentAnalysisService
from app.services.risk_service import RiskScoringService
from app.services.policy_service import PolicyService
from app.services.decision_service import DecisionService
from app.services.access_service import ResourceAccessService
from app.services.audit_service import AuditService
from app.services.alert_service import AlertService
from app.services.email_service import EmailService
from app.services.ws_manager import manager as ws_manager

logger = logging.getLogger("sentinelai.governance")

class GovernanceService:
    def __init__(
        self,
        intent_service: IntentAnalysisService,
        risk_service: RiskScoringService,
        policy_service: PolicyService,
        decision_service: DecisionService,
        access_service: ResourceAccessService,
        audit_service: AuditService,
        alert_service: AlertService,
        email_service: EmailService
    ):
        self.intent_service = intent_service
        self.risk_service = risk_service
        self.policy_service = policy_service
        self.decision_service = decision_service
        self.access_service = access_service
        self.audit_service = audit_service
        self.alert_service = alert_service
        self.email_service = email_service

    async def evaluate_request(
        self,
        db_conn: asyncpg.Connection,
        request_input: AgentRequestInput
    ) -> GovernanceResponse:
        """
        Coordinates the entire 10-step SentinelAI governance pipeline.
        """
        now = datetime.now()
        year = now.year

        # Step 1: Generate unique request ID and store in requests table
        # We query the current count of requests for this year to generate an incremental sequence
        count_query = "SELECT COUNT(*) FROM requests WHERE request_id LIKE $1"
        cnt = await db_conn.fetchval(count_query, f"REQ-{year}-%")
        request_id = f"REQ-{year}-{(cnt + 1):05d}"
        
        logger.info(f"Generated request ID: {request_id} for agent request.")

        # Store initial request in database (with status PENDING until evaluated)
        await self.audit_service.log_request(
            db_conn=db_conn,
            request_id=request_id,
            agent_id=request_input.agent_id,
            action=request_input.action,
            resource=request_input.resource,
            query=request_input.query,
            status="PENDING"
        )

        # Step 2: INTENT ANALYSIS ENGINE (Groq)
        intent_analysis = await self.intent_service.analyze_intent(
            agent_id=request_input.agent_id,
            agent_name=request_input.agent_name,
            resource=request_input.resource,
            action=request_input.action,
            query=request_input.query
        )
        logger.info(f"Intent Analysis Result: {intent_analysis}")

        # Step 4: PERMISSION ENGINE (Policy check)
        policy_result = self.policy_service.evaluate_policy(
            agent_id=request_input.agent_id,
            resource=request_input.resource,
            action=request_input.action,
            query=request_input.query
        )
        logger.info(f"Permission Policy Result: {policy_result}")

        # Step 3: RISK SCORING ENGINE
        risk_score = self.risk_service.calculate_risk(
            agent_id=request_input.agent_id,
            resource=request_input.resource,
            action=request_input.action,
            query=request_input.query,
            is_unauthorized=policy_result["is_unauthorized"]
        )

        # Step 5: DECISION ENGINE
        decision = self.decision_service.make_decision(
            risk_score=risk_score,
            is_restricted=policy_result["is_restricted"],
            requires_approval=policy_result["requires_approval"]
        )
        logger.info(f"Governance Decision: {decision}")

        # Step 6: RESOURCE ACCESS ENGINE (Only if decision is ALLOW)
        data = None
        if decision == "ALLOW":
            data = await self.access_service.fetch_resource_data(
                db_conn=db_conn,
                resource=request_input.resource
            )

        # Update request status in DB to the evaluated decision
        await db_conn.execute(
            "UPDATE requests SET status = $1 WHERE request_id = $2",
            decision, request_id
        )

        # Step 7: AUDIT ENGINE (Audits every request)
        reason = f"{policy_result['reason']} | Intent Sensitivity: {intent_analysis['sensitivity'].upper()} - {intent_analysis['explanation']}"
        await self.audit_service.log_audit(
            db_conn=db_conn,
            request_id=request_id,
            agent_id=request_input.agent_id,
            agent_name=request_input.agent_name,
            action=request_input.action,
            resource=request_input.resource,
            risk_score=risk_score,
            decision=decision,
            reason=reason
        )

        # Step 8 & 9: ALERT & EMAIL ENGINE (Only if decision is BLOCK)
        if decision == "BLOCK":
            await self.alert_service.create_alert(
                db_conn=db_conn,
                request_id=request_id,
                agent_id=request_input.agent_id,
                resource=request_input.resource,
                risk_score=risk_score,
                reason=reason
            )

            await self.email_service.send_security_alert(
                db_conn=db_conn,
                request_id=request_id,
                agent_id=request_input.agent_id,
                action=request_input.action,
                resource=request_input.resource,
                risk_score=risk_score,
                reason=reason,
                timestamp=now.isoformat()
            )

        # SOFT_BLOCK FLOW: Create approval_request inside DB
        if decision == "SOFT_BLOCK":
            await self.audit_service.create_approval_request(
                db_conn=db_conn,
                request_id=request_id,
                agent_id=request_input.agent_id,
                action=request_input.action,
                resource=request_input.resource
            )

        # Broadcast live decision updates to dashboard
        await ws_manager.broadcast("Decision Update", {
            "request_id": request_id,
            "decision": decision,
            "risk_score": risk_score,
            "reason": reason
        })

        return GovernanceResponse(
            request_id=request_id,
            decision=decision,
            risk_score=risk_score,
            reason=reason,
            data=data
        )
