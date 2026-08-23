from typing import TypedDict, Annotated, Sequence, Optional
from langchain_core.messages import BaseMessage
import operator


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    # Pending action waiting for user confirmation
    pending_action: Optional[dict]
    # Whether user has confirmed the pending action
    action_confirmed: Optional[bool]
    # Thread/session ID for interrupt/resume
    thread_id: str
    # Staff user who initiated this session
    user_email: str
