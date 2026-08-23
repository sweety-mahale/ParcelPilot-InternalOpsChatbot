"""
Tool 2: query_structured_data
Structured data lookup across accounts, orders, and tickets.
Includes computed fields: SLA breach status, credit eligibility, cancellation fee logic.
All data access is logged for audit purposes.
"""
from typing import Optional
from datetime import datetime, timezone
from langchain_core.tools import tool
import asyncpg
from config import get_settings

settings = get_settings()


def get_snapshot_time() -> datetime:
    """Return dataset reference time — used instead of system clock for all calculations."""
    snap = settings.dataset_snapshot
    dt = datetime.fromisoformat(snap)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def make_data_lookup_tool(conn: asyncpg.Connection, user_role: str):
    @tool
    async def query_structured_data(
        entity: str,
        identifier: Optional[str] = None,
        filters: Optional[str] = None,
    ) -> dict:
        """
        Query ParcelPilot's structured operational data: accounts, orders, tickets.

        Supports multi-step reasoning: look up an order, find its account,
        then check the account's plan/contract to determine applicable rules.

        Entity types:
        - "account": Look up a specific account by account_id
        - "order": Look up a specific order by order_id (includes computed fields)
        - "ticket": Look up a specific ticket by ticket_id
        - "orders_for_account": All orders for an account
        - "tickets_for_account": All tickets for an account
        - "all_open_tickets": All open tickets across all accounts (ops use)
        - "all_accounts": All accounts summary
        - "account_health": Full health snapshot for an account

        Args:
            entity: The type of data to retrieve (see above)
            identifier: account_id, order_id, or ticket_id (required for single lookups)
            filters: Optional JSON string of additional filters, e.g. '{"status": "open"}'

        Returns:
            Structured data with computed fields for time-based calculations.
            Reference time used: dataset snapshot (2026-08-16 11:00 IST), not system clock.
        """
        from auth.permissions import has_permission

        # Map entity type to required permission
        permission_map = {
            "account": "read_accounts",
            "all_accounts": "read_accounts",
            "account_health": "read_accounts",
            "order": "read_orders",
            "orders_for_account": "read_orders",
            "ticket": "read_tickets",
            "tickets_for_account": "read_tickets",
            "all_open_tickets": "read_tickets",
        }

        req_perm = permission_map.get(entity)
        if req_perm and not has_permission(user_role, req_perm):
            return {
                "status": "error",
                "error": "Access Denied: You are not authorized to access this resource."
            }

        snapshot = get_snapshot_time()

        if entity == "account":
            if not identifier:
                return {"error": "identifier (account_id) required"}
            row = await conn.fetchrow("SELECT * FROM accounts WHERE account_id = $1", identifier)
            if not row:
                return {"found": False, "message": f"Account {identifier} not found"}
            return {"found": True, "account": dict(row)}

        elif entity == "order":
            if not identifier:
                return {"error": "identifier (order_id) required"}
            row = await conn.fetchrow("SELECT * FROM orders WHERE order_id = $1", identifier)
            if not row:
                return {"found": False, "message": f"Order {identifier} not found"}

            r = dict(row)
            # Computed fields
            booked_at = r.get("booked_at")
            pickup_end = r.get("pickup_window_end")
            pickup_actual = r.get("pickup_actual_at")
            cancel_req = r.get("cancellation_requested_at")

            if booked_at and cancel_req:
                mins_since_booking = (
                    (cancel_req if isinstance(cancel_req, datetime) else datetime.fromisoformat(str(cancel_req)))
                    - (booked_at if isinstance(booked_at, datetime) else datetime.fromisoformat(str(booked_at)))
                ).total_seconds() / 60
                r["minutes_since_booking_when_cancel_requested"] = round(mins_since_booking, 1)

            # Service credit eligibility (default SOP — agreements may override)
            if pickup_end and not pickup_actual:
                pickup_end_dt = pickup_end if isinstance(pickup_end, datetime) else datetime.fromisoformat(str(pickup_end))
                mins_late = (snapshot - pickup_end_dt).total_seconds() / 60
                r["minutes_past_pickup_window_end"] = round(mins_late, 1)
                r["default_credit_eligible"] = (
                    mins_late > 120  # SOP: >2 hours
                    and r.get("carrier_fault") is True
                    and r.get("customer_fault") is not True
                )
                if r["default_credit_eligible"]:
                    fee = float(r.get("shipment_fee_inr") or 0)
                    default_credit = min(500, fee * 0.10)
                    r["default_credit_amount_inr"] = round(default_credit, 2)
                    r["credit_note"] = "Default SOP credit. Check customer agreement — may override amount or threshold."

            return {"found": True, "order": r, "reference_time": snapshot.isoformat()}

        elif entity == "ticket":
            if not identifier:
                return {"error": "identifier (ticket_id) required"}
            row = await conn.fetchrow("SELECT * FROM tickets WHERE ticket_id = $1", identifier)
            if not row:
                return {"found": False, "message": f"Ticket {identifier} not found"}
            r = dict(row)
            if r.get("historical_resolution"):
                r["historical_resolution_warning"] = (
                    "⚠️ This historical resolution is context only and may be incorrect. "
                    "Always verify against current policy and customer agreement."
                )
            return {"found": True, "ticket": r}

        elif entity == "orders_for_account":
            if not identifier:
                return {"error": "identifier (account_id) required"}
            rows = await conn.fetch("SELECT * FROM orders WHERE account_id = $1 ORDER BY booked_at DESC", identifier)
            return {"found": True, "account_id": identifier, "orders": [dict(r) for r in rows], "count": len(rows)}

        elif entity == "tickets_for_account":
            if not identifier:
                return {"error": "identifier (account_id) required"}
            rows = await conn.fetch("SELECT * FROM tickets WHERE account_id = $1 ORDER BY created_at DESC", identifier)
            tickets = []
            for r in rows:
                t = dict(r)
                if t.get("historical_resolution"):
                    t["historical_resolution_warning"] = "⚠️ Historical context only — may be incorrect"
                tickets.append(t)
            return {"found": True, "account_id": identifier, "tickets": tickets, "count": len(tickets)}

        elif entity == "all_open_tickets":
            rows = await conn.fetch(
                """
                SELECT t.*, a.account_name, a.plan, a.csm
                FROM tickets t
                JOIN accounts a ON t.account_id = a.account_id
                WHERE t.status = 'open'
                ORDER BY t.created_at ASC
                """)
            tickets = []
            for r in rows:
                t = dict(r)
                created = t.get("created_at")
                if created:
                    created_dt = created if isinstance(created, datetime) else datetime.fromisoformat(str(created))
                    t["age_minutes"] = round((snapshot - created_dt).total_seconds() / 60, 1)
                tickets.append(t)
            return {"found": True, "open_tickets": tickets, "count": len(tickets), "reference_time": snapshot.isoformat()}

        elif entity == "all_accounts":
            rows = await conn.fetch("SELECT * FROM accounts ORDER BY plan, account_name")
            return {"found": True, "accounts": [dict(r) for r in rows], "count": len(rows)}

        elif entity == "account_health":
            if not identifier:
                return {"error": "identifier (account_id) required"}
            account = await conn.fetchrow("SELECT * FROM accounts WHERE account_id = $1", identifier)
            if not account:
                return {"found": False}
            orders = await conn.fetch(
                "SELECT * FROM orders WHERE account_id = $1 ORDER BY booked_at DESC", identifier)
            tickets = await conn.fetch(
                "SELECT * FROM tickets WHERE account_id = $1 ORDER BY created_at DESC", identifier)
            open_tickets = [t for t in tickets if t["status"] == "open"]
            return {
                "found": True,
                "account": dict(account),
                "total_orders": len(orders),
                "total_tickets": len(tickets),
                "open_tickets": len(open_tickets),
                "open_ticket_subjects": [t["subject"] for t in open_tickets],
                "recent_orders": [dict(o) for o in orders[:3]],
            }

        else:
            return {
                "error": f"Unknown entity type: {entity}",
                "valid_entities": [
                    "account", "order", "ticket",
                    "orders_for_account", "tickets_for_account",
                    "all_open_tickets", "all_accounts", "account_health"
                ],
            }

    return query_structured_data
