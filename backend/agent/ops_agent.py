"""
LangGraph ops agent.
Graph: router → tools (with interrupt before action) → response
Supports interrupt/resume for action confirmation.
"""
import json
import asyncpg
from typing import AsyncIterator, Union
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver

from auth.mock_users import get_user
from agent.graph_state import AgentState
from agent.prompts import OPS_SYSTEM_PROMPT
from tools.document_search import make_document_search_tool
from tools.data_lookup import make_data_lookup_tool
from tools.action_tool import make_action_tool
from config import get_settings

settings = get_settings()

# Global in-memory checkpointer for thread state persistence across API requests
_memory = MemorySaver()


def build_agent(conn: Union[asyncpg.Connection, asyncpg.Pool], user_email: str):
    """Build a LangGraph agent graph for an ops staff session."""
    user = get_user(user_email) or {}
    user_role = user.get("role", "ops_staff")

    # Instantiate tools bound to this DB connection + user
    search_tool = make_document_search_tool(conn, user_role)
    data_tool = make_data_lookup_tool(conn, user_role)
    action_tool = make_action_tool(conn, user_email, user_role)

    all_tools = [search_tool, data_tool, action_tool]
    action_tool_names = {"perform_action"}

    # LLM with tool binding
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash",
        google_api_key=settings.google_api_key,
        thinking_config={
            "thinking_level": "low",
            "include_thoughts": True,
        },
        streaming=False,
    ).bind_tools(all_tools)

    system_prompt = OPS_SYSTEM_PROMPT.replace(
        "{dataset_snapshot}", settings.dataset_snapshot
    )

    # ── Nodes ─────────────────────────────────────────────────────────

    async def call_model(state: AgentState) -> dict:
        """Router/LLM node — decides which tools to call or generates response."""
        messages = list(state["messages"])
        
        # Inject dummy base64 thought signatures for tool call history items
        # to prevent "Function call is missing a thought_signature" API validation crashes.
        for idx, msg in enumerate(messages):
            if isinstance(msg, AIMessage) and msg.tool_calls:
                if "__gemini_function_call_thought_signatures__" not in msg.additional_kwargs:
                    msg.additional_kwargs["__gemini_function_call_thought_signatures__"] = {}
                
                # Base64 string of b"skip_thought_signature_validator"
                dummy_sig = "c2tpcF90aG91Z2h0X3NpZ25hdHVyZV92YWxpZGF0b3I="
                
                for tc in msg.tool_calls:
                    tc_id = tc.get("id")
                    if tc_id:
                        msg.additional_kwargs["__gemini_function_call_thought_signatures__"][tc_id] = dummy_sig
                
                # Reconstruct and inject a matching thinking content block to satisfy position 2 constraints
                if not msg.content or isinstance(msg.content, str):
                    msg.content = [
                        {
                            "type": "thinking",
                            "thinking": "Analyzing structured data queries.",
                            "signature": dummy_sig
                        }
                    ]
                print(f"[DEBUG LOG] Msg {idx} post-injection kwargs: {msg.additional_kwargs}, content={msg.content}", flush=True)

        full_messages = [SystemMessage(content=system_prompt)] + messages
        response = await llm.ainvoke(full_messages)
        return {"messages": [response]}

    async def should_continue(state: AgentState) -> str:
        """Edge function — route to tools or end."""
        last = state["messages"][-1]
        if not hasattr(last, "tool_calls") or not last.tool_calls:
            return END
        return "tools"

    async def should_continue_after_tools(state: AgentState) -> str:
        """Route to interrupt if any tool returned a preview, otherwise go back to agent."""
        messages = state["messages"]
        for m in reversed(messages):
            if isinstance(m, ToolMessage):
                try:
                    content = json.loads(m.content) if isinstance(m.content, str) else m.content
                    if isinstance(content, dict) and content.get("status") == "preview":
                        return "interrupt"
                except Exception:
                    pass
            else:
                break
        return "agent"

    async def interrupt_node(state: AgentState) -> dict:
        """
        Pause execution after an action preview has been generated.
        Extracts action details and stores them in state for the UI.
        """
        messages = state["messages"]
        for m in reversed(messages):
            if isinstance(m, ToolMessage):
                try:
                    content = json.loads(m.content) if isinstance(m.content, str) else m.content
                    if isinstance(content, dict) and content.get("status") == "preview":
                        return {
                            "pending_action": {
                                "tool_call_id": m.tool_call_id,
                                "action_type": content.get("action_type"),
                                "params": content.get("params"),
                                "confirmed": False,
                            }
                        }
                except Exception:
                    pass
            else:
                break
        return {}

    tool_node = ToolNode(all_tools)

    # ── Graph ─────────────────────────────────────────────────────────
    graph = StateGraph(AgentState)

    graph.add_node("agent", call_model)
    graph.add_node("tools", tool_node)
    graph.add_node("interrupt", interrupt_node)

    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue)
    graph.add_conditional_edges(
        "tools",
        should_continue_after_tools,
        {"interrupt": "interrupt", "agent": "agent"}
    )
    graph.add_edge("interrupt", END)  # Pause here — resume via /chat/confirm

    return graph.compile(checkpointer=_memory)


