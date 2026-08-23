from fastapi import APIRouter, Depends
import asyncpg
from routers.auth import require_ops
from analytics.issue_detector import detect_issues
from config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/v1/ops", tags=["ops"])


from fastapi import Request

async def get_conn(request: Request):
    return request.app.state.db_pool


@router.get("/issues")
async def get_issues(
    user: dict = Depends(require_ops),
    conn: asyncpg.Pool = Depends(get_conn),
):
    """Proactive issue detection — runs on-demand when ops dashboard loads."""
    issues = await detect_issues(conn)
    return {
        "issues": issues,
        "total": len(issues),
        "critical": sum(1 for i in issues if i["priority"] == "critical"),
        "high": sum(1 for i in issues if i["priority"] == "high"),
        "medium": sum(1 for i in issues if i["priority"] == "medium"),
    }


@router.get("/tickets")
async def get_tickets(
    status: str = None,
    account_id: str = None,
    user: dict = Depends(require_ops),
    conn: asyncpg.Pool = Depends(get_conn),
):
    query = """
        SELECT t.*, a.account_name, a.plan, a.csm
        FROM tickets t
        JOIN accounts a ON t.account_id = a.account_id
        WHERE 1=1
    """
    params = []
    if status:
        params.append(status)
        query += f" AND t.status = ${len(params)}"
    if account_id:
        params.append(account_id)
        query += f" AND t.account_id = ${len(params)}"
    query += " ORDER BY t.created_at DESC"

    rows = await conn.fetch(query, *params)
    tickets = []
    for r in rows:
        t = dict(r)
        if t.get("historical_resolution"):
            t["historical_resolution_warning"] = "⚠️ Historical context — may be incorrect"
        tickets.append(t)
    return {"tickets": tickets, "count": len(tickets)}


@router.get("/accounts")
async def get_accounts(
    user: dict = Depends(require_ops),
    conn: asyncpg.Pool = Depends(get_conn),
):
    rows = await conn.fetch("SELECT * FROM accounts ORDER BY plan, account_name")
    return {"accounts": [dict(r) for r in rows], "count": len(rows)}


@router.get("/stats")
async def get_stats(
    user: dict = Depends(require_ops),
    conn: asyncpg.Pool = Depends(get_conn),
):
    """Dashboard summary stats."""
    total_tickets = await conn.fetchval("SELECT COUNT(*) FROM tickets")
    open_tickets = await conn.fetchval("SELECT COUNT(*) FROM tickets WHERE status = 'open'")
    total_orders = await conn.fetchval("SELECT COUNT(*) FROM orders")
    recent_actions = await conn.fetchval("SELECT COUNT(*) FROM actions_log WHERE confirmed = TRUE")
    return {
        "total_tickets": total_tickets,
        "open_tickets": open_tickets,
        "total_orders": total_orders,
        "executed_actions": recent_actions,
    }
