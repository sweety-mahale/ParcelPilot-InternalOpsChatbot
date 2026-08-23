# Permission matrix mapping roles to permissions
PERMISSIONS = {
    "support_agent": {
        "read_accounts": True,
        "read_orders": True,
        "read_tickets": True,
        "search_documents": True,
        "execute_escalation": True,
        "execute_update_ticket": False,
        "execute_followup_task": False,
    },
    "operations": {
        "read_accounts": True,
        "read_orders": True,
        "read_tickets": True,
        "search_documents": True,
        "execute_escalation": True,
        "execute_update_ticket": True,
        "execute_followup_task": True,
    },
    "admin": {
        "read_accounts": True,
        "read_orders": True,
        "read_tickets": True,
        "search_documents": True,
        "execute_escalation": True,
        "execute_update_ticket": True,
        "execute_followup_task": True,
    }
}

def has_permission(role: str, permission: str) -> bool:
    """Helper to check if a role is granted a specific permission."""
    # Map legacy 'ops_staff' to 'operations' for backward compatibility
    normalized_role = "operations" if role == "ops_staff" else role
    return PERMISSIONS.get(normalized_role, {}).get(permission, False)
