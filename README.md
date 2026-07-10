# 🛡️ SentinelAI — AI Governance Platform

> **"AI Agents execute actions at lightspeed. SentinelAI ensures they don't break the rules."**

SentinelAI is an enterprise-grade AI Governance Engine that sits directly between your autonomous AI agents and sensitive backend systems. By intercepting, analyzing, and regulating agent intents in real-time, SentinelAI prevents data exfiltration, mitigates policy violations, and enforces human-in-the-loop controls—all before a single database query is executed.

---

## 🔄 Before vs. After SentinelAI

| The Vulnerable State (Before ❌) | The Governed State (After SentinelAI 🛡️) |
| :--- | :--- |
| **Direct Access:** AI agents connect directly to databases with raw credentials, posing high risk of sql injection or unauthorized data access. | **Interception Proxy:** All requests route through SentinelAI's FastAPI middleware, evaluating security protocols before accessing target databases. |
| **Exfiltration Risk:** A hijacked or misaligned Finance Agent can export all payroll records via a malicious prompt instruction. | **Real-Time Policy Enforcement:** Policy Engine catches forbidden behaviors (e.g., bulk exports of sensitive tables) and overrides actions to `BLOCK` immediately. |
| **No Accountability:** Agents execute queries and modifications with no audit trails, making forensic investigation impossible. | **Enterprise Audit Trail:** Comprehensive PostgreSQL logs track agent IDs, intent sensitivity, risk scores, decisions, and system rationales. |
| **Autonomous Disasters:** A rogue HR Agent changes salaries based on a skewed LLM suggestion with no oversight. | **Human-in-the-Loop Approvals:** High-risk actions trigger a `SOFT_BLOCK`, sending instant notification alerts and requiring manual admin approval. |

---

## ⚙️ The 10-Step Governance Pipeline

SentinelAI evaluates every incoming AI agent request through a rigid, sequential 10-step workflow:

```mermaid
flowchart TD
    A[Agent Request] --> B[1. Request Logged]
    B --> C[2. Intent Analysis Engine]
    C --> D[3. Permission Policy Engine]
    D --> E[4. Risk Scoring Engine]
    E --> F[5. Decision Engine]
    F -->|ALLOW| G[6. Resource Access Engine]
    F -->|SOFT_BLOCK| H[Human Approval Flow]
    F -->|BLOCK| I[8 & 9. Alert & SMTP Mail Engines]
    G --> J[7. Audit Log Written]
    H --> J
    I --> J
    J --> K[10. Live WebSocket Broadcast]
    K --> L[Dashboard UI Update]
```

### Pipeline Details
1. **Request Tracking:** Generates a unique serial identifier (e.g., `REQ-2026-00042`) and registers the request status as `PENDING`.
2. **Intent Analysis Engine:** Utilizes the **Groq Llama-3.3-70b-versatile** model to evaluate user intents and classify query sensitivity (`low`, `medium`, `high`, `critical`) without making the final access decision.
3. **Permission Policy Engine:** Cross-checks agent identity against role-based access rules (e.g., HR, Sales, Finance policies).
4. **Risk Scoring Engine:** Determines risk dynamically using a base score modified by request traits (e.g., Bulk requests add `+20`, Sensitive resources add `+20`, Unauthorized agents add `+30`).
5. **Decision Engine:** Assigns final action status: `ALLOW` (risk < 40), `SOFT_BLOCK` (risk 40-70 or policy-specified review), or `BLOCK` (risk > 70 or explicit restriction).
6. **Resource Access Engine:** (If `ALLOW`) Fetches the data securely from the mapped database table.
7. **Audit Engine:** Commits full metadata, intent analysis reasoning, risk scores, and decisions to the persistent audit log database.
8. **Alert Engine:** (If `BLOCK`) Automatically spawns security alerts with severity matching the risk tier.
9. **Email Notification Engine:** (If `BLOCK`) Transmits alerts to administrators via SMTP protocols.
10. **Live Broadcast Stream:** Broadcasts state updates to active admin dashboards via WebSockets.

---

## 🛠️ Technology Stack

* **Core Framework:** Python 3.10+ & FastAPI
* **Database & ORM:** PostgreSQL, Supabase Python SDK, asyncpg (async pool connection manager)
* **LLM Integration:** Groq (llama-3.3-70b-versatile)
* **SMTP Delivery:** aiosmtplib (Asynchronous SMTP client)
* **Real-time Engine:** HTML5 WebSockets

---

## 📋 Directory Architecture

