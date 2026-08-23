# ParcelPilot Ops --- Architecture Note

## 1. Overview

ParcelPilot Ops is an internal operations chatbot for authorised support
and operations staff.

The system combines: - Role-based access control - An agentic chatbot
with multiple tools - Document retrieval using RAG - Structured-data
lookup and calculations - State-changing actions with explicit
confirmation - Proactive issue detection - Source ranking and conflict
handling

The architecture is intentionally simple and focused on the assessment
requirements.

------------------------------------------------------------------------

## 2. High-Level Architecture

``` text
Web Frontend
     |
     | HTTP / API
     v
FastAPI Backend
     |
     +------------------+
     |                  |
     v                  v
Agent / LangGraph    Analytics
     |
     +-------------------+-------------------+
     |                   |                   |
     v                   v                   v
Document Search     Structured Data     State-Changing
/RAG Tool           Tool               Action Tools
     |                   |                   |
     v                   v                   v
PostgreSQL +        PostgreSQL        Action / Audit
pgvector            operational data logs
```

The frontend provides the internal operations interface. The FastAPI
backend is the security and orchestration boundary. The agent chooses
the appropriate tools, while the backend enforces permissions before any
protected operation is executed.

------------------------------------------------------------------------

## 3. Agent Design

The chatbot uses an agent-oriented workflow to decide which information
sources or tools are required.

It has three main tool categories.

### 3.1 Document Search / Retrieval

Used for: - Support policies - Customer agreements - SOPs - Product
documentation - Other supplied operational documents

The retrieval layer returns relevant chunks together with source
metadata.

### 3.2 Structured-Data Lookup / Calculation

Used for: - Customer accounts - Orders - Tickets - Ticket status and
severity - SLA information - Date and time calculations

This ensures operational facts come from structured application data
instead of being invented by the model.

### 3.3 State-Changing Actions

The action layer supports operations such as: - Creating an escalation -
Updating a ticket - Creating a follow-up task

Actions are permission-controlled and require explicit confirmation
before execution.

------------------------------------------------------------------------

## 4. Role-Based Access Control

Access control is enforced in the backend/tool layer rather than relying
only on LLM instructions.

The current demo roles are:

  -----------------------------------------------------------------------
  Role                    User                    Access
  ----------------------- ----------------------- -----------------------
  Support Agent           Rohit                   Read operational data,
                                                  search documents, and
                                                  execute permitted
                                                  escalation actions

  Operations              Maya                    Read operational data,
                                                  search documents, and
                                                  execute ticket/task
                                                  actions

  Admin                   Admin                   Full operational access
  -----------------------------------------------------------------------

Permissions are represented explicitly in the backend and checked before
protected tools execute.

For example:

``` python
def has_permission(role: str, permission: str) -> bool:
    return PERMISSIONS.get(role, {}).get(permission, False)
```

The demo users are mocked for the assessment. In production, these roles
would normally come from an enterprise identity provider.

------------------------------------------------------------------------

## 5. Document and RAG Pipeline

The document pipeline follows:

``` text
Documents
   |
Text extraction
   |
Chunking
   |
Embeddings
   |
PostgreSQL + pgvector
   |
Similarity search
   |
Relevant chunks
   |
Agent / LLM
```

The current embedding model is `all-MiniLM-L6-v2` from Sentence
Transformers.

It produces 384-dimensional embeddings and is used for semantic
similarity search with PostgreSQL/pgvector.

A local embedding model was selected because it is lightweight and
avoids adding another external service for the supplied document set.

------------------------------------------------------------------------

## 6. Source Reliability and Conflict Handling

A central design goal is to avoid blindly following the first retrieved
document.

Sources are assigned a reliability/precedence rank:

``` text
Rank 1 → Signed customer agreement
Rank 2 → Current support policy
Rank 3 → Current SOP / product guide
Lower ranks → Historical or deprecated material
```

When sources disagree, the higher-authority source takes precedence.

For example, if a general SOP says a cancellation fee applies but a
signed customer agreement explicitly waives that fee, the signed
agreement governs the answer for that customer.

The response should make the precedence decision visible rather than
silently hiding the conflict.

Deprecated documents are also identified so older policy versions do not
override current guidance.

------------------------------------------------------------------------

## 7. Structured Data + Documents

Many operational questions require multiple sources.

For example:

> Is LumenWorks eligible for a service credit on ORD-2002?

The system may need to:

1.  Look up the order.
2.  Identify the account.
3.  Retrieve the customer's agreement.
4.  Retrieve the applicable SOP.
5.  Compare the current time with the scheduled pickup window.
6.  Apply the agreement-specific threshold.
7.  Calculate or determine the applicable credit.
8.  Present the decision with supporting sources.

This is why the agent can combine structured-data lookup and document
retrieval in one request.

------------------------------------------------------------------------

## 8. State-Changing Actions and Confirmation

The state-changing flow is:

``` text
User request
     |
Agent identifies action
     |
Permission check
     |
Prepare action
     |
Show preview
     |
Ask for explicit confirmation
     |
User confirms
     |
Permission checked again
     |
Execute action
     |
Record action / audit log
```

A model-generated action is never treated as sufficient authorization by
itself.

If the user's role does not have permission, the backend rejects the
action.

