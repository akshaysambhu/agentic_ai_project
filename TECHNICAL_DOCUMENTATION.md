# CoolBreeze AC — Enterprise Agentic AI Customer Support System
## End-to-End Technical & Architectural Documentation

---

## Executive Summary

The **CoolBreeze AC AI Support Platform** is an enterprise-grade agentic system designed to handle real-world e-commerce customer support workflows autonomously. It transitions customer service from static scripted bots to a **cooperative, hierarchical multi-agent ecosystem** capable of reasoning, retrieving domain documentation, making policy-backed refund decisions, assessing fraud risk, and streaming real-time thoughts to customer interfaces.

The project was constructed in five progressive engineering phases:
1. **Relational Data & Domain Layer** (Django 6.1 + MySQL)
2. **Real-time Event Streaming Layer** (Server-Sent Events / SSE with multi-threaded Gunicorn)
3. **Foundational Autonomous Multi-Agent Core** (Gemini 3.5, function calling, state machine while-loops)
4. **Retrieval-Augmented Generation (RAG) Pipeline** (ChromaDB vector store, ONNX embeddings, PDF parsing)
5. **Modern Agent Framework Orchestration** (LangChain, LangGraph StateGraph, Checkpointer memory, Three-tier Middleware)

---

## High-Level Architecture Overview

```mermaid
flowchart TD
    subgraph Client ["Client Browser"]
        UI["Web Portal (Bootstrap 5)"]
        SSE["EventSource (SSE Stream)"]
    end

    subgraph DjangoApp ["Django Backend (Gunicorn gthread)"]
        Views["views.py (send_message / conversation_stream)"]
        EventQueue["event_queue.py (In-Memory Pub/Sub)"]
        DB[(MySQL Database)]
    end

    subgraph AgentSystem ["Hierarchical Multi-Agent Engine (LangChain & LangGraph)"]
        Maya["Tier 1: Maya (Support Agent)"]
        Manager["Tier 2: Senior Support Manager Agent"]
        Risk["Tier 3: Fraud Risk Analyst Agent"]
        Checkpointer[("InMemorySaver (Memory Thread State)")]
    end

    subgraph Tools ["Agent Tooling Ecosystem"]
        T_Order["get_order_details"]
        T_Refund["get_refund_history"]
        T_Track["check_delivery_status"]
        T_Profile["get_customer_risk_profile"]
        T_RAG["search_knowledge_base"]
    end

    subgraph KnowledgeBase ["Vector Knowledge Base (RAG)"]
        Chroma[("ChromaDB Vector Store")]
        Embeddings["all-MiniLM-L6-v2 Embeddings"]
        PDFs["PDF Documents (Warranty, FAQ, Refund)"]
    end

    UI -->|"POST /send-message/"| Views
    Views -->|"Invokes Agent Loop"| Maya
    Maya <--> Checkpointer
    
    Maya -->|"Tool Call"| T_Order
    Maya -->|"Tool Call"| T_Refund
    Maya -->|"Tool Call"| T_Track
    Maya -->|"Tool Call"| T_RAG
    Maya -->|"Escalate Tool"| Manager
    
    Manager -->|"Tool Call"| T_Profile
    Manager -->|"Assess Fraud Tool"| Risk
    Risk -->|"Tool Call"| T_Profile
    
    T_RAG <--> Chroma
    PDFs -->|"chunk_text & embed"| Chroma

    Maya -.->|"AgentLog & SSE Event"| EventQueue
    Manager -.->|"AgentLog & SSE Event"| EventQueue
    Risk -.->|"AgentLog & SSE Event"| EventQueue
    
    EventQueue -->|"Live Push"| SSE
    Views -->|"Persist Models"| DB
```

---

## Phase 1: Relational Data Models & Persistence

The project relies on a relational schema in MySQL via Django ORM split across two applications: `order` and `support`.

### 1.1 `order` App Models ([order/models.py](file:///c:/Users/hp/OneDrive/Desktop/agentic_ai/order/models.py))
- **`Order`**: Represents purchased air conditioning units.
  - Fields: `user` (FK to `User`), `product_name`, `amount` (Decimal), `status` (`pending`, `confirmed`, `dispatched`, `delivered`, `cancelled`), `carrier` (`BlueDart`, `Delhivery`, `DTDC`), `tracking_number`, `delivery` (address text), `created_at`.