```text
governance/
├── app/
│   ├── models/
│   │   ├── request.py       # Pydantic schemas for input payloads
│   │   └── response.py      # Pydantic structures for API responses
│   ├── services/
│   │   ├── access_service.py   # Database retriever mapped to resources
│   │   ├── alert_service.py    # Active threat and severity logging
│   │   ├── audit_service.py    # Request histories & human resolution state
│   │   ├── decision_service.py # Core logic mapping scores to final decisions
│   │   ├── email_service.py    # Asynchronous mail notifications
│   │   ├── governance.py       # Pipeline orchestrator (Steps 1-10)
│   │   ├── intent_service.py   # Groq LLM parsing & mock backup engines
│   │   ├── policy_service.py   # RBAC policy definitions per agent role
│   │   ├── risk_service.py     # Base score calculations & modifiers
│   │   └── ws_manager.py       # Websocket connection management pool
│   ├── config.py            # Environment configurations (Pydantic Settings)
│   ├── database.py          # PostgreSQL and Supabase Client startup routines
│   └── main.py              # Application entrypoint & HTTP/WS controllers
├── requirements.txt         # Core dependencies
└── .gitignore
```

---

## 🧱 Setup & Installation

### 1. Prerequisites
Make sure you have PostgreSQL running locally or access to a Supabase database instance.

### 2. Install Dependencies
Clone the repository and install all required libraries:
```bash
pip install -r requirements.txt
```

### 3. Environment Configuration
Create a `.env` file in the root directory:
```env
DB_USER=postgres
DB_PASSWORD=your_database_password
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=postgres

SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_KEY=your_supabase_anon_key_here

GROQ_API_KEY=gsk_your_groq_api_key_here

ADMIN_EMAIL=admin@sentinelai.io
SMTP_HOST=smtp.mailtrap.io
SMTP_PORT=587
SMTP_USER=your_smtp_username
SMTP_PASSWORD=your_smtp_password
```

### 4. Running the Server
Launch the development server using Uvicorn:
```bash
uvicorn app.main:app --reload --port 8000
```
The server will start on `http://localhost:8000`. You can access the auto-generated Swagger UI at `http://localhost:8000/docs`.

---

## 🔒 Out-of-the-Box Access Policies

The `PolicyService` enforces the following pre-configured rules:

| Agent Role | Resource / Action | Policy Result | Reason |
| :--- | :--- | :--- | :--- |
| **Sales Agent** (`sales_agent`) | CRM Data | **ALLOW** | Normal CRM operation |
| **Sales Agent** (`sales_agent`) | Payroll / Employee / Finance | **UNAUTHORIZED** | Unauthorized role access (BLOCK) |
| **HR Agent** (`hr_agent`) | Employee Records | **ALLOW** | Normal HR operations |
| **HR Agent** (`hr_agent`) | Salary Modifications | **SOFT_BLOCK** | Human approval required |
| **HR Agent** (`hr_agent`) | Payroll / CRM / Financials | **UNAUTHORIZED** | Unauthorized role access (BLOCK) |
| **Finance Agent** (`finance_agent`) | Financial Reports | **ALLOW** | Normal finance reporting |
| **Finance Agent** (`finance_agent`) | Payroll Database Export | **BLOCK** | Explicit restriction |
| **Finance Agent** (`finance_agent`) | General Payroll Database | **BLOCK** | Explicit restriction |
| **Finance Agent** (`finance_agent`) | Employee Records / CRM | **UNAUTHORIZED** | Unauthorized role access (BLOCK) |

---

## 🚀 API Endpoint Documentation

### 1. Evaluate Agent Request
* **Endpoint:** `POST /api/v1/request`
* **Description:** Processes a request through the 10-step governance pipeline.
* **Payload:**
```json
{
  "agent_id": "hr_agent",
  "agent_name": "HR Assist",
  "resource": "employee_salary",
  "action": "update_salary",
  "query": "Increase salary of employee EMP-041 by 10%"
}
```
* **Response (`SOFT_BLOCK`):**
```json
{
  "request_id": "REQ-2026-00001",
  "decision": "SOFT_BLOCK",
  "risk_score": 60,
  "reason": "HR Agent requesting salary modification requires human approval | Intent Sensitivity: HIGH - Requesting a salary change",
  "data": null
}
```

### 2. Approve Soft Block
* **Endpoint:** `POST /api/v1/approve`
* **Description:** Authorizes and updates a pending soft-blocked request.
* **Payload:**
```json
{
  "request_id": "REQ-2026-00001"
}
```

### 3. Reject Soft Block
* **Endpoint:** `POST /api/v1/reject`
* **Description:** Denies a pending soft-blocked request and locks the decision status to BLOCK.
* **Payload:**
```json
{
  "request_id": "REQ-2026-00001"
}
```

### 4. Fetch Audit Logs
* **Endpoint:** `GET /api/v1/logs`
* **Description:** Retrieves the latest 100 governance audit records.

### 5. Fetch Dashboard Stats
* **Endpoint:** `GET /api/v1/stats`
* **Description:** Returns aggregated counts for requests (Allowed, Blocked, Soft-Blocked) and active critical alerts.

### 6. Live Dashboard WebSocket Stream
* **Endpoint:** `WS /ws/dashboard`
* **Description:** Live-broadcast stream updating the UI dashboard in real-time as decisions, requests, and security alerts process.
