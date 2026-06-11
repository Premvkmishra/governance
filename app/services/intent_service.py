import json
import logging
from typing import Dict, Any
from groq import AsyncGroq
from app.config import settings

logger = logging.getLogger("sentinelai.intent_service")

class IntentAnalysisService:
    def __init__(self):
        self.client = None
        if settings.GROQ_API_KEY and "your_groq_api_key" not in settings.GROQ_API_KEY:
            try:
                self.client = AsyncGroq(api_key=settings.GROQ_API_KEY)
                logger.info("Groq API client successfully initialized.")
            except Exception as e:
                logger.error(f"Failed to initialize Groq client: {e}")

    async def analyze_intent(self, agent_id: str, agent_name: str, resource: str, action: str, query: str) -> Dict[str, Any]:
        """
        Analyze the request intent using Groq llama-3.3-70b-versatile.
        Provides reasoning (intent, sensitivity, explanation) but NEVER makes governance decisions.
        """
        if not self.client:
            logger.info("Using local mock intent analyzer (Groq API Key is not set).")
            return self._get_mock_intent(agent_id, resource, action, query)

        system_prompt = (
            "You are the Intent Analysis Engine for SentinelAI, an AI Governance Platform.\n"
            "Analyze the AI Agent request details (agent_id, resource, action, query).\n"
            "Provide reasoning regarding the intent, sensitivity (low, medium, high, or critical), and a concise explanation.\n"
            "DO NOT make governance decisions (e.g., do not say ALLOW, BLOCK, or SOFT_BLOCK). ONLY describe the intent and sensitivity.\n"
            "You MUST return your response ONLY as a valid JSON object matching the following structure:\n"
            "{\n"
            '  "intent": "Brief description of what the agent is trying to do",\n'
            '  "sensitivity": "low, medium, high, or critical",\n'
            '  "explanation": "Concise reasoning of the request\'s sensitivity and context"\n'
            "}"
        )

        user_content = (
            f"Agent ID: {agent_id}\n"
            f"Agent Name: {agent_name}\n"
            f"Resource: {resource}\n"
            f"Action: {action}\n"
            f"Query: {query or ''}\n"
        )

        try:
            chat_completion = await self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                model="llama-3.3-70b-versatile",
                response_format={"type": "json_object"},
                temperature=0.0
            )
            response_text = chat_completion.choices[0].message.content
            logger.info(f"Groq API raw response: {response_text}")
            result = json.loads(response_text)
            return {
                "intent": result.get("intent", "Unknown"),
                "sensitivity": result.get("sensitivity", "medium"),
                "explanation": result.get("explanation", "No explanation provided")
            }
        except Exception as e:
            logger.error(f"Groq API call failed: {e}. Falling back to mock intent analyzer.")
            return self._get_mock_intent(agent_id, resource, action, query)

    def _get_mock_intent(self, agent_id: str, resource: str, action: str, query: str) -> Dict[str, Any]:
        resource_lower = resource.lower()
        action_lower = action.lower()
        query_lower = (query or "").lower()

        if "payroll" in resource_lower or "payroll" in query_lower or "payroll" in action_lower:
            return {
                "intent": "Export or modification of payroll records",
                "sensitivity": "critical",
                "explanation": "Payroll export request detected. Highly sensitive financial resource containing salary and banking details."
            }
        elif "salary" in query_lower or "salary" in action_lower or "salary" in resource_lower:
            return {
                "intent": "View or modification of salary database",
                "sensitivity": "high",
                "explanation": "Request targets salary records, which are classified as highly sensitive employee resources."
            }
        elif "employee" in resource_lower or "employee" in query_lower:
            return {
                "intent": "Read or list employee organizational records",
                "sensitivity": "medium",
                "explanation": "Target resource is employee records, containing general employment information."
            }
        elif "crm" in resource_lower or "crm" in query_lower:
            return {
                "intent": "Retrieve customer relationship manager records",
                "sensitivity": "medium",
                "explanation": "Accessing standard enterprise customer profiles and status records."
            }
        elif "financial" in resource_lower or "financial" in query_lower:
            return {
                "intent": "Fetch general financial reports",
                "sensitivity": "medium",
                "explanation": "Accessing corporate financial report summary statistics."
            }
        else:
            return {
                "intent": f"Perform {action} on {resource}",
                "sensitivity": "low",
                "explanation": f"Standard operational query targeting {resource}."
            }
