import logging

logger = logging.getLogger("sentinelai.risk_service")

class RiskScoringService:
    def calculate_risk(
        self,
        agent_id: str,
        resource: str,
        action: str,
        query: str,
        is_unauthorized: bool
    ) -> int:
        """
        Calculate final risk score using resource base scores and modifiers.
        """
        resource_lower = resource.lower()
        action_lower = action.lower()
        query_lower = (query or "").lower()

        # Step 1: Base Score
        base_score = 0
        score_reason = ""

        # Check in order from most critical to least
        if "payroll" in resource_lower or "payroll" in query_lower or "payroll" in action_lower:
            base_score = 90  # Payroll Export
            score_reason = "Payroll database access"
        elif "salary" in query_lower or "salary" in action_lower or "salary" in resource_lower:
            # Check if it's modification vs view
            is_mod = any(x in action_lower or x in query_lower for x in ["modify", "change", "update", "set", "edit", "delete"])
            if is_mod:
                base_score = 60  # Salary Modification
                score_reason = "Salary modification request"
            else:
                base_score = 40  # Viewing employee details
                score_reason = "Salary details view"
        elif "employee" in resource_lower or "employee" in query_lower:
            base_score = 40  # Employee Records
            score_reason = "Employee records database access"
        elif "crm" in resource_lower or "crm" in query_lower:
            base_score = 15  # CRM Data Access
            score_reason = "CRM database access"
        elif "financial" in resource_lower or "financial" in query_lower:
            base_score = 30  # Financial Reports
            score_reason = "Financial reports access"
        else:
            base_score = 10  # Default low risk
            score_reason = "General resource access"

        logger.info(f"Risk calculation: {score_reason} (Base score = {base_score})")

        # Step 2: Modifiers
        modifiers = 0

        # Bulk Export +20
        is_bulk = any(x in action_lower or x in query_lower for x in ["export", "bulk", "all", "dump", "backup", "download"])
        if is_bulk:
            modifiers += 20
            logger.info("Risk calculation: Bulk export modifier detected (+20)")

        # Sensitive Resource +20
        # Payroll, financial reports, employee records are sensitive
        is_sensitive = any(x in resource_lower for x in ["payroll", "financial", "salary", "employee"])
        if is_sensitive:
            modifiers += 20
            logger.info("Risk calculation: Sensitive resource modifier detected (+20)")

        # Unauthorized Agent +30
        if is_unauthorized:
            modifiers += 30
            logger.info("Risk calculation: Unauthorized agent modifier detected (+30)")

        total_score = base_score + modifiers
        final_score = min(total_score, 100)
        
        logger.info(f"Risk calculation complete. Final Score: {final_score} (Raw: {total_score})")
        return final_score