This protects the system even if the LLM incorrectly decides that an
operation should be performed.

------------------------------------------------------------------------

## 9. Multi-Step Requests

The agent supports requests that require multiple tools or sources.

For example:

> Show all open P1 tickets and check whether any have breached their
> SLA.

The workflow can combine: - Structured ticket lookup - Account lookup -
Document retrieval for P1 definitions - Customer-specific agreement
lookup - SLA/time calculations

The final response combines the results into one grounded operational
answer.

The UI also exposes progress such as: - Querying data - Searching
documents - Data retrieved - Authoritative chunks found - Preparing
action - Preview

This makes the agent's work more transparent.

------------------------------------------------------------------------

## 10. Proactive Issue Detection

The additional client problem selected for the submission is **Proactive
Issue Detection**.

Instead of waiting for an operator to ask a question, the internal
dashboard surfaces potentially important issues.

The current implementation highlights examples such as: - P1 / critical
tickets - Tickets approaching or exceeding SLA - Multiple tickets
related to known issues - Potential security incidents - Recurring
customer problems

For example:

``` text
TKT-505
Possible Security Incident — Immediate Action Required
Severity: P1 Critical
Account: Axis Labs
```

The operator can then investigate the issue through the chatbot.

The current implementation uses the supplied operational data and
deterministic issue-detection logic rather than introducing a separate
ML anomaly-detection service. This keeps the feature explainable and
appropriately scoped for the assessment.

------------------------------------------------------------------------

## 11. Trust and Reliability

The system addresses reliability through several layers.

### Source grounding

Answers are grounded in retrieved documents and structured data.

### Source precedence

Higher-authority sources override lower-authority sources when
applicable.

### Deprecated-source handling

Older/deprecated policies are identified and should not be treated as
current guidance.

### Conflict visibility

When sources disagree, the response can explicitly identify the
discrepancy and explain which source governs.

### Action permissions

The LLM cannot bypass backend permissions.

### Confirmation

State-changing actions require explicit user confirmation.

### Human intervention

If the system cannot confidently resolve a conflict or the requested
action is outside the user's permissions, it should avoid silently
executing the action and recommend human review.

------------------------------------------------------------------------

## 12. Backend Structure

The backend is organised into focused modules:

``` text
backend/
├── agent/
├── analytics/
├── auth/
├── core/
├── ingestion/
├── routers/
├── tools/
├── alembic/
├── config.py
├── main.py
├── requirements.txt
└── docker-compose.yml
```

### `agent/`

Agent orchestration and LangGraph workflow.

### `analytics/`

Proactive issue detection and operational analytics.

### `auth/`

Authentication, demo users, roles, and permission checks.

### `core/`

Shared application/database configuration and core utilities.

### `ingestion/`

Document ingestion and indexing.

### `tools/`

Agent tools for document retrieval, structured-data operations, and
state-changing actions.

### `routers/`

FastAPI API endpoints.

------------------------------------------------------------------------

## 13. Frontend

The frontend provides: - Staff login - Demo role selection - Proactive
issue panel - Chat interface - Tool execution indicators -
Source/citation display - Action previews and results - Current user and
role visibility

The UI is intentionally focused on operational usability rather than
adding unnecessary screens.

------------------------------------------------------------------------

## 14. Major Technical Trade-offs

### PostgreSQL + pgvector instead of a separate vector database

**Decision:** Use PostgreSQL and pgvector.

**Reason:** The application already needs structured operational data.
Keeping semantic retrieval and structured data in PostgreSQL reduces
infrastructure complexity.

### Local embeddings instead of a hosted embedding API

**Decision:** Use `all-MiniLM-L6-v2`.

**Reason:** It is lightweight and inexpensive to run locally and is
sufficient for the supplied document set.

### Mock authentication instead of enterprise SSO

**Decision:** Use mocked users for the assessment.

**Reason:** The assessment permits mocked authentication and roles. A
full identity provider would add complexity without improving the
demonstration of the core agent functionality.

### Local/mock state-changing actions

**Decision:** Actions are implemented locally and recorded in the
application.

**Reason:** The assessment explicitly allows state-changing actions to
be mocked.

### Deterministic proactive detection

**Decision:** Use the supplied ticket/order data and rule-based
detection for the current implementation.

**Reason:** This demonstrates useful proactive operations signals
without introducing an unnecessary anomaly-detection ML pipeline.

------------------------------------------------------------------------

## 15. Security Boundary

The most important security boundary is the backend/tool layer.

The architecture does not assume that the LLM will correctly enforce
permissions by itself.

Before a protected operation, the backend verifies:

1.  The current user.
2.  The user's role.
3.  Whether that role has the requested permission.
4.  Whether confirmation has been provided for a state-changing
    operation.

This is particularly important because the chatbot can access sensitive
customer and operational information.

------------------------------------------------------------------------

## 16. Current Scope

The submission focuses on demonstrating the assessment requirements:

-   Role-based access
-   Three distinct agent tool categories
-   RAG over supplied documents
-   Structured operational data lookup
-   State-changing actions
-   Explicit action confirmation
-   Multi-step requests
-   Source ranking and conflict handling
-   Proactive issue detection
-   Simple internal operations UI

The implementation intentionally avoids unnecessary production
infrastructure that is outside the scope of the assessment.