async def stream_agent_response(
    conn: Union[asyncpg.Connection, asyncpg.Pool],
    user_email: str,
    thread_id: str,
    message: str,
    history: list[dict],
) -> AsyncIterator[str]:
    """
    Stream agent events as SSE-formatted JSON lines.
    Yields: tool_start, tool_end, token, action_required, done events.
    """
    graph = build_agent(conn, user_email)
    config = {"configurable": {"thread_id": thread_id}}

    state = await graph.aget_state(config)
    if not state.values:
        # Build initial message history
        lc_messages = []
        for m in history:
            if m["role"] == "user":
                lc_messages.append(HumanMessage(content=m["content"]))
            elif m["role"] == "assistant":
                lc_messages.append(AIMessage(content=m["content"]))

        lc_messages.append(HumanMessage(content=message))

        initial_state: AgentState = {
            "messages": lc_messages,
            "pending_action": None,
            "action_confirmed": None,
            "thread_id": thread_id,
            "user_email": user_email,
        }
        input_data = initial_state
    else:
        input_data = {
            "messages": [HumanMessage(content=message)],
            "pending_action": None,
            "action_confirmed": None,
        }

    sources = []
    full_response = ""

    try:
        async for event in graph.astream_events(input_data, config, version="v2"):
            kind = event.get("event")
            data = event.get("data", {})

            if kind == "on_tool_start":
                tool_name = event.get("name", "")
                tool_input = data.get("input", {})
                yield _sse({"type": "tool_start", "tool": tool_name, "input": _truncate(str(tool_input))})

            elif kind == "on_tool_end":
                tool_name = event.get("name", "")
                raw_output = data.get("output", {})
                output = _parse_tool_output(raw_output)

                # Extract sources from document search results
                if tool_name == "search_documents" and isinstance(output, dict):
                    for chunk in output.get("chunks", []):
                        sources.append({
                            "file": chunk.get("source_file"),
                            "rank": chunk.get("reliability_rank"),
                            "label": chunk.get("reliability_label"),
                            "status": chunk.get("source_status"),
                            "excerpt": chunk.get("content", "")[:200],
                        })

                # Check if action preview was returned (needs confirmation)
                if tool_name == "perform_action" and isinstance(output, dict):
                    if output.get("status") == "preview":
                        yield _sse({
                            "type": "action_required",
                            "thread_id": thread_id,
                            "action_type": output.get("action_type"),
                            "params": output.get("params"),
                            "preview": output.get("preview"),
                            "message": output.get("message"),
                        })

                yield _sse({"type": "tool_end", "tool": tool_name, "summary": _tool_summary(tool_name, output)})

            elif kind == "on_chat_model_stream":
                chunk = data.get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    content_str = ""
                    if isinstance(chunk.content, str):
                        content_str = chunk.content
                    elif isinstance(chunk.content, list):
                        for part in chunk.content:
                            if isinstance(part, str):
                                content_str += part
                            elif isinstance(part, dict) and part.get("type") == "text":
                                content_str += part.get("text", "")
                            elif isinstance(part, dict) and "text" in part:
                                content_str += part["text"]
                    
                    if content_str:
                        full_response += content_str
                        yield _sse({"type": "token", "content": content_str})

            elif kind == "on_chat_model_end":
                output = data.get("output")
                if output and hasattr(output, "content") and output.content:
                    content_str = ""
                    if isinstance(output.content, str):
                        content_str = output.content
                    elif isinstance(output.content, list):
                        for part in output.content:
                            if isinstance(part, str):
                                content_str += part
                            elif isinstance(part, dict) and part.get("type") == "text":
                                content_str += part.get("text", "")
                            elif isinstance(part, dict) and "text" in part:
                                content_str += part["text"]
                    
                    if content_str and not full_response:
                        full_response = content_str
                        yield _sse({"type": "token", "content": content_str})

        # Deduplicate sources
        seen = set()
        unique_sources = []
        for s in sources:
            key = s["file"]
            if key not in seen:
                seen.add(key)
                unique_sources.append(s)

        yield _sse({"type": "done", "sources": unique_sources})

    except Exception as e:
        yield _sse({"type": "error", "message": str(e)})


