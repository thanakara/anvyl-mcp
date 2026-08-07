## 3. `server`

The heart of the protocol — everything above was plumbing. Let's walkthrough this:

**What it does** <br>
Implements JSON-RPC 2.0 message handling for MCP. It's a pure translation layer: takes a parsed dict in, returns a dict out (or None). No I/O, no sockets — that's deliberately left to `transport/http.py` and `transport/ws.py`, which just need to call `dispatch()` with whatever they decoded off the wire. *The protocol logic is transport-agnostic by design*.

### Logic

+ `JsonRpcId` matches the spec exactly; id can be a string, number or absent/null
+ **Message builders** — two tiny factories enforcing the JSON-RPC envelope shape (jsonrpc, id, plus either result or error, never both).
+ `_handle_initialize` — returns the server's self-description: protocol version, name/version, capabilities. The `capabilities: {"tools": {}}` is the server saying: "I support tools, and that's it".
+ `_handle_tools_list` — pulls every entry out of the registry via `registry.list_tools()` and serializes each with `to_mcp_dict()`.
+ `_handle_tools_call` — the busiest handler, and the one that actually chains everything together: pulls *name* and *arguments* out of *params*, looks the tool uip in the registry, and if found, hands off to `runner.run()`.This handler can then safely wrap whatever comes back into the `content` array.

**What the client sends, and what comes back** <br>

1) <u>*Handshake*</u>:
```json
→ {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {...}}
← {"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-03-26", "serverInfo": {"name": "anvil", "version": "..."}, "capabilities": {"tools": {}}}}
```
Then the client sends a notification confirming it's ready:
```json
→ {"jsonrpc": "2.0", "method": "notifications/initialized"}
← (nothing — dispatch returns None)
```

2) <u>*Discovering tools*</u>:

```json
→ {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
← {"jsonrpc": "2.0", "id": 2, "result": {"tools": [{"name": "readfile", "description": "...", "inputSchema": {...}}, ...]}}
```

3) <u>*Calling a tool*</u>:

```json
→ {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "readfile", "arguments": {"path": "foo.txt"}}}
← {"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": "<file contents or Error: ...>"}]}}
```