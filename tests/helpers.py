import json


class FakeResponse:
    def __init__(self, status_code=200, message=None, body=None):
        self.status_code = status_code
        self._message = message if message is not None else {"role": "assistant", "content": "Henry studies electrical engineering at UCLA."}
        self.text = body if body is not None else "upstream secret detail"

    def json(self):
        return {"choices": [{"message": self._message}]}


def text(content):
    return FakeResponse(message={"role": "assistant", "content": content})


def tool_call(name, arguments, call_id="call_1"):
    return FakeResponse(message={
        "role": "assistant",
        "content": "",
        "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}],
    })


def tool_use_failed(failed_generation):
    return FakeResponse(status_code=400, body=json.dumps({
        "error": {"message": "Failed to call a function.", "type": "invalid_request_error",
                  "code": "tool_use_failed", "failed_generation": failed_generation},
    }))