async def resume_after_confirmation(
    conn: Union[asyncpg.Connection, asyncpg.Pool],
    user_email: str,
    thread_id: str,
    confirmed: bool,
) -> AsyncIterator[str]:
    """Resume agent execution after user confirms or cancels an action."""
    graph = build_agent(conn, user_email)
    config = {"configurable": {"thread_id": thread_id}}

    state = await graph.aget_state(config)
    if not state.values:
        yield _sse({"type": "error", "message": "Session expired. Please repeat your request."})
        return

    if confirmed:
        # Re-run the action with confirmed=True
        input_data = {
            "messages": [HumanMessage(content="Yes, confirmed. Please proceed with the action.")],
            "action_confirmed": True,
        }

        async for event in graph.astream_events(input_data, config, version="v2"):
            kind = event.get("event")
            data = event.get("data", {})
            print(f"CONFIRM EVENT: kind={kind}, name={event.get('name')}, data_keys={list(data.keys())}", flush=True)
            if kind == "on_chat_model_stream":
                chunk = data.get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    content_str = ""
                    if isinstance(chunk.content, str):
                        content_str = chunk.content
                    elif isinstance(chunk.content, list):
                        for part in chunk.content:
                            if isinstance(part, str):
                                content_str += part
                            elif isinstance(part, dict) and part.get("type") == "text":
                                content_str += part.get("text", "")
                            elif isinstance(part, dict) and "text" in part:
                                content_str += part["text"]
                    if content_str:
                        yield _sse({"type": "token", "content": content_str})
            elif kind == "on_chat_model_end":
                output = data.get("output")
                if output and hasattr(output, "content") and output.content:
                    content_str = ""
                    if isinstance(output.content, str):
                        content_str = output.content
                    elif isinstance(output.content, list):
                        for part in output.content:
                            if isinstance(part, str):
                                content_str += part
                            elif isinstance(part, dict) and part.get("type") == "text":
                                content_str += part.get("text", "")
                            elif isinstance(part, dict) and "text" in part:
                                content_str += part["text"]
                    if content_str:
                        yield _sse({"type": "token", "content": content_str})
            elif kind == "on_tool_end":
                tool_name = event.get("name", "")
                raw_output = data.get("output", {})
                output = _parse_tool_output(raw_output)
                if isinstance(output, dict) and output.get("status") == "executed":
                    yield _sse({"type": "action_done", "receipt": output.get("receipt")})

        yield _sse({"type": "done", "sources": []})
    else:
        # If cancelled, clear the pending action from state checkpointer
        await graph.aupdate_state(config, {"pending_action": None, "action_confirmed": False})
        yield _sse({"type": "token", "content": "Action cancelled. No changes were made."})
        yield _sse({"type": "done", "sources": []})


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


def _truncate(s: str, n: int = 150) -> str:
    return s[:n] + "..." if len(s) > n else s


def _parse_tool_output(output) -> dict:
    """Helper to extract dictionary content from ToolMessage, JSON string, or raw dict."""
    if hasattr(output, "content"):
        output = output.content
    
    if isinstance(output, str):
        try:
            return json.loads(output)
        except Exception:
            return {}
            
    if isinstance(output, dict):
        return output
        
    return {}


def _tool_summary(tool_name: str, output: dict) -> str:
    if not isinstance(output, dict):
        return "Completed"
    if tool_name == "search_documents":
        return f"{output.get('authoritative_chunks', 0)} authoritative chunks found"
    if tool_name == "query_structured_data":
        return "Data retrieved" if output.get("found") else ""
    if tool_name == "perform_action":
        return output.get("status", "completed").capitalize()
    return "Completed"