- **`RefundRequest`**: Tracks customer refund submissions.
  - Fields: `order` (OneToOne to `Order`), `user` (FK to `User`), `reason`, `status` (`pending`, `approved`, `denied`), `notes` (Manager's justification), `created_at`.

### 1.2 `support` App Models ([support/models.py](file:///c:/Users/hp/OneDrive/Desktop/agentic_ai/support/models.py))
- **`Conversation`**: Context container tying a user session to a specific order.
  - Fields: `user`, `order`, `created_at`.
- **`Message`**: Multi-turn dialogue history between customer and AI.
  - Fields: `conversation` (FK), `role` (`user` vs `assistant`), `content`, `created_at`.
- **`AgentLog`**: Transparent audit trail of the agent's internal cognition.
  - Fields: `conversation` (FK), `event_type` (`tool_call`, `tool_result`, `manager`, `risk`, `final`), `message` (JSON payload or narrative text), `created_at`.

---

## Phase 2: Views & Real-Time SSE Architecture

Traditional HTTP request-response cannot stream AI thinking steps without buffering or connection drops. The system implements **Server-Sent Events (SSE)**.

### 2.1 Event Queue In-Memory Pub/Sub ([support/event_queue.py](file:///c:/Users/hp/OneDrive/Desktop/agentic_ai/support/event_queue.py))
- Uses Python `queue.Queue` indexed by `conversation_id`.
- `publish(conversation_id, data)`: Pushes structured payloads to active listeners.
- `subscribe(conversation_id)`: Generator that yields events formatted as standard SSE frames (`data: <json>\n\n`).

### 2.2 Production Anti-Buffering Headers ([support/views.py](file:///c:/Users/hp/OneDrive/Desktop/agentic_ai/support/views.py))
To prevent Nginx, Gunicorn, and reverse proxies from delaying event transmission:
```python
response = StreamingHttpResponse(
    event_stream(),
    content_type="text/event-stream"
)
response["Cache-Control"] = "no-cache"
response["X-Accel-Buffering"] = "no"
```

### 2.3 Background Agent Execution
When a user submits a prompt via `POST /support/send/<conv_id>/`:
1. The message is immediately saved to the MySQL `Message` table.
2. A daemon thread is spawned via `threading.Thread(target=run_support_agent_langchain, ...).start()`.
3. The HTTP view returns HTTP 200 within milliseconds.
4. The background agent publishes thinking steps to `event_queue`, which streams directly to the frontend's `EventSource` subscriber.

---

## Phase 3: Foundational Multi-Agent Engine (Manual Implementation)

Before introducing high-level frameworks, the system was implemented from first principles in [support/agent.py](file:///c:/Users/hp/OneDrive/Desktop/agentic_ai/support/agent.py) to master core LLM mechanics:

### 3.1 Tool Schema Definitions
Tools were explicitly defined in JSON Schema following the OpenAI/Gemini/Anthropic specification:
- `get_order_details(order_id: int)`
- `check_delivery_status(tracking_number: str, carrier: str)`
- `get_refund_history(user_id: int)`
- `get_customer_risk_profile(user_id: int)`
- `escalate_to_manager(case_summary: str)`
- `search_knowledge_base(query: str)`

### 3.2 The Autonomous Loop (ReAct / While-Loop)
```python
while True:
    response = client.models.generate_content(...)
    if not response.function_calls:
        break
    for call in response.function_calls:
        result = execute_tool(call.name, call.args)
        tool_results.append(types.Part.from_function_response(...))
```

### 3.3 Multi-Agent Delegation Hierarchy
- **Support Agent (Maya)**: First line of contact. Strict instruction: *Never approve or deny refunds directly.* Must check order details, refund history, and policy first.
- **Senior Support Manager**: Evaluates policy guidelines, customer loyalty, and order timeframe. Can escalate to Risk Analyst if abuse is detected.
- **Fraud Risk Analyst**: Computes refund-to-order ratios and flags fraudulent behavior patterns.

---

## Phase 4: Production Retrieval-Augmented Generation (RAG)

To eliminate LLM hallucinations on company policies, a local vector retrieval pipeline was constructed in [support/rag.py](file:///c:/Users/hp/OneDrive/Desktop/agentic_ai/support/rag.py).

### 4.1 Pipeline Architecture

```mermaid
flowchart LR
    PDFs["PDF Documents\n(warranty, refund, faq)"] -->|"pypdf.PdfReader"| RawText["Raw Text"]
    RawText -->|"chunk_text(size=500)"| Chunks["Text Chunks\n(Word Boundary Safe)"]
    Chunks -->|"all-MiniLM-L6-v2"| Embeddings["Vector Embeddings (384-dim)"]
    Embeddings -->|"collection.add()"| Chroma[("ChromaDB PersistentClient")]
    
    Query["User Query"] -->|"Cosine Similarity"| Chroma
    Chroma -->|"Top 3 Matches"| Context["Relevant Policy Passages"]
```

### 4.2 Mathematical Chunking with Boundary Protection
Chunks must not break mid-word:
```python
def chunk_text(text: str, chunk_size: int = 500) -> list[str]:
    words = text.split()
    chunks = []
    current_chunk = []
    current_size = 0
    for word in words:
        current_chunk.append(word)
        current_size += len(word) + 1
        if current_size >= chunk_size:
            chunks.append(" ".join(current_chunk))
            current_chunk = []
            current_size = 0
    if current_chunk:
        chunks.append(" ".join(current_chunk))
    return chunks
```

### 4.3 ChromaDB Indexing & Semantic Search
- Storage: Persistent local directory `./chroma_db` using ONNX-based sentence transformer `all-MiniLM-L6-v2`.
- Query: Returns the top 3 most relevant passages (`n_results=3`) matching cosine similarity.
- Integration: Exposed to the agents via `search_knowledge_base(query: str)`.

---

## Phase 5: Modern Agent Framework (LangChain & LangGraph)

In Lessons 116 to 132, the manual implementation was modernized using the industry-standard **LangChain & LangGraph** architecture:

### 5.1 Code Replacement Matrix

| Manual Implementation | LangChain / LangGraph Counterpart | Code Location |
| :--- | :--- | :--- |
| `genai.Client` / `anthropic.Client` | `ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")` | `support/langchain_agents.py` |
| 50-line JSON Tool Schemas | `@tool` Decorator with Python Type Hints | `support/langchain_tools.py` |
| Manual ReAct While-Loop | `create_agent()` (StateGraph under the hood) | `support/langchain_agents.py` |
| Manual DB message-loading loops | `checkpointer = InMemorySaver()` via `thread_id` | `support/langchain_agents.py` |
| Manual logging around `execute_tool()` | `@wrap_tool_call` LangChain Middleware | `support/langchain_agents.py` |
| Manual tool response packaging | Automatic `ToolMessage` injection | Handled by framework |

### 5.2 Three-Tier Agent Middleware Hierarchy
Every agent in the organization possesses independent middleware to log telemetry and stream SSE frames:
1. **`support_tool_middleware`**: Intercepts Maya's tool invocations.
2. **`manager_tool_middleware`**: Intercepts Senior Manager's verification steps.
3. **`risk_tool_middleware`**: Intercepts Risk Analyst's customer profile checks.

---

## Phase 6: Production Dockerization & Railway Deployment

The application is deployed live in production on Railway cloud infrastructure.

### 6.1 Docker Containerization ([Dockerfile](file:///c:/Users/hp/OneDrive/Desktop/agentic_ai/Dockerfile))
- Base image: `python:3.12-slim`
- Application server: `gunicorn` with `--worker-class gthread --threads 10 --timeout 0` (critical for maintaining long-lived SSE connections).
- Dynamic Port: `--bind 0.0.0.0:${PORT}` matching Railway's dynamic port assignment.

### 6.2 Security & Configuration
- Host whitelist: `ALLOWED_HOSTS = ['*']`
- CSRF Protection: `CSRF_TRUSTED_ORIGINS = ['https://*.railway.app', 'https://*.up.railway.app']`
- Root redirect: Root URL `/` automatically routes unauthenticated users to `/login/`.

---

## Phase 7: Verification & Test Suite

The codebase includes comprehensive automated test suites:
- `test_lessons_100_101.py`: Verifies database fixtures, initial data loading, and anti-buffering SSE headers.
- `test_lessons_125_132.py`: Validates the complete LangChain multi-agent pipeline, memory persistence, tool execution, and database audit logs.

### Running Test Suites:
```bash
# Activate virtual environment
.\venv\Scripts\activate

# Run LangChain Multi-Agent Integration Tests
python test_lessons_125_132.py
```
