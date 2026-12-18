import json

from fastapi.testclient import TestClient
from google.adk.models import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from agents.matrix_agent import agent
from backend import config
from backend.main import app


def content(**part):
    return types.Content(role="model", parts=[types.Part(**part)])


class FakeModel(BaseLlm):
    """Opens the Dryers file, then streams an answer built from the tool result."""

    async def generate_content_async(self, llm_request, stream=False):
        response = llm_request.contents[-1].parts[-1].function_response
        if not response:
            yield LlmResponse(content=content(function_call=types.FunctionCall(
                name="open_av_file", args={"product_class": "Dryers"})))
            return
        r = response.response
        pieces = [f"{r['row_count']} rows", f" [[{r['source']}>{r['first_row']}]]"]
        for piece in pieces:
            yield LlmResponse(partial=True, content=content(text=piece))
        yield LlmResponse(content=content(text="".join(pieces)))


def test_chat_streams_and_is_stored(data_dir, monkeypatch):
    monkeypatch.setattr(agent.root_agent, "model", FakeModel(model="fake"))
    with TestClient(app) as c:
        body = {"chat_id": "test-chat-1", "message": "Tell me about dryers"}
        events = [json.loads(x) for x in c.post("/api/chat", json=body).text.splitlines()]
        assert [e["type"] for e in events] == ["step", "trail", "text", "text", "done"]
        assert events[1]["text"] == "AV_Laundry.xlsx, rows 15 to 18"
        assert c.get("/api/chats/test-chat-1").json() == [
            {"role": "user", "text": body["message"]},
            {"role": "assistant", "text": "4 rows [[av/av_laundry.xlsx>Laundry>15]]", "trail": [events[1]["text"]]}]


def test_chats_belong_to_the_signed_in_user(data_dir, monkeypatch):
    monkeypatch.setattr(agent.root_agent, "model", FakeModel(model="fake"))
    monkeypatch.setattr(config, "BEHIND_IAP", True)
    with TestClient(app) as c:
        as_user = lambda name: {"x-goog-authenticated-user-email": f"accounts.google.com:{name}@example.com"}  # noqa: E731
        body = {"chat_id": "test-chat-2", "message": "Hello"}
        assert c.post("/api/chat", json=body).status_code == 401
        assert c.post("/api/chat", json=body, headers=as_user("asha")).status_code == 200
        assert len(c.get("/api/chats/test-chat-2", headers=as_user("asha")).json()) == 2
        assert c.get("/api/chats/test-chat-2", headers=as_user("ravi")).json() == []


def test_files_and_rows(data_dir):
    with TestClient(app) as c:
        assert c.get("/").status_code == 200
        good = (data_dir / "av" / "AV_Laundry.xlsx").read_bytes()
        r = c.post("/api/files/av", files=[("files", ("AV_New.xlsx", good)), ("files", ("bad.xlsx", b"x")),
                                           ("files", ("../notes.txt", b"x"))]).json()
        assert r["loaded"] == ["AV_New.xlsx"] and {f["name"] for f in r["failed"]} == {"bad.xlsx", "notes.txt"}
        assert not (data_dir / "av" / "bad.xlsx").exists()
        assert c.post("/api/files/other", files={"files": ("a.xlsx", good)}).status_code == 422
        rows = c.get("/api/rows", params={"file_id": "mother_matrix/mother_matrix.xlsx", "sheet": "Mother Matrix"}).json()
        assert len(rows) == 34 and rows[0]["link"]["file_id"] == "av/av_kitchen_appliances.xlsx"
        assert c.get("/api/sheets", params={"file_id": "av/none.xlsx"}).status_code == 404
