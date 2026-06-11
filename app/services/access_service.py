import logging
from typing import List, Dict, Any, Optional
import asyncpg
from app.database import supabase_client

logger = logging.getLogger("sentinelai.access_service")

class ResourceAccessService:
    async def fetch_resource_data(self, db_conn: asyncpg.Connection, resource: str) -> Optional[List[Dict[str, Any]]]:
        """
        Fetch resource data from the database.
        Maps the requested resource to the existing tables: crm_data, employee_records, financial_reports.
        """
        resource_lower = resource.lower()
        table_name = None

        if "crm" in resource_lower:
            table_name = "crm_data"
        elif "employee" in resource_lower:
            table_name = "employee_records"
        elif "financial" in resource_lower:
            table_name = "financial_reports"
        elif "payroll" in resource_lower:
            table_name = "payroll_data"

        if not table_name:
            logger.warning(f"ResourceAccessService: No matching table found for resource '{resource}'")
            return None

        logger.info(f"ResourceAccessService: Fetching data from table '{table_name}'")
        try:
            # Attempt to use Supabase Python SDK if configured
            if supabase_client:
                try:
                    response = supabase_client.table(table_name).select("*").execute()
                    if hasattr(response, "data"):
                        logger.info(f"ResourceAccessService: Retrieved {len(response.data)} records via Supabase SDK")
                        return response.data
                except Exception as sdk_err:
                    logger.warning(f"Supabase SDK query failed: {sdk_err}. Falling back to direct SQL.")

            # Fallback to direct SQL query via asyncpg connection
            query = f"SELECT * FROM {table_name}"
            rows = await db_conn.fetch(query)
            
            # Convert asyncpg Record objects to a list of dicts
            result = []
            for row in rows:
                row_dict = dict(row)
                # Ensure UUID and numeric types are JSON-serializable
                for k, v in row_dict.items():
                    if not isinstance(v, (str, int, float, bool, type(None))):
                        row_dict[k] = str(v)
                result.append(row_dict)
                
            logger.info(f"ResourceAccessService: Successfully retrieved {len(result)} records from '{table_name}' via SQL")
            return result
        except Exception as e:
            logger.error(f"ResourceAccessService: Error fetching data from '{table_name}': {e}")
            return None
