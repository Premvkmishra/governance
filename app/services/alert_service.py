import logging
from datetime import datetime
import asyncpg
from app.services.ws_manager import manager as ws_manager

logger = logging.getLogger("sentinelai.alert_service")

class AlertService:
    async def create_alert(
        self,
        db_conn: asyncpg.Connection,
        request_id: str,
        agent_id: str,
        resource: str,
        risk_score: int,
        reason: str
    ) -> dict:
        """
        Create alert in alerts table if decision is BLOCK.
        """
        logger.info(f"AlertService: Evaluating alert creation for request {request_id}")
        
        resource_lower = resource.lower()
        if "payroll" in resource_lower:
            severity = "CRITICAL"
            title = "Critical Security Alert: Payroll Access Attempted"
        elif risk_score >= 90:
            severity = "CRITICAL"
            title = f"Critical Risk Alert (Score: {risk_score})"
        elif risk_score > 70:
            severity = "HIGH"
            title = f"High Risk Alert (Score: {risk_score})"
        elif risk_score > 50:
            severity = "MEDIUM"
            title = f"Medium Risk Alert (Score: {risk_score})"
        else:
            severity = "LOW"
            title = f"Low Risk Alert (Score: {risk_score})"

        description = f"Security block triggered for agent '{agent_id}' on resource '{resource}'. Risk score: {risk_score}. Reason: {reason}"

        try:
            await db_conn.execute(
                """
                INSERT INTO alerts (request_id, agent_id, severity, title, description, resolved)
                VALUES ($1, $2, $3, $4, $5, FALSE)
                """,
                request_id, agent_id, severity, title, description
            )
            logger.info(f"AlertService: Alert created successfully in DB (severity: {severity})")
            
            alert_data = {
                "request_id": request_id,
                "agent_id": agent_id,
                "severity": severity,
                "title": title,
                "description": description,
                "resolved": False,
                "created_at": datetime.now().isoformat()
            }
            # Broadcast live event
            await ws_manager.broadcast("New Alert", alert_data)
            return alert_data
        except Exception as e:
            logger.error(f"AlertService: Failed to create alert in DB: {e}")
            return {}
