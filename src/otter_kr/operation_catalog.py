"""Authoritative operation definitions and catalog admission."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from inspect import Parameter, Signature
from pathlib import Path
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from otter_kr.operation_registry import InvalidOperationQuery, OperationContext, ResearchRequest
from otter_kr.repository_command import RepositoryCommand, reject_repository_error

_OMITTED = object()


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
    repository_factory: Callable[[Path], object] = Path
    value_error_policy: Callable[[ValueError], ValueError] = reject_repository_error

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

        _register_tool(
            server,
            invoke,
            name=self.name,
            title=self.title,
            description=self.description,
            parameters=[parameter.signature() for parameter in self.typed_parameters],
        )

    def request_values(
        self, request: ResearchRequest
    ) -> Iterator[tuple[OperationParameter, object]]:
        """Apply record defaults before parameter or grouped-query admission."""
        for parameter in self.parameters:
            if parameter.name != "repository_root":
                default = None if parameter.default is Parameter.empty else parameter.default
                yield parameter, request.arguments.get(parameter.compatibility_key, default)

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

    def prepare_command(
        self, repository_root: str, *args: object, **kwargs: object
    ) -> RepositoryCommand:
        """Bind the analyzer with the repository and error policies owned by this record."""
        return RepositoryCommand.prepare(
            repository_root,
            self.analyzer,
            *args,
            repository_factory=self.repository_factory,
            value_error_policy=self.value_error_policy,
            **kwargs,
        )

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
            self.prepare_command(request.repository_root, **arguments),
            **query,
        )


def validate_operation_catalog(definitions: tuple[OperationDefinition, ...]) -> None:
    """Reject ambiguous identities before building either transport's lookup."""
    operations = set()
    tool_names = {"research"}
    for definition in definitions:
        if definition.operation in operations:
            raise ValueError(f"Duplicate operation: {definition.operation}")
        if definition.name in tool_names:
            raise ValueError(f"Duplicate tool name: {definition.name}")
        operations.add(definition.operation)
        tool_names.add(definition.name)


def compatibility_help(definitions: tuple[OperationDefinition, ...]) -> str:
    """Project compatibility usage from the same records as the typed tools."""
    usages = []
    for definition in definitions:
        if not definition.compatibility:
            continue
        parameters = []
        for parameter in definition.parameters:
            label = parameter.compatibility_key
            if label != parameter.name:
                label += f" ({parameter.name})"
            if parameter.default is not Parameter.empty:
                label += f"={parameter.default!r}"
            parameters.append(label)
        usages.append(f"{definition.operation}({', '.join(parameters)}): {definition.description}")
    return (
        "Compatibility router for callers that cannot use an operation-specific typed tool.\n\n"
        "Prefer the matching typed tool whenever one is available. Choose one admitted operation "
        "and provide only its fields. Fields without defaults are required; descriptions state "
        "alternatives and constraints. Names in parentheses identify typed-tool aliases; "
        "use the compatibility field before the parentheses.\n\n"
        "For history bounds, since_unix_time is a positive Unix timestamp and "
        "limit is a positive result cap.\n\n"
        + "\n".join(usages)
        + "\n\nIf a request is rejected, use the structured error message and correction "
        "information to repair the request and retry."
    )


def _register_tool(
    server: FastMCP,
    invoke: Callable[..., dict],
    *,
    name: str,
    title: str,
    description: str,
    parameters: list[Parameter],
) -> None:
    invoke.__name__ = name
    invoke.__signature__ = Signature(parameters, return_annotation=dict)
    invoke.__annotations__ = {parameter.name: parameter.annotation for parameter in parameters} | {
        "return": dict
    }
    server.tool(
        invoke,
        name=name,
        title=title,
        description=description,
        annotations=ToolAnnotations(
            readOnlyHint=True,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )


def register_compatibility_tool(
    server: FastMCP,
    definitions: tuple[OperationDefinition, ...],
    execute: Callable[[ResearchRequest], dict],
) -> Callable[..., dict]:
    """Derive the router's nullable union while retaining per-operation admission."""
    annotations = {}
    for definition in definitions:
        if definition.compatibility:
            for parameter in definition.parameters:
                name = parameter.compatibility_key
                if name != "repository_root":
                    annotations[name] = annotations.get(name, type(None)) | parameter.annotation
    operation_annotation = Annotated[
        str,
        Field(
            description=(
                "Compatibility router: prefer the matching operation-specific typed tool. "
                "If no typed tool matches, choose one admitted operation from the enum and "
                "provide only its operation-specific fields."
            ),
            json_schema_extra={
                "enum": sorted(item.operation for item in definitions if item.compatibility)
            },
        ),
    ]
    parameters = [
        Parameter("repository_root", Parameter.POSITIONAL_OR_KEYWORD, annotation=str),
        Parameter("operation", Parameter.POSITIONAL_OR_KEYWORD, annotation=operation_annotation),
        *[
            Parameter(
                name,
                Parameter.POSITIONAL_OR_KEYWORD,
                annotation=annotation,
                default=Field(
                    default_factory=lambda: _OMITTED,
                    json_schema_extra={"default": None},
                ),
            )
            for name, annotation in annotations.items()
        ],
    ]

    def research(repository_root: str, operation: str, **arguments) -> dict:
        supplied = {name: value for name, value in arguments.items() if value is not _OMITTED}
        return execute(ResearchRequest.create(repository_root, operation, **supplied))

    _register_tool(
        server,
        research,
        name="research",
        title="Research a repository",
        description=compatibility_help(definitions),
        parameters=parameters,
    )
    return research
