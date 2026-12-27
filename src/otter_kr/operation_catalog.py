"""Authoritative definitions for operations migrated to the shared catalog."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from inspect import Parameter, Signature

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from otter_kr.operation_registry import InvalidOperationQuery, OperationContext, ResearchRequest
from otter_kr.repository_command import RepositoryCommand


def _invoke_research(
    definition: "OperationDefinition", research: Callable[..., dict], **arguments
) -> dict:
    return research(
        operation=definition.operation,
        **{
            parameter.compatibility_key: arguments[parameter.name]
            for parameter in definition.typed_parameters
        },
    )


@dataclass(frozen=True, slots=True)
class OperationParameter:
    name: str
    annotation: object
    compatibility_name: str | None = None
    default: object = Parameter.empty
    validator: Callable[[object, str, str], object] | None = None
    typed: bool = True

    @property
    def compatibility_key(self) -> str:
        return self.compatibility_name or self.name

    def signature(self) -> Parameter:
        return Parameter(
            self.name,
            Parameter.POSITIONAL_OR_KEYWORD,
            annotation=self.annotation,
            default=self.default,
        )

    def admit(self, value: object, operation: str) -> object:
        if self.validator is not None:
            return self.validator(value, self.name, operation)
        if value is None and self.default is Parameter.empty:
            raise InvalidOperationQuery(f"A {self.name} is required for {operation}.")
        return value


@dataclass(frozen=True, slots=True)
class OperationDefinition:
    operation: str
    title: str
    description: str
    parameters: tuple[OperationParameter, ...]
    analyzer: Callable[..., object]
    typed_invocation: Callable[..., dict] = _invoke_research
    compatibility: bool = True
    compatibility_execution: Callable[..., object] | None = None

    @property
    def name(self) -> str:
        return self.operation.replace(".", "_")

    @property
    def typed_parameters(self) -> tuple[OperationParameter, ...]:
        return tuple(parameter for parameter in self.parameters if parameter.typed)

    def register(self, server: FastMCP, research: Callable[..., dict]) -> None:
        """Derive the callable contract while retaining FastMCP's native validation."""

        def invoke(**arguments) -> dict:
            return self.typed_invocation(self, research, **arguments)

        invoke.__name__ = self.name
        invoke.__signature__ = Signature(
            [parameter.signature() for parameter in self.typed_parameters], return_annotation=dict
        )
        invoke.__annotations__ = {
            parameter.name: parameter.annotation for parameter in self.typed_parameters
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

    def request_values(
        self, request: ResearchRequest
    ) -> Iterator[tuple[OperationParameter, object]]:
        """Project raw inputs for either parameter or grouped-query admission."""
        for parameter in self.parameters:
            if parameter.name != "repository_root":
                yield parameter, getattr(request, parameter.compatibility_key)

    def request_arguments(self, request: ResearchRequest) -> dict[str, object]:
        return {parameter.name: value for parameter, value in self.request_values(request)}

    def bind(self, request: ResearchRequest) -> tuple[dict[str, object], dict[str, object]]:
        """Admit parameter values and derive their analyzer and compatibility names."""
        arguments = {}
        query = {}
        for parameter, raw_value in self.request_values(request):
            value = parameter.admit(raw_value, self.operation)
            arguments[parameter.name] = value
            query[parameter.compatibility_key] = value
        return arguments, query

    def execute(self, request: ResearchRequest, context: OperationContext) -> object:
        """Bind compatibility inputs before applying the operation's execution policy."""
        if self.compatibility_execution is not None:
            return self.compatibility_execution(self, request, context)
        try:
            arguments, query = self.bind(request)
        except InvalidOperationQuery as error:
            return context.reject(
                request.operation,
                request.repository_root,
                str(error),
                **request.validation_query(),
            )
        return context.query_run(
            RepositoryCommand.prepare(request.repository_root, self.analyzer, **arguments),
            **query,
        )
