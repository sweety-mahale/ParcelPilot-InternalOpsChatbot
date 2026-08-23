from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from auth.jwt_handler import create_access_token, decode_token
from auth.mock_users import authenticate_user

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    user: dict


def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    payload = decode_token(token)
    return payload


def require_ops(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") not in ("support_agent", "operations", "admin", "ops_staff"):
        raise HTTPException(status_code=403, detail="Operations staff access required")
    return user


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    user = authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token_data = {
        "sub": user["email"],
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
    }
    token = create_access_token(token_data)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user={"email": user["email"], "name": user["name"], "role": user["role"]},
    )


@router.get("/me")
async def me(user: dict = Depends(require_ops)):
    return {"email": user.get("email"), "name": user.get("name"), "role": user.get("role")}
