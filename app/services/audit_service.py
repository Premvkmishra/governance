import logging
from datetime import datetime
import asyncpg
from app.services.ws_manager import manager as ws_manager

logger = logging.getLogger("sentinelai.audit_service")

class AuditService:
    async def log_request(
        self,
        db_conn: asyncpg.Connection,
        request_id: str,
        agent_id: str,
        action: str,
        resource: str,
        query: str,
        status: str
    ):
        """
        Store request inside the requests table.
        """
        logger.info(f"AuditService: Logging request {request_id} to requests table")
        try:
            await db_conn.execute(
                """
                INSERT INTO requests (request_id, agent_id, action, resource, query, status)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                request_id, agent_id, action, resource, query, status
            )
            # Broadcast live event
            await ws_manager.broadcast("New Request", {
                "request_id": request_id,
                "agent_id": agent_id,
                "action": action,
                "resource": resource,
                "query": query,
                "status": status,
                "created_at": datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"AuditService: Failed to log request: {e}")

    async def log_audit(
        self,
        db_conn: asyncpg.Connection,
        request_id: str,
        agent_id: str,
        agent_name: str,
        action: str,
        resource: str,
        risk_score: int,
        decision: str,
        reason: str
    ):
        """
        Store audit log inside the audit_logs table.
        """
        logger.info(f"AuditService: Logging audit {request_id} to audit_logs table")
        try:
            await db_conn.execute(
                """
                INSERT INTO audit_logs (request_id, agent_id, agent_name, action, resource, risk_score, decision, reason)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                request_id, agent_id, agent_name, action, resource, risk_score, decision, reason
            )
            # Broadcast live event
            await ws_manager.broadcast("New Log", {
                "request_id": request_id,
                "agent_id": agent_id,
                "agent_name": agent_name,
                "action": action,
                "resource": resource,
                "risk_score": risk_score,
                "decision": decision,
                "reason": reason,
                "created_at": datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"AuditService: Failed to log audit: {e}")

    async def create_approval_request(
        self,
        db_conn: asyncpg.Connection,
        request_id: str,
        agent_id: str,
        action: str,
        resource: str
    ):
        """
        Create a pending approval request inside approval_requests table.
        """
        logger.info(f"AuditService: Creating pending approval request for {request_id}")
        try:
            await db_conn.execute(
                """
                INSERT INTO approval_requests (request_id, agent_id, action, resource, status)
                VALUES ($1, $2, $3, $4, 'PENDING')
                """,
                request_id, agent_id, action, resource
            )
            # Broadcast live event
            await ws_manager.broadcast("Approval Update", {
                "request_id": request_id,
                "agent_id": agent_id,
                "action": action,
                "resource": resource,
                "status": "PENDING",
                "created_at": datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"AuditService: Failed to create approval request: {e}")

    async def update_approval(
        self,
        db_conn: asyncpg.Connection,
        request_id: str,
        status: str,  # APPROVED or REJECTED
        approved_by: str = "admin_operator"
    ) -> bool:
        """
        Update the approval request status, main request status, and audit log decision.
        """
        logger.info(f"AuditService: Resolving approval request {request_id} as {status}")
        try:
            now = datetime.now()
            # 1. Update approval_requests table
            res = await db_conn.execute(
                """
                UPDATE approval_requests
                SET status = $1, approved_by = $2, approved_at = $3
                WHERE request_id = $4
                """,
                status, approved_by, now, request_id
            )
            
            if "UPDATE 0" in res:
                logger.warning(f"AuditService: No approval request found with ID {request_id}")
                return False

            # 2. Update requests table status
            await db_conn.execute(
                """
                UPDATE requests
                SET status = $1
                WHERE request_id = $2
                """,
                status, request_id
            )

            # 3. Update audit_logs decision
            new_decision = "ALLOW" if status == "APPROVED" else "BLOCK"
            reason_suffix = f" (Human Review: {status})"
            await db_conn.execute(
                """
                UPDATE audit_logs
                SET decision = $1, reason = reason || $2
                WHERE request_id = $3
                """,
                new_decision, reason_suffix, request_id
            )

            # 4. Broadcast live events
            await ws_manager.broadcast("Approval Update", {
                "request_id": request_id,
                "status": status,
                "approved_by": approved_by,
                "approved_at": now.isoformat()
            })
            
            await ws_manager.broadcast("Decision Update", {
                "request_id": request_id,
                "decision": new_decision,
                "reason": f"Request {request_id} has been {status} by human administrator."
            })
            
            return True
        except Exception as e:
            logger.error(f"AuditService: Failed to resolve approval request: {e}")
            return False
