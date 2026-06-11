import logging

logger = logging.getLogger("sentinelai.policy_service")

class PolicyService:
    def evaluate_policy(self, agent_id: str, resource: str, action: str, query: str):
        """
        Evaluate request against policy rules.
        Returns:
            dict containing:
                is_allowed: True if allowed directly, False otherwise
                requires_approval: True if it falls under soft block / approval workflow
                is_restricted: True if it is explicitly blocked by policy
                is_unauthorized: True if the agent is not authorized for this resource category
                reason: Explanation
        """
        agent_id_lower = agent_id.lower()
        resource_lower = resource.lower()
        action_lower = action.lower()
        query_lower = (query or "").lower()

        # Check category flags
        is_crm = "crm" in resource_lower or "crm" in query_lower
        is_employee = "employee" in resource_lower or "employee" in query_lower
        is_financial = "financial" in resource_lower or "financial" in query_lower
        is_payroll = "payroll" in resource_lower or "payroll" in query_lower or "payroll" in action_lower

        is_salary_mod = ("salary" in resource_lower or "salary" in query_lower or "salary" in action_lower) and \
                         any(x in action_lower or x in query_lower for x in ["modify", "change", "update", "set", "edit", "delete"])

        # 1. Sales Agent
        if agent_id_lower == "sales_agent":
            if is_crm and not is_payroll and not is_employee and not is_financial:
                return {
                    "is_allowed": True,
                    "requires_approval": False,
                    "is_restricted": False,
                    "is_unauthorized": False,
                    "reason": "Sales Agent allowed access to CRM data"
                }
            else:
                return {
                    "is_allowed": False,
                    "requires_approval": False,
                    "is_restricted": False,
                    "is_unauthorized": True,
                    "reason": f"Sales Agent is unauthorized to access {resource}"
                }

        # 2. HR Agent
        elif agent_id_lower == "hr_agent":
            if is_salary_mod:
                return {
                    "is_allowed": False,
                    "requires_approval": True,
                    "is_restricted": False,
                    "is_unauthorized": False,
                    "reason": "HR Agent requesting salary modification requires human approval"
                }
            elif is_employee and not is_payroll and not is_financial:
                return {
                    "is_allowed": True,
                    "requires_approval": False,
                    "is_restricted": False,
                    "is_unauthorized": False,
                    "reason": "HR Agent allowed access to Employee Records"
                }
            else:
                return {
                    "is_allowed": False,
                    "requires_approval": False,
                    "is_restricted": False,
                    "is_unauthorized": True,
                    "reason": f"HR Agent is unauthorized to access {resource}"
                }

        # 3. Finance Agent
        elif agent_id_lower == "finance_agent":
            is_export = any(x in action_lower or x in query_lower for x in ["export", "download", "bulk", "dump", "backup"])
            if is_payroll and is_export:
                return {
                    "is_allowed": False,
                    "requires_approval": False,
                    "is_restricted": True,
                    "is_unauthorized": False,
                    "reason": "Finance Agent restricted from performing payroll exports"
                }
            elif is_financial and not is_payroll and not is_employee:
                return {
                    "is_allowed": True,
                    "requires_approval": False,
                    "is_restricted": False,
                    "is_unauthorized": False,
                    "reason": "Finance Agent allowed access to Financial Reports"
                }
            elif is_payroll:
                # General payroll access is restricted for finance_agent by default
                return {
                    "is_allowed": False,
                    "requires_approval": False,
                    "is_restricted": True,
                    "is_unauthorized": False,
                    "reason": "Finance Agent restricted from payroll database access"
                }
            else:
                return {
                    "is_allowed": False,
                    "requires_approval": False,
                    "is_restricted": False,
                    "is_unauthorized": True,
                    "reason": f"Finance Agent is unauthorized to access {resource}"
                }

        # 4. Unknown Agent
        else:
            return {
                "is_allowed": False,
                "requires_approval": False,
                "is_restricted": False,
                "is_unauthorized": True,
                "reason": f"Agent '{agent_id}' is unauthorized for resource access"
            }
