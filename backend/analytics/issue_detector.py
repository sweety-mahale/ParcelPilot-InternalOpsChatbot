"""
Proactive issue detection.
Runs on-demand when ops staff loads the dashboard.
Identifies urgent/unusual patterns across tickets, orders, and accounts.
"""
from datetime import datetime, timezone, timedelta
from typing import Optional
import asyncpg
from config import get_settings

settings = get_settings()

# SLA thresholds by plan (minutes) for P1/P2/P3
# These use current policy v3 defaults — agreements may have stricter SLAs (e.g. Northstar)
SLA_THRESHOLDS = {
    "Enterprise": {"P1": 30, "P2": 60, "P3": 480},
    "Growth": {"P1": 240, "P2": 480, "P3": 1440},
    "Standard": {"P1": 480, "P2": 1440, "P3": 2880},
}

# Northstar has custom SLA (from agreement)
CUSTOM_SLA = {
    "ACCT-001": {"P1": 15, "P2": 60, "P3": 480},  # Northstar: P1=15min 24x7
}

# P1 keyword detection
P1_KEYWORDS = [
    "outage", "all shipment", "every user", "http 500", "500 error",
    "api key", "credential", "exposure", "security", "breach",
    "cannot create", "all creation", "production down",
]

P2_KEYWORDS = [
    "bulk upload", "csv fail", "bulk fail", "intermittent",
]

# Known issue keywords (KI-208)
KNOWN_ISSUE_KEYWORDS = {
    "KI-208": ["bulk upload", "csv", "large file", "3000", "5000", "70%"],
}


def get_snapshot_time() -> datetime:
    snap = settings.dataset_snapshot
    dt = datetime.fromisoformat(snap)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def classify_severity(subject: str, description: str) -> str:
    text = f"{subject} {description}".lower()
    for kw in P1_KEYWORDS:
        if kw in text:
            return "P1"
    for kw in P2_KEYWORDS:
        if kw in text:
            return "P2"
    return "P3"


def get_sla_threshold(plan: str, account_id: str, severity: str) -> int:
    """Returns SLA threshold in minutes, checking custom agreements first."""
    if account_id in CUSTOM_SLA:
        return CUSTOM_SLA[account_id].get(severity, SLA_THRESHOLDS.get(plan, {}).get(severity, 480))
    return SLA_THRESHOLDS.get(plan, {}).get(severity, 480)


def detect_known_issue(subject: str, description: str) -> Optional[str]:
    text = f"{subject} {description}".lower()
    for ki_id, keywords in KNOWN_ISSUE_KEYWORDS.items():
        if sum(1 for kw in keywords if kw in text) >= 2:
            return ki_id
    return None


