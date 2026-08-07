## `transport/http`

This is the first place we actually see bytes on a wire. It's a single Starlette endpoint implementing MCP's "Streamable HTTP" transport. It's the thin layer that takes raw HTTP request → parse JSON → hands to `server.dispatch()` → decides *how* to shape the HTTP response based on what came back.

### Logic
+ `_sse_event` — formats a dict as a single Server-Sent Events frame. SSE format is strict: `data: <payload>\n\n` — the double newline is the frame terminator the client's SSE parser looks for.
+ `_stream_response` — an AsyncGenerator that yields *exactly one* SSE event then finishes. This looks odd at first ("why stream if there's only one event?") but it's the spec's design: Streamable HTTP always responds to a tool call as an SSE stream even for a single result, because the *protocol* allows a tool call to eventually emit multiple events before the final result — this server just doesnt' implement incremental progess yet, so it emits one event and closes.
+ `mcp()` — the actual handler, and it makes three sequential decisions:
    1. **Parse failure** → JSON-RPC error code -32700 ("Parse error", the spec-reserved code for malformed JSON), returned as a normal JSONResponse with HTTP 400. Note this error is constructed by hand here rather than reusing server._error() — a small duplication worth flagging, since _error is private (underscore-prefixed) to server.py and not exported, forcing this file to reinvent the shape.
    2. `response is None` → this is the `notifications/initialized` case from server.py (JSON-RPC notification, no reply expected). HTTP still needs some response since it's request/response, so it sends an empty body with 202 Accepted — the correct HTTP-level way to say "received, nothing to report back."
    3. **Otherwise, branch on `method`**:
    - `tools/call` → wrapped in an SSE stream (`text/event-stream`), with headers to prevent buffering by proxies (`X-Accel-Buffering: no` is an nginx-specific header disabling response buffering, `Cache-Control: no-cache` stops caching layers from short-circuiting a live stream).
    - everything else (`initialize, tools/list`, and any error responses from `dispatch`) → plain JSONResponse.

**What the client sends, what the server sends back — over the wire** <br>

1. <u>*Non-tool-call-request*</u> (`initialize, tools_list`):
```code
POST /mcp
Content-Type: application/json

{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
```
```code
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc": "2.0", "id": 1, "result": {"tools": [...]}}
```

2. <u>*Tool call request*</u>:
```code
POST /mcp
Content-Type: application/json

{"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "readfile", "arguments": {"path": "foo.txt"}}}
```
```code
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no

data: {"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": "..."}]}}
```

3. <u>*Notification (no response)*</u>:
```code
POST /mcp
Content-Type: application/json

{"jsonrpc": "2.0", "method": "notifications/initialized"}
```
```code
HTTP/1.1 202 Accepted

{}
```

## `transport/ws`

A single long-lived connection handler for `/ws`. Unlike `http.py`, which is *stateless* "one request in, one response out" function called fresh per POST, this function *is* the connection — it runs once per client, for the entire lifetime of that WebSocket, looping over incoming messages until the client disconnects or something goes wrong.

### Logic

+ `await websocket.accept()` — completes the WebSocket handshake (the HTTP Upgrade dance happens under the hood in Starlette). After this line, we're no longer in request/response land at all — it's a raw duplex byte stream.
+ `async for raw in websocket.iter_text()` — the structural heart of the difference from HTTP. This is an async generator that yields each incoming text frame as it arrives, and -per the docstring- **silently ends the loop** (not raises) when the client disconnects cleanly. That's a deliberate ergonomic choice by Starlette: no `try/except WebsocketDisconnet` needed just to handle "client closed the tab", because `iter_next()` absorbs that and just stops yielding. Constrast with `http.py`, where every single request independently goes through `request.json()` and could independently fail — here, one client's entrire session is one loop.
+ **Inner** `try/except json.JSONDecodeError` — this is the key structural decision worth flagging: parse errors are handled *per*-message, inside the loop, with `continue`. A malformed frame does not kill the connection — the server replies with the same -32700 parse-error shape as HTTP, then keeps listening. Compare to `http.py`, where a parse error terminates that one-shot request with a 400 and the "connection" (a single POST) is over anyway. Here the connection has to survive bad input because it's not going away just because one message was garbage.
+ `response = server.dispatch(message=message)` — identical call to what `http.py` makes. This is the payoff of `server.py` being transport-agnostic: zero protocol logic duplicated here, it's purely "decode frame → dispatch → encode frame."
+ `if response is None: continue` — the notification case (`notifications/initialized`), same as HTTP's 202-with-empty-body, but far simpler here: there's no HTTP semantics to satisfy (no status code needed for "I got it, nothing to send back") — you just... don't send anything, and keep looping.
+ `await websocket.send_text(json.dumps(response))` — no SSE framing, no `text/event-stream` headers, no streaming generator. Just the raw JSON-RPC response dict, serialized once, sent as one text frame. This is a nice thing to call out in the article: WebSocket already is the streaming transport at the protocol level, so there's no need for HTTP's SSE workaround to fake bidirectional/async behavior over a single request/response.
+ **Outer** t`ry/except Exception` — catches anything unexpected at the connection level (not per-message) and logs it via `logger.exception` (captures the traceback). Notice there's no explicit `websocket.close()` here — letting the exception propagate out of `mcp_ws` after logging lets Starlette/ASGI handle connection teardown.


**What the client sends, what the server sends back — over  the wire**

1. <u>*Handshake*</u>: plain WebSocket upgrade on `/ws`, no JSON-RPC involved yet. *Then, over the open connection, frame by frame*:
```→ {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {...}}
← {"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-03-26", ...}}

→ {"jsonrpc": "2.0", "method": "notifications/initialized"}
← (nothing sent — loop just continues)

→ {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
← {"jsonrpc": "2.0", "id": 2, "result": {"tools": [...]}}

→ {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "read_file", "arguments": {"path": "foo.txt"}}}
← {"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": "..."}]}}
```

2. <u>*Malformed frame*</u>:
```code
→ not valid json at all
← {"jsonrpc": "2.0", "id": null, "error": {"code": -32700, "message": "Parse error"}}
```