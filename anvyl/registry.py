"""Tool registry:
A single module-level store that maps tool names ot their metadata and callables."""

from typing import Any, Literal, TypedDict
from dataclasses import KW_ONLY, dataclass
from collections.abc import Callable


class InputSchema(TypedDict):
    type: Literal["object"]
    properties: dict[str, dict[str, Any]]
    required: list[str]


type ToolFn = Callable[..., str]


@dataclass(frozen=True)
class ToolEntry:
    name: str
    fn: ToolFn
    _: KW_ONLY
    description: str
    input_schema: InputSchema
    sandbox: bool = False

    def to_mcp_dict(self) -> dict[str, Any]:
        """Serialize to MCP tool shape for tools/list responses"""

        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


_TOOL_REGISTRY: dict[str, ToolEntry] = {}

type DecoratorFactory = Callable[[ToolFn], ToolFn]


def tool(
    description: str,
    input_schema: InputSchema,
    sandbox: bool = False,
) -> DecoratorFactory:
    """Decorator factory to register tool with metadata"""

    def decorator(fn: ToolFn) -> ToolFn:
        _TOOL_REGISTRY[fn.__name__] = ToolEntry(
            fn.__name__,
            fn,
            description=description,
            input_schema=input_schema,
            sandbox=sandbox,
        )
        return fn

    return decorator


def get(name: str) -> ToolEntry | None:
    return _TOOL_REGISTRY.get(name)


def list_tools() -> list[ToolEntry]:
    return list(_TOOL_REGISTRY.values())
