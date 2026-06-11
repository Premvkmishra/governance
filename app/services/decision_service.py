import logging

logger = logging.getLogger("sentinelai.decision_service")

class DecisionService:
    def make_decision(self, risk_score: int, is_restricted: bool, requires_approval: bool) -> str:
        """
        Evaluate risk score and policy flags to make a final decision: ALLOW, SOFT_BLOCK, or BLOCK.
        """
        if is_restricted:
            logger.info("Decision Engine: Overriding decision to BLOCK due to policy restriction.")
            return "BLOCK"
        
        if requires_approval:
            logger.info("Decision Engine: Decision is SOFT_BLOCK because policy requires approval.")
            return "SOFT_BLOCK"
            
        if risk_score > 70:
            logger.info(f"Decision Engine: Decision is BLOCK (risk score {risk_score} > 70)")
            return "BLOCK"
            
        if (40 <= risk_score <= 70):
            logger.info(f"Decision Engine: Decision is SOFT_BLOCK (risk score {risk_score} in 40-70 range)")
            return "SOFT_BLOCK"
            
        logger.info(f"Decision Engine: Decision is ALLOW (risk score {risk_score} < 40)")
        return "ALLOW"
