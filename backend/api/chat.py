from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .. import config
from ..services import chat

router = APIRouter(prefix="/api")
ID = r"^[A-Za-z0-9-]{8,64}$"


def current_user(request: Request):
    if not config.BEHIND_IAP:
        return "local"
    # Identity-Aware Proxy sets this header and removes any copy sent by the browser.
    user = request.headers.get("x-goog-authenticated-user-email", "").removeprefix("accounts.google.com:")
    if not user:
        raise HTTPException(401, "Sign in to use this app.")
    return user


User = Annotated[str, Depends(current_user)]


class Question(BaseModel):
    chat_id: str = Field(pattern=ID)
    message: str = Field(min_length=1, max_length=4000)


@router.get("/status")
def status():
    return {"chat_ready": config.gemini_ready()}


@router.get("/chats/{chat_id}")
async def history(chat_id: Annotated[str, Path(pattern=ID)], user: User):
    return await chat.history(user, chat_id)


@router.post("/chat")
async def ask(question: Question, user: User):
    if not config.gemini_ready():
        raise HTTPException(503, "Chat is not connected to Gemini yet. See the README.")
    if not question.message.strip():
        raise HTTPException(400, "Type a question first.")
    return StreamingResponse(chat.stream_answer(user, question.chat_id, question.message.strip()),
                             media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
