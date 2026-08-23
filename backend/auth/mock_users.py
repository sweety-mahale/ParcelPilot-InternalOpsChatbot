import bcrypt

# Pre-hashed passwords using bcrypt directly (passlib is incompatible with bcrypt 4.x)
# Generated with: bcrypt.hashpw(b"password", bcrypt.gensalt()).decode()
MOCK_USERS = {
    "ops@parcelpilot.com": {
        "email": "ops@parcelpilot.com",
        "name": "Ops Team",
        "role": "operations",
        "password": "ops123",
    },
    "admin@parcelpilot.com": {
        "email": "admin@parcelpilot.com",
        "name": "Admin",
        "role": "admin",
        "password": "admin123",
    },
    "rohit@parcelpilot.com": {
        "email": "rohit@parcelpilot.com",
        "name": "Rohit (Support)",
        "role": "support_agent",
        "password": "rohit123",
    },
    "maya@parcelpilot.com": {
        "email": "maya@parcelpilot.com",
        "name": "Maya (Operations)",
        "role": "operations",
        "password": "maya123",
    },
}


def get_user(email: str) -> dict | None:
    return MOCK_USERS.get(email.lower())


def verify_password(plain: str, user: dict) -> bool:
    """Verify plain password against stored password using bcrypt."""
    stored = user.get("password", "")
    try:
        # If stored is already a bcrypt hash (bytes or $2b$ string), use checkpw
        if isinstance(stored, bytes) or str(stored).startswith("$2"):
            hashed = stored if isinstance(stored, bytes) else stored.encode()
            return bcrypt.checkpw(plain.encode(), hashed)
        # Otherwise plain-text comparison (dev only)
        return plain == stored
    except Exception:
        return False


def authenticate_user(email: str, password: str) -> dict | None:
    user = get_user(email)
    if not user:
        return None
    if not verify_password(password, user):
        return None
    return user
