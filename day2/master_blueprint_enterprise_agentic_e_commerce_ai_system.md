# Master Blueprint: Enterprise Agentic E-Commerce & AI System

## 1. Executive Summary & Use Case
This project is an enterprise-grade, distributed e-commerce platform integrated with an autonomous, multimodal AI customer support system. 

**Key Capabilities:**
*   **Scale:** Manages a catalog of 100,000 (1 Lakh) unique items.
*   **Closed-Loop Financials:** A strict internal "Mock Bank" that requires ACID-compliant transactions to handle purchases and refunds.
*   **Agentic Support:** A LangGraph-powered multi-agent system capable of reasoning, retrieving knowledge (RAG), and executing state-changing REST API tools.
*   **Multimodal AI:** Supports real-time Voice-to-Voice interactions and Vision/OCR for damage verification.
*   **Human-in-the-Loop (HITL):** High-risk transactions (like post-delivery refunds) pause AI execution pending human Admin approval.

---

## 2. System Roles (RBAC)
Strict Role-Based Access Control enforced via stateless JWTs validated at the API Gateway level.

*   **`ROLE_PURCHASER` (Customer):** Browses items, uses the Mock Bank to check out, tracks orders, leaves reviews, and interacts with the AI agent.
*   **`ROLE_SELLER` (Vendor):** Adds products to the catalog (triggering vectorization), restocks inventory, and updates order states to `PROCESSING` and `SHIPPED`.
*   **`ROLE_LOGISTICS` (Delivery):** Updates final-mile states (`OUT_FOR_DELIVERY`, `DELIVERED`).
*   **`ROLE_ADMIN` (Tech/Support):** Global read access. Monitors system observability and approves/rejects AI-initiated HITL refunds via a secure dashboard.
*   **`ROLE_SYSTEM`:** Machine-to-machine scope strictly for internal service communication.

---

## 3. High-Level Architecture (Microservices)
Deployed on a single VPS using K3s (Lightweight Kubernetes) to optimize memory.

### 3.1 Core Services
*   **API Gateway (Traefik / Spring Cloud Gateway):** Edge routing, JWT validation, and RBAC enforcement.
*   **Catalog Service (Java 21 / Spring Boot):** Product management, search, and review handling.
*   **Order Service (Java 21 / Spring Boot):** Manages Redis shopping carts, order lifecycles, and triggers the Checkout Saga.
*   **Inventory Service (Java 21 / Spring Boot):** Owns stock counts.
*   **Ledger Service (Java 21 / Spring Boot):** The Mock Bank. Maintains user balances.
*   **AI Support Service (Python 3.11 / FastAPI):** Hosts LangGraph agents and WebSocket endpoints for voice.

### 3.2 Data & Infrastructure Layer
*   **PostgreSQL:** Source of truth. Logically separated databases (`catalog_db`, `orders_db`, `inventory_db`, `bank_db`).
*   **Elasticsearch (Single Node):** Hybrid search engine (BM25 for text, 768-dim Vectors for AI RAG).
*   **Redis:** Shopping cart sessions, Idempotency keys, and LangGraph State Checkpointer.
*   **RabbitMQ:** Message broker for Distributed Transactions (Sagas) and asynchronous events.
*   **MinIO:** S3-compatible object storage for user-uploaded OCR/damage images.

---

## 4. E-Commerce Lifecycle & Workflows

### 4.1 The Order State Machine
Strict, unidirectional physical lifecycle:
1.  `PENDING_PAYMENT` (Initiated by Purchaser)
2.  `PAID` (Triggered by successful Mock Bank deduction)
3.  `PROCESSING` (Seller boxes the item)
4.  `SHIPPED` (Seller passes to logistics)
5.  `OUT_FOR_DELIVERY` (Logistics scanning)
6.  `DELIVERED` (Logistics scanning - unlocks review & refund eligibility)
7.  `REFUND_PENDING` (AI agent requests refund via HITL)
8.  `REFUNDED` (Admin approves)

### 4.2 Checkout Flow (Choreographed Saga Pattern)
To maintain data consistency across services:
1.  **Order Service** creates `PENDING` order -> publishes `OrderCreatedEvent`.
2.  **Ledger Service** deducts Mock Bank funds -> publishes `FundsReservedEvent` (or `PaymentFailedEvent` to rollback).
3.  **Inventory Service** deducts stock -> publishes `StockReservedEvent`.
4.  **Order Service** updates order to `PAID`.

