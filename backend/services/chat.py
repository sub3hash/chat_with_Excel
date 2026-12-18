"""Runs the agent for the web interface and stores conversations."""
import json
import logging

from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.errors.already_exists_error import AlreadyExistsError
from google.adk.runners import Runner
from google.genai import types
from google.genai.errors import APIError

from agents.matrix_agent.agent import root_agent

from .. import config

APP = "matrix_agent"
log = logging.getLogger(__name__)

WORKING = {
    "list_categories": "Reading the mother matrix",
    "find_category": "Checking the mother matrix",
    "open_av_file": "Opening the linked AV file",
    "get_av_rows": "Reading AV rows",
    "summarize_av_rows": "Calculating from AV rows",
    "search_all_av_files": "Searching the AV directory",
    "compare_categories": "Checking cross category",
}


def _create_sessions():
    if config.BACKEND == "gcp":
        from google.adk.integrations.firestore.firestore_session_service import FirestoreSessionService
        from google.cloud import firestore
        return FirestoreSessionService(client=firestore.AsyncClient(project=config.PROJECT))
    from google.adk.sessions import DatabaseSessionService
    config.LOCAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DatabaseSessionService(db_url=f"sqlite+aiosqlite:///{config.LOCAL_DATA_DIR / 'chats.db'}")


sessions = _create_sessions()
runner = Runner(app_name=APP, agent=root_agent, session_service=sessions)


async def ensure_session(user, chat_id):
    if await sessions.get_session(app_name=APP, user_id=user, session_id=chat_id) is None:
        try:
            await sessions.create_session(app_name=APP, user_id=user, session_id=chat_id)
        except AlreadyExistsError:
            pass


def _text(event):
    parts = event.content.parts if event.content else None
    return "".join(p.text for p in parts or [] if p.text and not p.thought)


def _trail(event):
    """The steps taken: which matrix rows matched and which AV files were opened."""
    steps = []
    for item in event.get_function_responses():
        r = item.response or {}
        if r.get("error"):
            continue
        if item.name == "find_category" and r.get("count"):
            names = [x["product_class"] for x in r["rows"]]
            steps.append("Mother matrix: " + (", ".join(names) if len(names) <= 3 else f"{r['count']} classes"))
        elif r.get("file"):
            steps.append(f"{r['file']}, rows {r['first_row']} to {r['last_row']}")
        elif item.name == "search_all_av_files":
            steps.append("Searched all AV files")
        elif item.name == "compare_categories" and r.get("count"):
            steps.append("Cross category")
    return steps


async def history(user, chat_id):
    session = await sessions.get_session(app_name=APP, user_id=user, session_id=chat_id)
    messages = []
    for event in session.events if session else []:
        if event.author == "user":
            if _text(event):
                messages.append({"role": "user", "text": _text(event)})
            continue
        if not messages or messages[-1]["role"] == "user":
            messages.append({"role": "assistant", "text": "", "trail": []})
        last = messages[-1]
        last["trail"] += [s for s in _trail(event) if s not in last["trail"]]
        if _text(event):
            last["text"] += ("\n\n" if last["text"] else "") + _text(event)
    return messages


def _explain(exc):
    code = exc.code if isinstance(exc, APIError) else None
    if code in (400, 401, 403):
        return "Gemini refused the request. Check the API key or Vertex AI permissions."
    if code == 404:
        return "The Gemini model was not found. Check GEMINI_MODEL."
    if code == 429:
        return "The Gemini usage limit was reached. Wait a minute, then ask again."
    return "The answer could not be completed. Ask again, or check the server log for details."


async def stream_answer(user, chat_id, message):
    """Yields one JSON object per line: step, trail, text, error or done."""
    def line(kind, text=""):
        return json.dumps({"type": kind, "text": text}) + "\n"

    streamed = answered = False
    shown = set()
    try:
        await ensure_session(user, chat_id)
        async for event in runner.run_async(
                user_id=user, session_id=chat_id,
                new_message=types.Content(role="user", parts=[types.Part(text=message)]),
                run_config=RunConfig(streaming_mode=StreamingMode.SSE, max_llm_calls=15)):
            if event.error_code:
                log.error("Model error %s: %s", event.error_code, event.error_message)
            text = _text(event)
            if event.partial:
                if text:
                    streamed = answered = True
                    yield line("text", text)
                continue
            # The complete message repeats what was already streamed.
            if text and not streamed:
                answered = True
                yield line("text", text)
            streamed = False
            for call in event.get_function_calls():
                yield line("step", WORKING.get(call.name, "Working"))
            for step in _trail(event):
                if step not in shown:
                    shown.add(step)
                    yield line("trail", step)
        if not answered:
            yield line("error", "No answer came back. Try asking in a different way.")
    except Exception as exc:
        log.exception("Chat failed")
        yield line("error", _explain(exc))
    yield line("done")
