"""Authoritative definitions for operations migrated to the shared catalog."""

from collections.abc import Callable
from dataclasses import dataclass
from inspect import Parameter, Signature

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.repository_command import RepositoryCommand


def _invoke_research(
    definition: "OperationDefinition", research: Callable[..., dict], **arguments
) -> dict:
    return research(operation=definition.operation, **arguments)


@dataclass(frozen=True, slots=True)
class OperationDefinition:
    operation: str
    title: str
    description: str
    parameters: tuple[Parameter, ...]
    analyzer: Callable[..., object]
    typed_invocation: Callable[..., dict] = _invoke_research
    compatibility: bool = True

    @property
    def name(self) -> str:
        return self.operation.replace(".", "_")

    def register(self, server: FastMCP, research: Callable[..., dict]) -> None:
        """Derive the callable contract while retaining FastMCP's native validation."""

        def invoke(**arguments) -> dict:
            return self.typed_invocation(self, research, **arguments)

        invoke.__name__ = self.name
        invoke.__signature__ = Signature(self.parameters, return_annotation=dict)
        invoke.__annotations__ = {
            parameter.name: parameter.annotation for parameter in self.parameters
        } | {"return": dict}
        server.tool(
            invoke,
            name=self.name,
            title=self.title,
            description=self.description,
            annotations=ToolAnnotations(
                readOnlyHint=True,
                idempotentHint=True,
                openWorldHint=False,
            ),
        )

    def execute(self, request: ResearchRequest, context: OperationContext) -> object:
        """Prepare repository analysis with the existing compatibility echo policy."""
        return context.query_run(
            RepositoryCommand.prepare(request.repository_root, self.analyzer),
            term=None,
        )
