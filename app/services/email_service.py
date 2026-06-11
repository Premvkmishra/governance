import logging
from email.mime.text import MIMEText
import aiosmtplib
import asyncpg
from app.config import settings

logger = logging.getLogger("sentinelai.email_service")

class EmailService:
    async def send_security_alert(
        self,
        db_conn: asyncpg.Connection,
        request_id: str,
        agent_id: str,
        action: str,
        resource: str,
        risk_score: int,
        reason: str,
        timestamp: str
    ):
        """
        Send SMTP security alert for BLOCK decisions and store the outcome in notification_logs.
        """
        logger.info(f"EmailService: Preparing security alert email for request {request_id}")

        recipient = settings.ADMIN_EMAIL
        subject = "🚨 SentinelAI Security Alert"
        
        body = (
            f"SentinelAI Governance Policy blocked an AI Agent action.\n\n"
            f"Request Details:\n"
            f"----------------------------------------\n"
            f"Request ID:  {request_id}\n"
            f"Agent:       {agent_id}\n"
            f"Action:      {action}\n"
            f"Resource:    {resource}\n"
            f"Risk Score:  {risk_score}/100\n"
            f"Reason:      {reason}\n"
            f"Timestamp:   {timestamp}\n"
            f"----------------------------------------\n\n"
            f"Please review this alert in the SentinelAI Dashboard immediately.\n"
        )

        message = MIMEText(body)
        message["From"] = settings.SMTP_USER or "no-reply@sentinelai.io"
        message["To"] = recipient
        message["Subject"] = subject

        delivery_status = "DELIVERED"
        
        # Only try to send if we have a configured SMTP host that isn't a placeholder
        if settings.SMTP_HOST and "dummy" not in settings.SMTP_HOST.lower() and "mailtrap" not in settings.SMTP_HOST.lower():
            try:
                logger.info(f"EmailService: Attempting to send email via SMTP to {recipient}")
                use_tls = settings.SMTP_PORT == 465
                
                smtp_client = aiosmtplib.SMTP(
                    hostname=settings.SMTP_HOST,
                    port=settings.SMTP_PORT,
                    use_tls=use_tls
                )
                
                await smtp_client.connect()
                
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    if settings.SMTP_PORT == 587:
                        await smtp_client.starttls()
                    await smtp_client.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                    
                await smtp_client.send_message(message)
                await smtp_client.quit()
                logger.info(f"EmailService: Email successfully sent to {recipient}")
            except Exception as e:
                logger.error(f"EmailService: SMTP transmission failed: {e}")
                delivery_status = "FAILED"
        else:
            logger.info("EmailService: SMTP credentials are placeholders or not configured. Simulating delivery.")
            delivery_status = "SIMULATED_DELIVERY"

        # Store email event in notification_logs table
        try:
            await db_conn.execute(
                """
                INSERT INTO notification_logs (request_id, email_type, recipient, delivery_status)
                VALUES ($1, 'SECURITY_ALERT', $2, $3)
                """,
                request_id, recipient, delivery_status
            )
            logger.info(f"EmailService: Notification logged to DB with status '{delivery_status}'")
        except Exception as db_err:
            logger.error(f"EmailService: Failed to log notification event: {db_err}")