async def detect_issues(conn: asyncpg.Connection) -> list[dict]:
    snapshot = get_snapshot_time()
    issues = []

    # ── Fetch open tickets with account info ───────────────────────────
    rows = await conn.fetch("""
        SELECT t.*, a.account_name, a.plan, a.csm, a.contract_file
        FROM tickets t
        JOIN accounts a ON t.account_id = a.account_id
        WHERE t.status = 'open'
        ORDER BY t.created_at ASC
    """)

    tickets = [dict(r) for r in rows]

    # ── Rule 1: SLA breach risk + security incidents ───────────────────
    for t in tickets:
        created_dt = t["created_at"]
        if isinstance(created_dt, str):
            created_dt = datetime.fromisoformat(created_dt)
        if created_dt.tzinfo is None:
            created_dt = created_dt.replace(tzinfo=timezone.utc)

        age_minutes = abs((snapshot - created_dt).total_seconds() / 60)
        severity = classify_severity(t["subject"], t["description"] or "")
        threshold = get_sla_threshold(t["plan"], t["account_id"], severity)

        # Security incident → always critical regardless of SLA
        text = f"{t['subject']} {t['description'] or ''}".lower()
        is_security = any(kw in text for kw in ["api key", "credential", "exposure", "security"])

        if is_security:
            issues.append({
                "id": f"SEC-{t['ticket_id']}",
                "priority": "critical",
                "title": f"🔴 {t['ticket_id']}: Possible Security Incident — Immediate Action Required",
                "description": (
                    f"{t['account_name']} ({t['plan']}) reported a potential security issue "
                    f"{round(age_minutes)} minutes ago. "
                    f"SLA for {severity}: {threshold} min. "
                    f"Assigned to: {t.get('assigned_to', 'Unassigned')}."
                ),
                "affected_accounts": [t["account_id"]],
                "account_names": [t["account_name"]],
                "related_tickets": [t["ticket_id"]],
                "csm": t.get("csm"),
                "recommended_action": (
                    "Escalate immediately as P1. Advise customer to rotate any exposed credentials. "
                    "Notify security team."
                ),
                "suggested_query": f"What is the correct escalation procedure for a security incident? Check {t['ticket_id']}.",
                "age_minutes": round(age_minutes),
            })

        # SLA breach (not security — already handled above)
        elif age_minutes > threshold * 0.8 and not is_security:
            pct = round((age_minutes / threshold) * 100)
            is_breached = age_minutes > threshold
            priority = "critical" if is_breached else "high"
            issues.append({
                "id": f"SLA-{t['ticket_id']}",
                "priority": priority,
                "title": f"{'🔴' if is_breached else '🟠'} {t['ticket_id']}: {severity} SLA {'Breached' if is_breached else 'At Risk'} — {t['account_name']}",
                "description": (
                    f"Ticket open for {round(age_minutes)} min. "
                    f"{severity} SLA for {t['plan']} plan: {threshold} min ({pct}% elapsed). "
                    f"Subject: {t['subject']}. "
                    f"Assigned: {t.get('assigned_to', 'Unassigned')}."
                ),
                "affected_accounts": [t["account_id"]],
                "account_names": [t["account_name"]],
                "related_tickets": [t["ticket_id"]],
                "csm": t.get("csm"),
                "recommended_action": (
                    f"{'Immediately escalate' if is_breached else 'Prioritise response now'}. "
                    f"{'SLA already breached.' if is_breached else f'~{round(threshold - age_minutes)} minutes remaining.'}"
                ),
                "suggested_query": f"Investigate {t['ticket_id']} for {t['account_name']} — {severity} issue",
                "age_minutes": round(age_minutes),
            })

        # Known issue match
        ki = detect_known_issue(t["subject"], t["description"] or "")
        if ki:
            issues.append({
                "id": f"KI-{t['ticket_id']}",
                "priority": "medium",
                "title": f"🟡 {t['ticket_id']}: Matches Known Issue {ki}",
                "description": (
                    f"{t['account_name']}'s issue likely matches {ki} "
                    f"(Bulk Upload failures on large CSVs). "
                    f"Workaround available: split CSV into files below 3,000 rows."
                ),
                "affected_accounts": [t["account_id"]],
                "account_names": [t["account_name"]],
                "related_tickets": [t["ticket_id"]],
                "csm": t.get("csm"),
                "recommended_action": f"Apply {ki} workaround. No need to wait for engineering fix.",
                "suggested_query": f"What is the resolution for {ki} for {t['account_name']}?",
                "age_minutes": round(age_minutes),
            })

    # ── Rule 2: Duplicate issues across accounts ───────────────────────
    bulk_tickets = [t for t in tickets if any(kw in (t["subject"] or "").lower() for kw in ["bulk", "upload", "csv"])]
    if len(bulk_tickets) >= 2:
        accounts = list({t["account_id"] for t in bulk_tickets})
        issues.append({
            "id": "PATTERN-BULK-001",
            "priority": "high",
            "title": f"🟠 Pattern: {len(bulk_tickets)} Bulk Upload Issues Across {len(accounts)} Account(s)",
            "description": (
                f"Multiple open tickets report bulk upload failures: "
                f"{', '.join(t['ticket_id'] for t in bulk_tickets)}. "
                f"This likely relates to KI-208."
            ),
            "affected_accounts": accounts,
            "account_names": list({t["account_name"] for t in bulk_tickets}),
            "related_tickets": [t["ticket_id"] for t in bulk_tickets],
            "recommended_action": "Apply KI-208 workaround to all affected accounts. Consider proactive outreach.",
            "suggested_query": "Show all open bulk upload tickets and the KI-208 workaround",
            "age_minutes": None,
        })

    # ── Rule 3: Carrier fault pattern ─────────────────────────────────
    carrier_rows = await conn.fetch("""
        SELECT carrier, COUNT(*) as fault_count, array_agg(order_id) as order_ids
        FROM orders
        WHERE carrier_fault = TRUE
        GROUP BY carrier
        HAVING COUNT(*) >= 2
    """)
    for r in carrier_rows:
        issues.append({
            "id": f"CARRIER-{r['carrier'].replace(' ', '_')}",
            "priority": "high",
            "title": f"🟠 Carrier Pattern: {r['carrier']} — {r['fault_count']} Fault(s) Recorded",
            "description": (
                f"{r['carrier']} has {r['fault_count']} orders with confirmed carrier fault: "
                f"{', '.join(r['order_ids'])}. May affect service credit eligibility."
            ),
            "affected_accounts": [],
            "account_names": [],
            "related_tickets": [],
            "recommended_action": "Investigate if customers have been notified. Check service credit eligibility.",
            "suggested_query": f"Which orders have {r['carrier']} carrier faults and are service credits due?",
            "age_minutes": None,
        })

    # Sort: critical → high → medium
    priority_order = {"critical": 0, "high": 1, "medium": 2}
    issues.sort(key=lambda x: priority_order.get(x["priority"], 3))

    return issues
