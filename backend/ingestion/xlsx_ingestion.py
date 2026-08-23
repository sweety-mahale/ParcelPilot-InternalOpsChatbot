from typing import Optional
import asyncio
import os
import sys
from pathlib import Path
from datetime import timezone, datetime

import openpyxl
import asyncpg

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import get_settings

settings = get_settings()


def parse_dt(val) -> Optional[datetime]:
    """Parse datetime value from Excel cell (string or datetime). Returns datetime object."""
    if val is None:
        return None
    if isinstance(val, datetime):
        if val.tzinfo is None:
            val = val.replace(tzinfo=timezone.utc)
        return val
    if isinstance(val, str) and val.strip():
        try:
            dt = datetime.fromisoformat(val.strip())
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            return None
    return None


async def ingest_excel(conn):
    data_dir = Path(settings.data_dir)
    xlsx_path = data_dir / "ParcelPilot_Assessment_Data.xlsx"

    if not xlsx_path.exists():
        print(f"  [SKIP] Excel file not found at {xlsx_path}")
        return

    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)

    # ── Dataset snapshot ──────────────────────────────────────────────
    readme_ws = wb["README"]
    snapshot_val = None
    for row in readme_ws.iter_rows(values_only=True):
        if row[0] == "Dataset snapshot":
            snapshot_val = str(row[1])
            break
    if snapshot_val:
        await conn.execute(
            "INSERT INTO dataset_snapshot (key, value) VALUES ($1, $2) ON CONFLICT (key) DO UPDATE SET value = $2",
            "snapshot_time",
            snapshot_val,
        )
        print(f"  [XLSX] Dataset snapshot: {snapshot_val}")

    # ── Accounts ──────────────────────────────────────────────────────
    acc_ws = wb["accounts"]
    headers = [c.value for c in next(acc_ws.iter_rows(max_row=1))]
    count = 0
    for row in acc_ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        r = dict(zip(headers, row))
        await conn.execute(
            """
            INSERT INTO accounts
                (account_id, account_name, plan, status, csm, contract_file, premium_support, notes)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
            ON CONFLICT (account_id) DO NOTHING
            """,
            r["account_id"], r["account_name"], r["plan"], r["status"],
            r.get("csm"), r.get("contract_file"),
            bool(r.get("premium_support")), r.get("notes"),
        )
        count += 1
    print(f"  [XLSX] Accounts inserted: {count}")

    # ── Orders ────────────────────────────────────────────────────────
    ord_ws = wb["orders"]
    headers = [c.value for c in next(ord_ws.iter_rows(max_row=1))]
    count = 0
    for row in ord_ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        r = dict(zip(headers, row))
        await conn.execute(
            """
            INSERT INTO orders
                (order_id, account_id, carrier, status, booked_at,
                 pickup_window_start, pickup_window_end, pickup_actual_at,
                 shipment_fee_inr, carrier_fault, customer_fault,
                 cancellation_requested_at, notes)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
            ON CONFLICT (order_id) DO NOTHING
            """,
            r["order_id"], r["account_id"], r.get("carrier"), r.get("status"),
            parse_dt(r.get("booked_at")),
            parse_dt(r.get("pickup_window_start")),
            parse_dt(r.get("pickup_window_end")),
            parse_dt(r.get("pickup_actual_at")),
            r.get("shipment_fee_inr"),
            bool(r.get("carrier_fault")), bool(r.get("customer_fault")),
            parse_dt(r.get("cancellation_requested_at")),
            r.get("notes"),
        )
        count += 1
    print(f"  [XLSX] Orders inserted: {count}")

    # ── Tickets ───────────────────────────────────────────────────────
    tkt_ws = wb["tickets"]
    headers = [c.value for c in next(tkt_ws.iter_rows(max_row=1))]
    count = 0
    for row in tkt_ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        r = dict(zip(headers, row))
        await conn.execute(
            """
            INSERT INTO tickets
                (ticket_id, account_id, created_at, status, subject,
                 description, channel, assigned_to, last_customer_message_at,
                 historical_resolution)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
            ON CONFLICT (ticket_id) DO NOTHING
            """,
            r["ticket_id"], r["account_id"],
            parse_dt(r.get("created_at")),
            r.get("status"), r.get("subject"), r.get("description"),
            r.get("channel"), r.get("assigned_to"),
            parse_dt(r.get("last_customer_message_at")),
            r.get("historical_resolution"),
        )
        count += 1
    print(f"  [XLSX] Tickets inserted: {count}")
