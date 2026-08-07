## 1. `registry.py`

The backbone everything else plugs into — a single-file, module-level plugin registry. Any function decorated with `@tool(...)` gets wrapped in metadata and stashed in a private dict `_TOOL_REGISTRY`, keyed by function name. Two accessors: `get`, `list_tools` expose it read-only from outside.

### Logic

+ `InputSchema` — mirrors the JSON Schema shape <u>MCP expects</u> for a tool's parameters(type, properties, required).

+ `type ToolFn` — every tool is constrained to return `str`, since for MCP, tool results ultimately get serialized as text content back to the model.

+ `ToolEntry` — once a tool's registered, nothing downstream can mutate its schema or swap its `fn` under it. `to_mcp_dict` is the **adapter** between internal representation and wire format. Notice how `sandbox` is NOT included — that's internal-only flag, not something the MCP client needs to see.

+ `tool()` **decorator factory** — the actual registration mechanism.

### Design notes worth flagging

+ Global mutable state `_TOOL_REGISTRY`
+ The registry has zero validation — the author is trusting the tool author to get right by hand.