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
    return research(
        operation=definition.operation,
        **{
            parameter.compatibility_key: arguments[parameter.name]
            for parameter in definition.parameters
        },
    )


@dataclass(frozen=True, slots=True)
class OperationParameter:
    name: str
    annotation: object
    compatibility_name: str | None = None

    @property
    def compatibility_key(self) -> str:
        return self.compatibility_name or self.name

    def signature(self) -> Parameter:
        return Parameter(self.name, Parameter.POSITIONAL_OR_KEYWORD, annotation=self.annotation)


@dataclass(frozen=True, slots=True)
class OperationDefinition:
    operation: str
    title: str
    description: str
    parameters: tuple[OperationParameter, ...]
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
        invoke.__signature__ = Signature(
            [parameter.signature() for parameter in self.parameters], return_annotation=dict
        )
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
        """Bind compatibility inputs to analyzer parameters before repository execution."""
        arguments = {}
        query = {}
        for parameter in self.parameters:
            if parameter.name == "repository_root":
                continue
            value = getattr(request, parameter.compatibility_key)
            if value is None:
                return context.reject(
                    request.operation,
                    request.repository_root,
                    f"A {parameter.name} is required for {self.operation}.",
                    **request.validation_query(),
                )
            arguments[parameter.name] = value
            query[parameter.compatibility_key] = value
        return context.query_run(
            RepositoryCommand.prepare(request.repository_root, self.analyzer, **arguments),
            **query,
        )
