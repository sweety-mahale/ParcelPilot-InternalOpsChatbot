# Submission Notes — ParcelPilot Internal Operations Assistant

This document contains the required Architecture Note, Product Note, and AI Tool Usage statement for the ParcelPilot assessment submission.

---

## 1. Architecture Note

### Agent Design
The operations assistant is designed as a stateful **LangGraph StateGraph** agent that governs the multi-step reasoning flow:
* **LLM Router Node (`call_model`)**: Evaluates the conversation history and decides whether to output text or issue structured tool calls.
* **Conditional Edge (`should_continue`)**: Inspects the model's output. If tool calls exist, it routes to the tool node; otherwise, it ends the turn.
* **Tool Execution Node**: Runs the selected tools asynchronously.
* **Interruption Gate (`interrupt_node`)**: Pauses the graph whenever a state-changing action is requested with `confirmed=False`. It serializes the action params and sends them to the UI, resuming execution only after a user-initiated HTTP `/confirm` POST request provides `confirmed=True`.

### Tool Design
Tools are decoupled, decentralized Python functions defined dynamically with the caller's identity (JWT-extracted email and role):
* `make_document_search_tool(conn, user_role)`
* `make_data_lookup_tool(conn, user_role)`
* `make_action_tool(conn, user_email, user_role)`

By passing user metadata directly into the tool constructors, security enforcement happens **at the tool execution layer**, blocking unauthorized reads (e.g., Rohit trying to access executive accounts) and unauthorized writes (e.g., Rohit attempting ticket updates or follow-up tasks) before database operations occur.

### Document and Structured-Data Handling
* **Structured Data**: Handled using raw SQL via `asyncpg` to query accounts, orders, tickets, and logs. This is highly optimized, bypassing ORM overhead to keep lookup times under 15ms.
* **Unstructured Documents**: Policy PDFs (Support Policy v3, SOP v4, etc.) are processed, chunked, and embedded locally at build time using the `all-MiniLM-L6-v2` SentenceTransformer model. Embeddings are stored in a PostgreSQL table with the `pgvector` extension and searched via cosine distance similarity matches.

### Source Reliability and Conflict Handling
Hierarchical reliability ranking is enforced across retrieved documents:
1. **Rank 1**: Signed customer agreements (takes absolute precedence over general policies).
2. **Rank 2**: Current Support Policy v3 (supersedes older versions).
3. **Rank 3**: Cancellation & Service Credit SOP v4 + Product Ops Guide.
4. **Rank 4**: Deprecated Support Policy v2 (flagged as deprecated; never used if current policy exists).
5. **Rank 5**: Historical ticket resolutions (flagged as potential guidance errors).

The system prompt instructs the agent to evaluate sources in ascending rank order (lower rank = higher trust). If a conflict occurs (e.g. a customer has custom cancellation terms in their agreement), the model explicitly explains the contract override.

### Major Technical Trade-offs
* **Async Connection Pooling vs. Serverless**: We established a global database connection pool in the FastAPI lifespan to eliminate the 500ms TCP/SSL handshake latency on every HTTP request. If we were to migrate to serverless functions, we would need to trade this pool for a transaction-based connection proxy (like PgBouncer) to prevent database connection exhaustion.
* **Local Embeddings**: Choosing a local embedding model avoids external API costs and rate-limiting bottlenecks, but increases the build size of the container image.

---

## 2. Product Note

### Chosen Client Problem & Addressment
We addressed **Session Persistence & Resiliency** and **User Experience Polish**:
* **Session Persistence**: Implemented `localStorage` syncing for authentication states. In addition, we added a global **unauthorized response interceptor** (`pp_unauthorized` window event) that automatically catches expired `401` JWT responses, clears local storage, and redirects the user back to the login screen instead of crashing or showing dead states.
* **Unified Tool Badge State Transitions**: Redesigned the chat window trace so that the UI replaces the running tool badge (`Querying data...`) in-place when the corresponding completed response (`✓ Checked` or `✓ Data retrieved`) arrives. This eliminates messy duplicate badges and provides a smooth progress tracker.

### Future Roadmap Ideas
1. **Real-time Alert Webhooks**: Integrate Slack or Microsoft Teams webhooks to ping relevant Customer Success Managers (CSMs) immediately when a `critical` proactive issue (e.g., P1 ticket or security breach) is detected by the backend.
2. **Auditable Action Logs Dashboard**: Build a dedicated operations audit panel showing a history of all executed LLM actions (who executed them, the raw parameters, and the Supabase receipt ID).

### Intentional Omissions
* **Token Rotation (Refresh Tokens)**: Kept the session auth to a single secure 24-hour access JWT token instead of implementing complex access/refresh token rotation schemas, focusing instead on robust expiry catch hooks.
* **Database Row-Level Multi-Tenancy**: The database is structured multi-tenant, but isolation is checked at the application/tool layer. True database row-level security (RLS) policies were omitted in the scope of this internal staff dashboard.

### Core Success Metric
* **Average Handling Time (AHT) for Contract Queries**: Measure the reduction in time (e.g., in minutes) spent by support agents researching contract discrepancies. If agents resolve cancellation credit disputes in under 10 seconds rather than opening manual legal agreements, the tool is a major success.

---

## 3. AI Tool Usage Statement

* **Tools Used**: Antigravity AI pair-programming assistant.
* **Usage**:
  * Collaborated on implementing the tool-layer RBAC check functions.
  * Designed the database transaction-isolated integration test suite (`test_rbac.py`) to run assertions without polluting Supabase tables.
  * Refactored the database lifespan pool initialization.
  * Cleaned up dead imports and optimized the frontend chat window badge list updates.
