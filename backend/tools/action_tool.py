"""
Tool 3: perform_action
State-changing actions: create_escalation, update_ticket, create_followup_task.
Enforces confirmation gate — confirmed=False returns a dry-run preview only.
All executed actions are written to actions_log.
"""
from datetime import datetime, timezone
from langchain_core.tools import tool
import asyncpg
import json


def make_action_tool(conn: asyncpg.Connection, user_email: str, user_role: str):
    @tool
    async def perform_action(
        action_type: str,
        params: str,
        confirmed: bool = False,
    ) -> dict:
        """
        Perform a state-changing action on the ParcelPilot system.

        IMPORTANT: Always call this with confirmed=False first to show the user a preview.
        Only call with confirmed=True after receiving explicit user approval via the UI.

        Action types:
        - "create_escalation": Escalate a ticket with priority and assignee
            params: {"ticket_id": "TKT-xxx", "priority": "P1", "assignee": "Name",
                     "reason": "Why escalating", "account_id": "ACCT-xxx"}
        - "update_ticket": Update ticket fields
            params: {"ticket_id": "TKT-xxx", "status": "closed", "note": "Resolution notes"}
        - "create_followup_task": Create a follow-up task
            params: {"ticket_id": "TKT-xxx", "task": "Description",
                     "assigned_to": "Name", "due_by": "timeframe"}

        Args:
            action_type: Type of action (see above)
            params: JSON string of action parameters
            confirmed: Must be True to actually execute. False = preview only.

        Returns:
            If confirmed=False: preview of what would happen (no changes made)
            If confirmed=True: action receipt with ID and timestamp
        """
        try:
            params_dict = json.loads(params) if isinstance(params, str) else params
        except json.JSONDecodeError:
            return {"error": "params must be valid JSON"}

        # Validate action type
        valid_actions = ["create_escalation", "update_ticket", "create_followup_task"]
        if action_type not in valid_actions:
            return {"error": f"Unknown action_type. Valid: {valid_actions}"}

        # Build human-readable preview
        preview = _build_preview(action_type, params_dict)

        if not confirmed:
            return {
                "status": "preview",
                "confirmed": False,
                "action_type": action_type,
                "params": params_dict,
                "preview": preview,
                "message": (
                    "⚠️ ACTION NOT YET EXECUTED. "
                    "This is a preview. The user must confirm before this action runs."
                ),
            }

        # Enforce execution permissions
        from auth.permissions import has_permission
        perm = f"execute_{action_type}"
        if not has_permission(user_role, perm):
            return {
                "status": "error",
                "error": "Access Denied: Your role does not have permission to perform this action."
            }

        # Execute — write to actions_log (mocked: no real external system call)
        row = await conn.fetchrow(
            """
            INSERT INTO actions_log (user_email, action_type, params, confirmed, result)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id, created_at
            """,
            user_email,
            action_type,
            json.dumps(params_dict),
            True,
            json.dumps({"status": "executed", "preview": preview}),
        )

        return {
            "status": "executed",
            "confirmed": True,
            "action_type": action_type,
            "params": params_dict,
            "preview": preview,
            "receipt": {
                "id": row["id"],
                "created_at": row["created_at"].isoformat(),
                "executed_by": user_email,
            },
            "message": f"✅ Action executed successfully. Log ID: {row['id']}",
        }

    return perform_action


def _build_preview(action_type: str, params: dict) -> str:
    if action_type == "create_escalation":
        return (
            f"Escalate {params.get('ticket_id', 'ticket')} as "
            f"{params.get('priority', 'P2')} to {params.get('assignee', 'CSM')}. "
            f"Reason: {params.get('reason', 'Not specified')}"
        )
    elif action_type == "update_ticket":
        return (
            f"Update {params.get('ticket_id', 'ticket')}: "
            f"status → {params.get('status', 'unchanged')}. "
            f"Note: {params.get('note', 'None')}"
        )
    elif action_type == "create_followup_task":
        return (
            f"Create follow-up task for {params.get('ticket_id', 'ticket')}: "
            f"{params.get('task', 'No description')} — "
            f"assigned to {params.get('assigned_to', 'unassigned')}, "
            f"due {params.get('due_by', 'unspecified')}"
        )
    return str(params)
