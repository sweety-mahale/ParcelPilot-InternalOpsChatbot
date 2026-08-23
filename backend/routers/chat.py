import uuid
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from routers.auth import require_ops
from agent.ops_agent import stream_agent_response, resume_after_confirmation
import asyncpg
from config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


class Message(BaseModel):
    role: str      # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[Message] = []
    thread_id: str = ""


class ConfirmRequest(BaseModel):
    thread_id: str
    confirmed: bool


@router.post("/stream")
async def chat_stream(
    req: ChatRequest,
    request: Request,
    user: dict = Depends(require_ops),
):
    thread_id = req.thread_id or str(uuid.uuid4())
    user_email = user.get("email", "unknown")
    pool = request.app.state.db_pool

    async def generate():
        async for event in stream_agent_response(
            conn=pool,
            user_email=user_email,
            thread_id=thread_id,
            message=req.message,
            history=[m.dict() for m in req.history],
        ):
            yield event

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.post("/confirm")
async def confirm_action(
    req: ConfirmRequest,
    request: Request,
    user: dict = Depends(require_ops),
):
    user_email = user.get("email", "unknown")
    pool = request.app.state.db_pool

    async def generate():
        async for event in resume_after_confirmation(
            conn=pool,
            user_email=user_email,
            thread_id=req.thread_id,
            confirmed=req.confirmed,
        ):
            yield event

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )
