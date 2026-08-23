# ParcelPilot Ops — Product Note

## 1. Additional Client Problem Chosen

### Proactive Issue Detection

I chose to address **Problem 1: Proactive Issue Detection**.

A normal support chatbot is reactive: an operator has to ask a question before the system can help. ParcelPilot also needs visibility into issues that deserve attention without requiring an operator to discover them manually.

The application therefore includes a **Proactive Issues** panel in the internal operations dashboard.

The dashboard currently surfaces issues such as:

- P1 / critical tickets
- Tickets that have breached or are approaching SLA
- Potential security incidents
- Tickets matching known issues
- Problems affecting multiple customers or indicating recurring patterns

For example, the dashboard can identify:

> **TKT-505 — Possible Security Incident — Immediate Action Required**

The operator can then select the issue and investigate it through the Ops Assistant.

### Why I chose this problem

This feature complements the chatbot rather than duplicating it.

The chatbot answers:

> "What is happening with this ticket?"

The proactive issue view answers:

> "What should I pay attention to right now?"

This makes the system useful as an internal operations tool rather than only as a question-answering interface.

---

## 2. How It Is Addressed

The current implementation uses the supplied ticket and operational data to detect important conditions.

Examples include:

- P1 severity
- Security-related ticket subjects/descriptions
- SLA-related conditions
- Known-issue matches
- Multiple related operational problems

The detected issues are displayed with severity indicators and relevant ticket/account information.

The user can then investigate an issue directly in the chatbot, where the agent can combine structured data and authoritative documents to provide a grounded answer.

I intentionally used deterministic/rule-based detection for the assessment rather than introducing a separate machine-learning anomaly detection system. This keeps the behaviour explainable and makes it easier for an operations user to understand why an issue was surfaced.

---

## 3. What Else I Would Build for ParcelPilot

If this were developed further, I would add:

### Trend and Incident Clustering

Automatically group similar tickets over time and identify emerging problems affecting multiple customers.

### SLA Risk Prediction

Instead of only detecting an SLA breach after it happens, estimate which tickets are likely to breach their SLA and prioritise them.

### Issue Lifecycle

Allow operators to acknowledge, assign, investigate, and resolve proactive issues while maintaining an audit trail.

### Better Notifications

Allow authorised users to receive notifications for high-severity issues rather than requiring them to keep the dashboard open.

### Production Authentication

Replace the mocked demo users with enterprise SSO and a centrally managed role/permission system.

---

## 4. What I Intentionally Left Out

I intentionally kept the submission focused on the assessment requirements.

I did not implement:

- Full enterprise SSO / identity-provider integration
- Real external ticketing-system integrations
- Real Slack or paging integrations
- A production-grade anomaly-detection ML pipeline
- Complex workflow automation
- Large-scale distributed infrastructure
- Automatic execution of sensitive actions without confirmation

The assessment permits mocked authentication and locally mocked state-changing actions, so implementing these production systems would add complexity without materially improving the demonstration of the core solution.

---

## 5. Success Metric

The primary metric I would use is:

### Mean Time to Detect (MTTD) for Important Support Issues

Measure the time between an issue becoming detectable in the operational data and an authorised operator becoming aware of it.

The goal would be to reduce the time required to identify:

- P1 incidents
- SLA breaches
- Recurring customer issues
- Security-related incidents

A useful product outcome would be a measurable reduction in MTTD compared with a workflow where operators discover issues only through manual ticket review or reactive chatbot queries.