---

## 5. Multi-Agent AI Orchestration (LangGraph)

The AI layer is a stateful Python service interacting with **Together AI** (Llama 3.1 / DeepSeek for text, Llama Vision for images).

### 5.1 The Agent Roster
*   **Router Agent:** Classifies user intent (WISMO, Policy, Refund, Technical).
*   **RAG Agent:** Queries Elasticsearch vectors to answer general queries and summarize user reviews for specific products.
*   **Vision Agent:** Uses Together AI Vision to analyze MinIO-stored images for damage verification and OCR.
*   **Transaction Agent:** Executes REST API tools (e.g., `get_shipping_status()`, `initiate_refund()`).

### 5.2 Multimodal Voice Flow (WebSockets)
1. Flutter frontend streams raw audio via WebSockets to the Python service.
2. Python pipes audio to **Deepgram** for ultra-low latency Speech-to-Text (STT).
3. Transcribed text updates LangGraph state. LLM generates a response.
4. Python streams LLM tokens to **ElevenLabs/Deepgram** for Text-to-Speech (TTS).
5. Audio chunks stream back to Flutter for real-time playback.

### 5.3 AI Guardrails & HITL
*   **Status Guardrail:** AI cannot refund items marked `SHIPPED` (must wait for `DELIVERED`). Pre-shipment items (`PAID`) can be auto-cancelled.
*   **HITL Pause:** If a post-delivery refund is requested, the Python graph triggers an `interrupt_before`, sends a webhook to the Order Service, and pauses via Redis Checkpointer. Admin approval unpauses the graph to execute the refund.
*   **Confused Deputy:** Python service strictly injects the logged-in user's `X-User-Id` into all downstream tool calls so users cannot query others' data.

---

## 6. Data Pipelines & Search Integration

### 6.1 Event-Driven Vectorization (CDC)
1. `ROLE_SELLER` adds a product to Postgres via Catalog Service.
2. Catalog Service publishes `ProductCreatedEvent` to RabbitMQ.
3. Python Worker consumes the event, calls Together AI for a 768-dim embedding.
4. Worker upserts the JSON document + vector into Elasticsearch.
*(Failed API calls are routed to a Dead Letter Queue (DLQ) for retries).*

### 6.2 AI Review Moderation
1. Purchaser submits a review (Status: `PENDING`).
2. Python Worker consumes `ReviewSubmittedEvent`, runs a fast LLM toxicity/spam check.
3. If approved, status updates to `APPROVED`, text is vectorized, and inserted into a dedicated `reviews` index in Elasticsearch for granular AI RAG retrieval.

---

## 7. Observability & CI/CD

### 7.1 Observability
*   **LangSmith:** Natively integrated into Python. Captures agent trajectories, LLM costs, tool call payloads, and runs automated RAGAS evaluations (Faithfulness, Context Precision).
*   **OpenTelemetry (OTel):** Instruments Java services to trace distributed requests (Gateway -> Order -> RabbitMQ -> Ledger).

### 7.2 CI/CD Deployment (GitHub Actions)
*   **Path-Filtered Triggers:** Only the microservice with modified code is rebuilt.
*   **Docker & GHCR:** Builds tagged Docker images (commit SHA) and pushes to GitHub Container Registry.
*   **K3s Rolling Update:** Pipeline securely connects to VPS and executes `kubectl set image` for zero-downtime deployments.

---

## 8. Implementation Phasing
1.  **Phase 1 (Data & Infra):** Stand up VPS, K3s, Postgres, ES, Redis. Generate 100k synthetic items using Python Faker, embed, and ingest.
2.  **Phase 2 (Core Backend):** Build Java microservices, Gateway, JWT Auth, and RabbitMQ Saga checkout flow.
3.  **Phase 3 (Frontend):** Build Flutter Web/Mobile app (Shopping, Cart, Admin Dashboard).
4.  **Phase 4 (AI Layer):** Build LangGraph service, Redis Checkpointer, HTTP Tools, and HITL webhooks.
5.  **Phase 5 (Multimodal & Edge):** Integrate WebSockets/Deepgram for Voice, MinIO/Vision for OCR, and configure LangSmith/CI-CD.