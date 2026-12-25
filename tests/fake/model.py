"""A model that says what a test tells it to, over the three protocols the tools speak. It keeps everything it was sent."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

SHELLS = ("exec_command", "shell_command", "shell", "Bash", "bash")
WRITERS = ("Write", "write", "apply_patch")


class Model:
    """`steps` are what it does, one for each time it is asked: ("run", command), ("write", path) or ("say", text)."""

    def __init__(self, steps):
        self.steps, self.asked, self.left, self.lock = steps, [], list(steps), threading.Lock()
        model = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.answer(b'{"object":"list","data":[]}', "application/json")

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                say = next((s for path, s in (("/chat/completions", chat), ("/responses", responses), ("/messages", messages))
                            if self.path.split("?")[0].endswith(path)), None)
                if not say:
                    return self.answer(b'{"input_tokens":1}', "application/json")
                self.answer(say(model.next(body)).encode(), "text/event-stream")

            def answer(self, data, kind):
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def next(self, body):
        """The next step, as (tool, input) or (None, text). Side requests, such as one for a title, bring no tools and take no step."""
        with self.lock:
            self.asked.append(body)
            tools = {(t.get("function") or t).get("name"): (t.get("function") or t) for t in body.get("tools") or []}
            more = [t for i in body.get("input") or [] if isinstance(i, dict) and i.get("type") == "additional_tools" for t in i.get("tools", [])]
            tools.update({t["name"]: t for group in more for t in (group.get("tools") or [group])})
            if not tools:
                return None, "a title"
            what, value = self.left.pop(0) if self.left else ("say", "nothing left")
        if what == "say":
            return None, value
        if "exec" in tools:  # Codex can have a model write JavaScript that uses its tools
            call = f"exec_command({json.dumps({'cmd': value})})" if what == "run" else f"apply_patch({json.dumps(patch(value))})"
            return "exec", f"try {{ text(JSON.stringify(await tools.{call})) }} catch (e) {{ text(String(e)) }}"
        name = next((n for n in (SHELLS if what == "run" else WRITERS) if n in tools), None)
        if what == "run" and name:
            key = "cmd" if name == "exec_command" else "command"
            return name, {key: value, **({"description": "x"} if name in ("Bash", "bash", "shell") else {})}
        if name == "apply_patch":
            return name, patch(value)
        if name:
            fields = json.dumps(tools[name])
            return name, {next(k for k in ("file_path", "filePath", "path") if f'"{k}"' in fields): value, "content": "x\n"}
        return None, f"no tool to {what} with among {sorted(map(str, tools))}"


def patch(path):
    return f"*** Begin Patch\n*** Add File: {path}\n+x\n*** End Patch\n"


def lines(events, named=True):
    return "".join((f"event: {e['type']}\n" if named else "") + f"data: {json.dumps(e)}\n\n" for e in events)


def chat(step):
    tool, value = step
    delta = {"role": "assistant", "content": value} if not tool else {"role": "assistant", "tool_calls": [
        {"index": 0, "id": f"call_{id(value)}", "type": "function", "function": {"name": tool, "arguments": json.dumps(value)}}]}
    one = lambda delta, end, **more: {"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "m",
                                      "choices": [{"index": 0, "delta": delta, "finish_reason": end}], **more}
    use = {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}
    return lines([one(delta, None), one({}, "tool_calls" if tool else "stop", usage=use)], named=False) + "data: [DONE]\n\n"


def responses(step):
    tool, value = step
    if not tool:
        item = {"type": "message", "role": "assistant", "id": "m", "content": [{"type": "output_text", "text": value}]}
    elif isinstance(value, str):
        item = {"type": "custom_tool_call", "id": "t", "call_id": f"call_{id(value)}", "name": tool, "input": value,
                **({"namespace": "functions"} if tool == "exec" else {})}
    else:
        item = {"type": "function_call", "id": "t", "call_id": f"call_{id(value)}", "name": tool, "arguments": json.dumps(value)}
    use = {"input_tokens": 10, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 2, "output_tokens_details": None, "total_tokens": 12}
    return lines([{"type": "response.created", "response": {"id": "r"}}, {"type": "response.output_item.done", "output_index": 0, "item": item},
                  {"type": "response.completed", "response": {"id": "r", "usage": use}}])


def messages(step):
    tool, value = step
    block = {"type": "tool_use", "id": f"toolu_{id(value)}", "name": tool, "input": {}} if tool else {"type": "text", "text": ""}
    delta = {"type": "input_json_delta", "partial_json": json.dumps(value)} if tool else {"type": "text_delta", "text": value}
    return lines([
        {"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5", "content": [],
                                              "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": block}, {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use" if tool else "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 2}},
        {"type": "message_stop"}])
