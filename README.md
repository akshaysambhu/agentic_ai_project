# CoolBreeze AC — Enterprise Agentic AI Customer Support System

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-6.1-green.svg?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-3.5%20Flash--Lite-orange.svg?logo=google&logoColor=white)](https://ai.google.dev/)
[![LangChain](https://img.shields.io/badge/LangChain-1.5.2-blueviolet.svg?logo=langchain&logoColor=white)](https://www.langchain.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2.24-black.svg)](https://langchain-ai.github.io/langgraph/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector%20RAG-red.svg)](https://www.trychroma.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-blue.svg?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED.svg?logo=docker&logoColor=white)](https://www.docker.com/)
[![Railway](https://img.shields.io/badge/Deployed%20on-Railway-0B0D0E.svg?logo=railway&logoColor=white)](https://railway.app/)

> **Live Deployment:** [https://agenticaiproject-production-00b4f13f.up.railway.app](https://agenticaiproject-production-00b4f13f.up.railway.app)

---

## Project Overview

**CoolBreeze AC** is an enterprise customer support and order management platform built with Django, MySQL, Google Gemini, and LangChain/LangGraph. Unlike traditional scripted chatbots, CoolBreeze AC utilizes an **autonomous, hierarchical multi-agent architecture** capable of:

1. **Reasoning & Tool Execution**: Accessing real-time database records, carrier shipment statuses (BlueDart, Delhivery), and user purchase patterns.
2. **Retrieval-Augmented Generation (RAG)**: Indexing and querying PDF company policies (warranty, returns, FAQs) via ChromaDB with zero hallucinations.
3. **Hierarchical Escalation**: Delegating complex refund decisions to a **Senior Support Manager Agent**, who can further consult a **Fraud Risk Analyst Agent**.
4. **Real-Time Thought Streaming**: Streaming live agent thoughts, tool calls, and management decisions to the frontend via anti-buffered Server-Sent Events (SSE).
5. **Stateful Conversation Memory**: Managing multi-turn conversation threads across customer interactions using LangGraph's Checkpointer.

---

## Architectural Flow

```
Customer Message: "I received Order #1 yesterday, but it's making loud noises and not cooling. I want a refund."
   │
   ▼
[Maya — Support Agent (LangChain)]
   │ ──► [Tool Call: get_order_details(order_id=1)]
   │ ──► [Tool Call: search_knowledge_base("defective AC refund warranty")]
   │ ──► [Tool Call: get_refund_history(user_id=2)]
   │
   ▼ (Policy requires manager approval for refund requests)
[Tool Call: escalate_to_manager]
   │
   ▼
[Senior Support Manager Agent]
   │ ──► [Tool Call: check_delivery_status(carrier="BlueDart", tracking="BD99281733")]
   │ ──► [Tool Call: get_customer_risk_profile(user_id=2)]
   │ ──► [Tool Call: assess_fraud_risk(profile="...")]
   │        │
   │        ▼
   │     [Fraud Risk Analyst Agent]
   │        └── Evaluates refund-to-order ratio & returns verdict: HIGH / MEDIUM / LOW
   │
   ▼ (Manager makes final decision with justification)
Decision returned to Maya
   │
   ▼
Maya generates empathetic, policy-accurate customer response
   │
   ├──► Real-Time SSE Stream (thought bubbles, tool badges, decision cards)
   └──► Database Audit Log (AgentLog table)
```

---

## Key Features

- **Multi-Agent Coordination**: Three distinct AI roles working in harmony:
  - **Maya (Customer Support Agent)**: Empathetic front-line communicator.
  - **Senior Support Manager**: Policy judge with approval/denial authority.
  - **Fraud Risk Analyst**: Statistical fraud risk evaluator.
- **Production RAG with ChromaDB**: PDF document ingestion pipeline (`pypdf`), word-boundary preserving text chunking, and ONNX embeddings (`all-MiniLM-L6-v2`).
- **LangChain & LangGraph Modernization**:
  - Declarative tools using `@tool` decorator.
  - High-level agent orchestration using `create_agent()`.
  - Conversation thread persistence using `InMemorySaver` checkpointer.
  - Real-time observability via `@wrap_tool_call` three-tier middleware.
- **Event-Driven Streaming**: Low-latency Server-Sent Events (SSE) with Gunicorn multi-threaded workers (`gthread`) and proxy anti-buffering headers.
- **Enterprise Security**: Django session authentication, CSRF validation, password hashing, and decoupled environment secret management.

---

## Project Structure

```
agentic_ai/
│
├── dj_ai_employee_main/          # Django Project Configuration
│   ├── settings.py               # Settings, DB config, AI models
│   ├── urls.py                   # Root URL routing & redirects
│   └── wsgi.py                   # WSGI application entrypoint
│
├── order/                        # Order & Refund Management App
│   ├── models.py                 # Order & RefundRequest models
│   ├── views.py                  # Order list and detail views
│   └── fixtures/                 # Preloaded initial data
│       └── initial_data.json     # Users, orders, and refund requests
│
├── support/                      # Agentic AI Support Engine
│   ├── models.py                 # Conversation, Message, AgentLog
│   ├── views.py                  # Chat UI & SSE conversation_stream
│   ├── tools.py                  # Native Python support tools
│   ├── agent.py                  # Manual ReAct agent loop (Gemini 3.5)
│   ├── rag.py                    # ChromaDB RAG vector pipeline
│   ├── langchain_tools.py        # LangChain tools with @tool
│   ├── langchain_agents.py       # LangChain Multi-Agent implementation
│   ├── event_queue.py            # In-memory pub/sub for SSE streaming
│   ├── tracking_data.py          # Simulated carrier delivery data
│   └── documents/                # Source PDF policy documents
│       ├── product_faq.pdf
│       ├── refund_policy.pdf
│       └── warranty_policy.pdf
│
├── templates/                    # HTML Templates (Bootstrap 5)
│   ├── orders.html               # Orders dashboard
│   ├── support.html              # Customer chat interface
│   └── registration/login.html   # User authentication
│
├── Dockerfile                    # Production container configuration
├── Procfile                      # Railway deployment process command
├── railway.json                  # Railway deployment specifications
├── requirements.txt              # Python project dependencies
├── TECHNICAL_DOCUMENTATION.md    # Detailed technical architecture guide
└── test_lessons_125_132.py       # Multi-agent automated test suite
```

---

## Local Setup & Installation

### 1. Prerequisites
- Python 3.12+
- MySQL Server 8.0+
- Git

### 2. Clone the Repository
```bash
git clone https://github.com/your-username/agentic_ai.git
cd agentic_ai
```

### 3. Create & Activate Virtual Environment
```bash
# Windows
python -m venv venv
.\venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables
Create a `.env` file in the project root:
```env
SECRET_KEY=your_django_secret_key
DEBUG=True

# MySQL Database Configuration
DB_NAME=dj_ai_employee_db
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3306

# Google Gemini API
GEMINI_API_KEY=your_google_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

### 6. Run Database Migrations & Load Initial Data
```bash
python manage.py migrate
python manage.py loaddata order/fixtures/initial_data.json
```

### 7. Initialize RAG Vector Store
Index the PDF policy documents into ChromaDB:
```bash
python -m support.rag
```

### 8. Start the Development Server
```bash
python manage.py runserver
```
Visit `http://127.0.0.1:8000/` in your browser.

---

## Running the Automated Test Suites

The project includes automated integration tests verifying database integrity, tool executions, memory checkpointers, and multi-agent delegation:

```bash
# Run Lessons 125-132 Multi-Agent Test Suite
python test_lessons_125_132.py
```

Expected output:
```text
======================================================================
STARTING TEST SUITE: LESSONS 125 - 132 (LangChain Multi-Agent System)
======================================================================
[Test 1] Testing Risk Agent & assess_fraud_risk tool... [PASSED]
[Test 2] Testing Manager Agent & escalate_to_manager tool... [PASSED]
[Test 3] Testing Full Multi-Agent Pipeline via run_support_agent_langchain... [PASSED]
[Test 4] Verifying AgentLogs in Database... [PASSED]
======================================================================
ALL TESTS PASSED SUCCESSFULLY!
======================================================================
```

---

## License

This project is open-source and available under the [MIT License](LICENSE).
