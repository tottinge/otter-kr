import pytest

from otter_kr.python_function_profile import profile_python_source
from otter_kr.python_source import PythonSource


def evidence(body: str) -> dict[str, object]:
    return profile_python_source(PythonSource("sample.py", body.encode()), "sample")


def test_annotated_assignment_site_preserves_target_annotation_and_initializer():
    profile = evidence("def sample():\n    result: Result = build()\n")

    assert profile["annotated_assignment_sites"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [
            {
                "line": 2,
                "column": 4,
                "end_line": 2,
                "end_column": 28,
                "simple_name": True,
                "target": {"expression": "result", "expression_truncated": False},
                "annotation": {"expression": "Result", "expression_truncated": False},
                "value": {"expression": "build()", "expression_truncated": False},
            }
        ],
    }
    assert profile["assignment_sites"] == {"site_count": 0, "truncated": False, "sites": []}


@pytest.mark.parametrize(
    "initializer,value",
    [
        ("", None),
        (" = None", {"expression": "None", "expression_truncated": False}),
        (" = 'None'", {"expression": "'None'", "expression_truncated": False}),
        (" = source", {"expression": "source", "expression_truncated": False}),
    ],
)
def test_annotated_declaration_retains_initializer_absence_instead_of_inventing_a_value(
    initializer, value
):
    profile = evidence(f"def sample():\n    result: Token{initializer}\n")

    assert profile["annotated_assignment_sites"]["sites"][0]["value"] == value
    assert profile["annotation_sites"]["site_count"] == 0
    assert profile["primitive_density"]["total_count"] == 0


@pytest.mark.parametrize(
    "target,normalized,simple_name",
    [
        ("result", "result", True),
        ("(result)", "result", False),
        ("self.state", "self.state", False),
        ("rows[index]", "rows[index]", False),
    ],
)
def test_annotated_target_keeps_the_parser_bare_name_distinction(target, normalized, simple_name):
    stream = evidence(f"def sample():\n    {target}: Token\n")["annotated_assignment_sites"]

    assert stream["sites"][0]["target"] == {"expression": normalized, "expression_truncated": False}
    assert stream["sites"][0]["simple_name"] is simple_name
    assert stream["sites"][0]["value"] is None


@pytest.mark.parametrize("count", [0, 1, 16, 17])
def test_annotated_assignment_bounds_preserve_count_and_source_order(count):
    body = "".join(f"    item_{index}: Token\n" for index in range(count)) or "    pass\n"

    stream = evidence("def sample():\n" + body)["annotated_assignment_sites"]

    assert stream["site_count"] == count
    assert stream["truncated"] is (count > 16)
    assert [site["line"] for site in stream["sites"]] == list(range(2, min(count, 16) + 2))
    assert [site["target"]["expression"] for site in stream["sites"]] == [
        f"item_{index}" for index in range(min(count, 16))
    ]


@pytest.mark.parametrize("length,truncated", [(256, False), (257, True)])
@pytest.mark.parametrize("place,character", [("target", "x"), ("annotation", "T"), ("value", "v")])
def test_annotated_assignment_expression_limits_are_independent(
    length, truncated, place, character
):
    target = "x" * length if place == "target" else "result"
    annotation = "T" * length if place == "annotation" else "Token"
    value = "v" * length if place == "value" else "source"

    stream = evidence(f"def sample():\n    {target}: {annotation} = {value}\n")[
        "annotated_assignment_sites"
    ]

    assert stream["site_count"] == 1
    assert stream["truncated"] is False
    assert stream["sites"][0][place] == {
        "expression": character * 256,
        "expression_truncated": truncated,
    }


def test_annotated_assignment_preserves_multiline_statement_and_normalized_expressions():
    stream = evidence(
        "def sample():\n"
        "    result: Mapping[\n"
        "        str,\n"
        "        Token,\n"
        "    ] = (\n"
        "        build()\n"
        "    )\n"
    )["annotated_assignment_sites"]

    assert stream["sites"] == [
        {
            "line": 2,
            "column": 4,
            "end_line": 7,
            "end_column": 5,
            "simple_name": True,
            "target": {"expression": "result", "expression_truncated": False},
            "annotation": {"expression": "Mapping[str, Token]", "expression_truncated": False},
            "value": {"expression": "build()", "expression_truncated": False},
        }
    ]


def test_annotated_assignment_stream_excludes_signatures_nested_declarations_and_other_forms():
    profile = evidence(
        "def sample(value: Header) -> Header:\n"
        "    ordinary = source\n"
        "    value += 1\n"
        "    if (bound := fetch()): pass\n"
        "    def nested(): hidden: Token\n"
        "    async def later(): hidden: Token\n"
        "    class Nested: hidden: Token\n"
    )

    assert profile["annotated_assignment_sites"] == {
        "site_count": 0,
        "truncated": False,
        "sites": [],
    }
    assert profile["assignment_sites"]["site_count"] == 1
    assert profile["annotation_sites"]["site_count"] == 2


def test_annotation_and_initializer_calls_remain_syntax_without_evaluating_target_source():
    profile = evidence(
        "raise AssertionError('target source must not execute')\n"
        "def sample():\n    state: annotation_factory() = initializer()\n"
    )

    site = profile["annotated_assignment_sites"]["sites"][0]
    assert site["annotation"]["expression"] == "annotation_factory()"
    assert site["value"]["expression"] == "initializer()"
    assert [call["callee"]["expression"] for call in profile["call_sites"]["sites"]] == [
        "annotation_factory",
        "initializer",
    ]
    assert profile["structural_complexity"]["operations"] == {"count": 2}


def test_annotated_and_ordinary_assignment_limits_do_not_filter_one_another():
    profile = evidence(
        "def sample(value: Header):\n"
        + "".join(
            f"    plain_{index} = value\n    typed_{index}: Token = build(value)\n"
            for index in range(17)
        )
    )

    for key in ("assignment_sites", "annotated_assignment_sites", "call_sites"):
        assert profile[key]["site_count"] == 17
        assert profile[key]["truncated"] is True
        assert len(profile[key]["sites"]) == 16
    assert profile["annotation_sites"]["site_count"] == 1


def test_async_annotated_initializer_remains_evidence_when_a_measure_is_unsupported():
    profile = evidence("async def sample():\n    result: Token = await fetch()\n")

    assert profile["annotated_assignment_sites"]["sites"][0]["value"] == {
        "expression": "await fetch()",
        "expression_truncated": False,
    }
    assert "diagnostic" in profile["structural_complexity"]["operations"]


def test_annotated_declarations_retain_unreachable_source_in_order():
    stream = evidence("def sample():\n    first: Token\n    return\n    later: Token = source\n")[
        "annotated_assignment_sites"
    ]

    assert [site["target"]["expression"] for site in stream["sites"]] == ["first", "later"]
    assert [site["line"] for site in stream["sites"]] == [2, 4]


def test_assignment_site_preserves_written_target_and_producer_expression():
    profile = evidence("def sample():\n    result = build()\n")

    assert profile["assignment_sites"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [
            {
                "line": 2,
                "column": 4,
                "end_line": 2,
                "end_column": 20,
                "targets": {
                    "target_count": 1,
                    "truncated": False,
                    "items": [{"expression": "result", "expression_truncated": False}],
                },
                "value": {"expression": "build()", "expression_truncated": False},
            }
        ],
    }
    assert profile["call_sites"]["sites"][0]["callee"]["expression"] == "build"


@pytest.mark.parametrize("count", [0, 1, 16, 17])
def test_assignment_site_bounds_preserve_total_and_source_order(count):
    body = "".join(f"    item_{index} = source_{index}\n" for index in range(count)) or "    pass\n"

    stream = evidence("def sample():\n" + body)["assignment_sites"]

    assert stream["site_count"] == count
    assert stream["truncated"] is (count > 16)
    assert [site["line"] for site in stream["sites"]] == list(range(2, min(count, 16) + 2))
    assert [site["value"]["expression"] for site in stream["sites"]] == [
        f"source_{index}" for index in range(min(count, 16))
    ]


@pytest.mark.parametrize("count", [1, 16, 17])
def test_chained_target_bounds_are_independent_of_assignment_site_bounds(count):
    targets = " = ".join(f"target_{index}" for index in range(count))

    stream = evidence(f"def sample():\n    {targets} = source\n")["assignment_sites"]

    assert stream["site_count"] == 1
    assert stream["truncated"] is False
    assert stream["sites"][0]["targets"] == {
        "target_count": count,
        "truncated": count > 16,
        "items": [
            {"expression": f"target_{index}", "expression_truncated": False}
            for index in range(min(count, 16))
        ],
    }
    assert stream["sites"][0]["value"] == {"expression": "source", "expression_truncated": False}


@pytest.mark.parametrize(
    "written,normalized",
    [
        ("holder.field", "holder.field"),
        ("rows[index]", "rows[index]"),
        ("left, right", "(left, right)"),
        ("left, *rest", "(left, *rest)"),
        ("[left, *rest]", "[left, *rest]"),
    ],
)
def test_assignment_targets_preserve_syntax_without_resolving_component_bindings(
    written, normalized
):
    stream = evidence(f"def sample():\n    {written} = source\n")["assignment_sites"]

    assert stream["sites"][0]["targets"] == {
        "target_count": 1,
        "truncated": False,
        "items": [{"expression": normalized, "expression_truncated": False}],
    }


@pytest.mark.parametrize("length,truncated", [(256, False), (257, True)])
@pytest.mark.parametrize("place", ["target", "value"])
def test_assignment_expression_limits_are_independent_of_site_and_target_limits(
    length, truncated, place
):
    target = "x" * length if place == "target" else "result"
    value = "x" * length if place == "value" else "source"

    stream = evidence(f"def sample():\n    {target} = {value}\n")["assignment_sites"]

    assert stream["truncated"] is False
    site = stream["sites"][0]
    assert site["targets"]["truncated"] is False
    expression = site["targets"]["items"][0] if place == "target" else site["value"]
    assert expression == {"expression": "x" * 256, "expression_truncated": truncated}


def test_assignment_statement_span_preserves_multiline_source_location():
    stream = evidence(
        "def sample(value):\n"
        "    first = second = (\n"
        "        producer(\n"
        "            value,\n"
        "        )\n"
        "    )\n"
    )["assignment_sites"]

    assert stream["sites"] == [
        {
            "line": 2,
            "column": 4,
            "end_line": 6,
            "end_column": 5,
            "targets": {
                "target_count": 2,
                "truncated": False,
                "items": [
                    {"expression": "first", "expression_truncated": False},
                    {"expression": "second", "expression_truncated": False},
                ],
            },
            "value": {"expression": "producer(value)", "expression_truncated": False},
        }
    ]


def test_assignment_stream_excludes_nested_scopes_and_other_assignment_forms():
    profile = evidence(
        "@decorate((header := 1))\n"
        "def sample(value=(default := 1)):\n"
        "    typed: Token = make()\n"
        "    value += 1\n"
        "    if (bound := fetch()): pass\n"
        "    def nested(): hidden = 1\n"
        "    async def later(): hidden = 1\n"
        "    class Nested: hidden = 1\n"
    )

    assert profile["assignment_sites"] == {"site_count": 0, "truncated": False, "sites": []}
    assert [site["callee"]["expression"] for site in profile["call_sites"]["sites"]] == [
        "make",
        "fetch",
    ]


def test_assignment_stream_retains_conditional_and_unreachable_syntax_in_source_order():
    stream = evidence(
        "def sample(flag):\n"
        "    if flag:\n"
        "        conditional = 1\n"
        "    normal = 2\n"
        "    return normal\n"
        "    unreachable = 3\n"
    )["assignment_sites"]

    assert [site["targets"]["items"][0]["expression"] for site in stream["sites"]] == [
        "conditional",
        "normal",
        "unreachable",
    ]
    assert [site["line"] for site in stream["sites"]] == [3, 4, 6]


def test_assignment_value_can_preserve_a_lambda_without_collecting_its_body_calls():
    profile = evidence("def sample():\n    callback = lambda: hidden()\n")

    assert profile["assignment_sites"]["sites"][0]["value"] == {
        "expression": "lambda: hidden()",
        "expression_truncated": False,
    }
    assert profile["call_sites"] == {"site_count": 0, "truncated": False, "sites": []}
    assert "diagnostic" in profile["structural_complexity"]["operations"]


def test_async_assignment_reports_await_syntax_without_inferring_the_result():
    stream = evidence("async def sample():\n    result = await fetch()\n")["assignment_sites"]

    assert stream["sites"][0]["value"] == {
        "expression": "await fetch()",
        "expression_truncated": False,
    }


def test_annotation_sites_preserve_parameter_kinds_names_and_return_syntax():
    profile = evidence(
        "def sample(\n"
        "    only: Token, /,\n"
        "    value: Item,\n"
        "    *items: Bundle,\n"
        "    flag: bool,\n"
        "    **options: Mapping,\n"
        ") -> Result:\n"
        "    pass\n"
    )

    expected_parameters = [
        ("only", "positional_only", "Token", 2, 10, 15),
        ("value", "positional_or_keyword", "Item", 3, 11, 15),
        ("items", "var_positional", "Bundle", 4, 12, 18),
        ("flag", "keyword_only", "bool", 5, 10, 14),
        ("options", "var_keyword", "Mapping", 6, 15, 22),
    ]
    assert profile["annotation_sites"] == {
        "site_count": 6,
        "truncated": False,
        "sites": [
            *[
                {
                    "kind": "parameter",
                    "name": name,
                    "parameter_kind": kind,
                    "line": line,
                    "column": column,
                    "end_line": line,
                    "end_column": end_column,
                    "expression": expression,
                    "expression_truncated": False,
                }
                for name, kind, expression, line, column, end_column in expected_parameters
            ],
            {
                "kind": "return",
                "line": 7,
                "column": 5,
                "end_line": 7,
                "end_column": 11,
                "expression": "Result",
                "expression_truncated": False,
            },
        ],
    }


@pytest.mark.parametrize(
    "count,returned", [(0, False), (1, False), (15, True), (16, False), (16, True), (17, False)]
)
def test_annotation_site_limit_preserves_total_source_order_and_density(count, returned):
    parameters = ", ".join(f"p{index}: Token" for index in range(count))
    result = " -> Result" if returned else ""

    profile = evidence(f"def sample({parameters}){result}: pass\n")

    stream = profile["annotation_sites"]
    assert stream["site_count"] == count + int(returned)
    assert stream["truncated"] is (count + int(returned) > 16)
    assert [site["name"] for site in stream["sites"] if site["kind"] == "parameter"] == [
        f"p{index}" for index in range(min(count, 16))
    ]
    assert [site["expression"] for site in stream["sites"]] == (
        ["Token"] * min(count, 16) + (["Result"] if returned and count < 16 else [])
    )
    assert profile["primitive_density"] == {
        "primitive_count": 0,
        "specialized_count": count,
        "total_count": count,
        "primitive_ratio": 0.0 if count else None,
    }


@pytest.mark.parametrize("length,truncated", [(256, False), (257, True)])
@pytest.mark.parametrize("place", ["parameter", "return"])
def test_annotation_expression_text_has_an_independent_bound(length, truncated, place):
    annotation = "X" * length
    declaration = f"value: {annotation}" if place == "parameter" else ""
    returned = f" -> {annotation}" if place == "return" else ""

    stream = evidence(f"def sample({declaration}){returned}: pass\n")["annotation_sites"]

    assert stream["site_count"] == 1
    assert stream["truncated"] is False
    assert stream["sites"][0]["expression"] == "X" * 256
    assert stream["sites"][0]["expression_truncated"] is truncated


def test_annotation_sites_preserve_multiline_spans_and_normalized_expressions():
    stream = evidence(
        "def sample(value: Mapping[\n    str,\n    Token,\n]) -> Result:\n    pass\n"
    )["annotation_sites"]

    assert stream["sites"] == [
        {
            "kind": "parameter",
            "name": "value",
            "parameter_kind": "positional_or_keyword",
            "line": 1,
            "column": 18,
            "end_line": 4,
            "end_column": 1,
            "expression": "Mapping[str, Token]",
            "expression_truncated": False,
        },
        {
            "kind": "return",
            "line": 4,
            "column": 6,
            "end_line": 4,
            "end_column": 12,
            "expression": "Result",
            "expression_truncated": False,
        },
    ]


@pytest.mark.parametrize(
    "annotation,normalized",
    [
        ('"Token"', "'Token'"),
        ("int|None", "int | None"),
        ("None", "None"),
        ("typing.Optional[Alias]", "typing.Optional[Alias]"),
    ],
)
def test_annotation_sites_preserve_syntax_without_resolving_types(annotation, normalized):
    stream = evidence(f"def sample(value: {annotation}) -> {annotation}: pass\n")[
        "annotation_sites"
    ]

    assert [site["expression"] for site in stream["sites"]] == [normalized, normalized]


def test_async_receiver_and_return_annotations_do_not_change_parameter_density_policy():
    profile = evidence(
        "async def sample(self: Self, cls: type[Self], untyped=None) -> Result: pass\n"
    )

    assert [
        (site["kind"], site.get("name"), site["expression"])
        for site in profile["annotation_sites"]["sites"]
    ] == [
        ("parameter", "self", "Self"),
        ("parameter", "cls", "type[Self]"),
        ("return", None, "Result"),
    ]
    assert profile["primitive_density"]["total_count"] == 0


def test_annotation_stream_excludes_local_nested_and_comment_declarations():
    profile = evidence(
        "def sample(value): # type: (Token) -> Result\n"
        "    local: Local = value\n"
        "    def nested(item: Hidden) -> Hidden: pass\n"
        "    async def later(item: Hidden) -> Hidden: pass\n"
        "    class Nested:\n"
        "        field: Hidden\n"
        "        def method(self: Hidden) -> Hidden: pass\n"
    )

    assert profile["annotation_sites"] == {"site_count": 0, "truncated": False, "sites": []}


def test_annotation_stream_does_not_evaluate_expressions_or_add_signature_calls_to_body_evidence():
    profile = evidence(
        "raise AssertionError('target source must not execute')\n"
        "def sample(value: fail()) -> fail(): pass\n"
    )

    assert [site["expression"] for site in profile["annotation_sites"]["sites"]] == [
        "fail()",
        "fail()",
    ]
    assert profile["call_sites"] == {"site_count": 0, "truncated": False, "sites": []}
    assert profile["structural_complexity"]["operations"] == {"count": 0}


def test_annotation_stream_reports_type_parameter_uses_without_inventing_bound_resolution():
    profile = evidence("def sample[T: Bound](value: T) -> T: pass\n")

    assert [site["expression"] for site in profile["annotation_sites"]["sites"]] == ["T", "T"]
    assert profile["annotation_sites"]["site_count"] == 2


@pytest.mark.parametrize(
    "statement,end_column,value",
    [
        ("pass", None, None),
        ("return", 10, None),
        ("return None", 15, {"expression": "None", "expression_truncated": False}),
        ("return value", 16, {"expression": "value", "expression_truncated": False}),
    ],
    ids=["no-return", "bare-return", "explicit-none", "expression"],
)
def test_return_sites_preserve_explicit_return_syntax(statement, end_column, value):
    profile = evidence(f"def sample(value):\n    {statement}\n")
    expected_sites = (
        []
        if end_column is None
        else [{"line": 2, "column": 4, "end_line": 2, "end_column": end_column, "value": value}]
    )

    assert profile["return_sites"] == {
        "site_count": len(expected_sites),
        "truncated": False,
        "sites": expected_sites,
    }


@pytest.mark.parametrize(
    "count,shown,truncated", [(0, 0, False), (1, 1, False), (16, 16, False), (17, 16, True)]
)
def test_return_sites_keep_lexical_total_order_and_limit(count, shown, truncated):
    body = "".join(f"    return value_{index}\n" for index in range(count)) or "    pass\n"

    profile = evidence("def sample():\n" + body)

    stream = profile["return_sites"]
    assert stream["site_count"] == count
    assert stream["truncated"] is truncated
    assert [site["value"]["expression"] for site in stream["sites"]] == [
        f"value_{index}" for index in range(shown)
    ]
    assert [site["line"] for site in stream["sites"]] == list(range(2, shown + 2))
    assert profile["structural_complexity"]["paths"] == {"count": 1}


@pytest.mark.parametrize("length,truncated", [(256, False), (257, True)])
def test_return_expression_text_has_an_explicit_bound(length, truncated):
    profile = evidence(f"def sample():\n    return {'x' * length}\n")

    assert profile["return_sites"]["sites"][0]["value"] == {
        "expression": "x" * 256,
        "expression_truncated": truncated,
    }


def test_return_site_span_preserves_multiline_source_location():
    profile = evidence("def sample():\n    return (\n        first,\n        second,\n    )\n")

    assert profile["return_sites"]["sites"] == [
        {
            "line": 2,
            "column": 4,
            "end_line": 5,
            "end_column": 5,
            "value": {"expression": "(first, second)", "expression_truncated": False},
        },
    ]


@pytest.mark.parametrize(
    "expression,normalized",
    [
        ("[]", "[]"),
        ("{'kind': 'ok', 'value': value}", "{'kind': 'ok', 'value': value}"),
        ("left if ready else right", "left if ready else right"),
        ("first, second", "(first, second)"),
    ],
)
def test_return_values_describe_expressions_without_inferring_result_types(expression, normalized):
    stream = evidence(f"def sample():\n    return {expression}\n")["return_sites"]

    assert stream["site_count"] == 1
    assert stream["sites"][0]["value"] == {
        "expression": normalized,
        "expression_truncated": False,
    }


def test_return_sites_exclude_nested_definitions_but_retain_unreachable_syntax():
    profile = evidence(
        "def sample():\n"
        "    def nested(): return hidden\n"
        "    async def later(): return hidden_async\n"
        "    class Nested:\n"
        "        def method(self): return hidden_class\n"
        "    return first\n"
        "    return second\n"
    )

    assert [site["value"]["expression"] for site in profile["return_sites"]["sites"]] == [
        "first",
        "second",
    ]


def test_return_sites_do_not_resolve_finally_outcomes_or_hide_measure_diagnostics():
    profile = evidence(
        "def sample():\n    try:\n        return first\n    finally:\n        return override\n"
    )

    assert [site["value"]["expression"] for site in profile["return_sites"]["sites"]] == [
        "first",
        "override",
    ]
    assert "diagnostic" in profile["structural_complexity"]["paths"]


@pytest.mark.parametrize(
    "source,expression,calls",
    [
        ("async def sample():\n    return await fetch()\n", "await fetch()", 1),
        ("def sample():\n    yield value\n    return terminal\n", "terminal", 0),
        ("def sample():\n    return lambda: hidden()\n", "lambda: hidden()", 0),
    ],
    ids=["async", "generator", "lambda-expression"],
)
def test_return_expressions_preserve_syntax_without_changing_call_scope(source, expression, calls):
    profile = evidence(source)

    assert profile["return_sites"]["site_count"] == 1
    assert profile["return_sites"]["sites"][0]["value"] == {
        "expression": expression,
        "expression_truncated": False,
    }
    assert profile["call_sites"]["site_count"] == calls


def test_call_site_preserves_callee_and_supplied_argument_forms():
    profile = evidence(
        "def sample(service, value, values, options):\n"
        "    return service.run(value, *values, mode='fast', **options)\n"
    )

    assert profile["call_sites"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [
            {
                "line": 2,
                "column": 11,
                "end_line": 2,
                "end_column": 62,
                "callee": {"expression": "service.run", "expression_truncated": False},
                "arguments": {
                    "argument_count": 4,
                    "truncated": False,
                    "items": [
                        {
                            "kind": "positional",
                            "expression": "value",
                            "expression_truncated": False,
                        },
                        {"kind": "starred", "expression": "values", "expression_truncated": False},
                        {
                            "kind": "keyword",
                            "name": "mode",
                            "expression": "'fast'",
                            "expression_truncated": False,
                        },
                        {
                            "kind": "keyword_unpack",
                            "expression": "options",
                            "expression_truncated": False,
                        },
                    ],
                },
            },
        ],
    }


def test_call_evidence_reports_site_argument_and_expression_truncation():
    callee = "c" * 257
    argument = "v" * 257
    arguments = ", ".join([argument] * 17)
    body = "\n".join(f"    {callee}({arguments})" for _ in range(17))

    stream = evidence(f"def sample():\n{body}\n")["call_sites"]

    assert stream["site_count"] == 17
    assert stream["truncated"] is True
    assert len(stream["sites"]) == 16
    first = stream["sites"][0]
    assert first["callee"] == {"expression": "c" * 256, "expression_truncated": True}
    assert first["arguments"]["argument_count"] == 17
    assert first["arguments"]["truncated"] is True
    assert len(first["arguments"]["items"]) == 16
    assert first["arguments"]["items"][0] == {
        "kind": "positional",
        "expression": "v" * 256,
        "expression_truncated": True,
    }
    assert stream["sites"][-1]["line"] == 17


@pytest.mark.parametrize(
    "count,shown,truncated", [(0, 0, False), (1, 1, False), (16, 16, False), (17, 16, True)]
)
def test_call_site_limit_keeps_total_and_source_order(count, shown, truncated):
    body = "".join(f"    operation_{index}()\n" for index in range(count)) or "    pass\n"

    stream = evidence("def sample():\n" + body)["call_sites"]

    assert stream["site_count"] == count
    assert stream["truncated"] is truncated
    assert [site["callee"]["expression"] for site in stream["sites"]] == [
        f"operation_{index}" for index in range(shown)
    ]
    assert [site["line"] for site in stream["sites"]] == list(range(2, shown + 2))


@pytest.mark.parametrize(
    "count,shown,truncated", [(0, 0, False), (1, 1, False), (16, 16, False), (17, 16, True)]
)
def test_argument_limit_is_independent_of_call_site_limit(count, shown, truncated):
    arguments = ", ".join(f"value_{index}" for index in range(count))

    stream = evidence(f"def sample():\n    invoke({arguments})\n")["call_sites"]

    assert stream["site_count"] == 1
    assert stream["truncated"] is False
    supplied = stream["sites"][0]["arguments"]
    assert supplied["argument_count"] == count
    assert supplied["truncated"] is truncated
    assert [item["expression"] for item in supplied["items"]] == [
        f"value_{index}" for index in range(shown)
    ]


@pytest.mark.parametrize("length,truncated", [(256, False), (257, True)])
def test_expression_limit_applies_to_callee_and_keyword_values(length, truncated):
    name = "x" * length

    site = evidence(f"def sample():\n    {name}(value={name})\n")["call_sites"]["sites"][0]

    assert site["callee"] == {"expression": "x" * 256, "expression_truncated": truncated}
    assert site["arguments"]["items"] == [
        {
            "kind": "keyword",
            "name": "value",
            "expression": "x" * 256,
            "expression_truncated": truncated,
        },
    ]


def test_call_sites_exclude_signatures_nested_definitions_and_lambda_bodies():
    stream = evidence(
        "@decorate()\n"
        "def sample(value=default()):\n"
        "    def nested(): hidden_nested()\n"
        "    async def asynchronous(): hidden_async()\n"
        "    class Nested: hidden_class()\n"
        "    callback = lambda: hidden_lambda()\n"
        "    return visible(value)\n"
    )["call_sites"]

    assert stream["site_count"] == 1
    assert stream["sites"][0]["line"] == 7
    assert stream["sites"][0]["callee"]["expression"] == "visible"


@pytest.mark.parametrize(
    "expression,callees",
    [
        ("outer(inner(value), key=helper())", ["outer", "inner", "helper"]),
        ("select()(value)", ["select()", "select"]),
        ("[transform(x) for x in fetch() if keep(x)]", ["transform", "fetch", "keep"]),
        ("await service.run(value)", ["service.run"]),
        ("operations[key](value)", ["operations[key]"]),
    ],
)
def test_call_sites_describe_lexical_syntax_without_resolving_dispatch(expression, callees):
    stream = evidence(f"async def sample(value):\n    return {expression}\n")["call_sites"]

    assert [site["callee"]["expression"] for site in stream["sites"]] == callees


def test_arguments_are_reported_in_source_order_without_parameter_binding():
    arguments = evidence("def sample(values, options):\n    run(flag=True, *values, **options)\n")[
        "call_sites"
    ]["sites"][0]["arguments"]

    assert [(item["kind"], item["expression"]) for item in arguments["items"]] == [
        ("keyword", "True"),
        ("starred", "values"),
        ("keyword_unpack", "options"),
    ]
    assert arguments["items"][0]["name"] == "flag"


def test_function_evidence_excludes_nested_definitions_and_lambda_bodies():
    profile = evidence(
        "def sample(item):\n"
        "    def nested(): return [x.hidden for x in item.hidden if x.hidden == 1]\n"
        "    async def asynchronous(): return item.hidden\n"
        "    class Nested:\n"
        "        value = [x.hidden for x in item.hidden if x.hidden == 1]\n"
        "    callback = lambda: item.hidden if item.hidden == 1 else None\n"
        "    item.count += item.step\n"
        "    if item.ready > 0:\n"
        "        return [entry for entry in item.rows if entry.flag]\n"
    )

    assert profile["match_status"] == "found"
    assert [
        (site["attribute"], site["operations"]) for site in profile["attribute_accesses"]["sites"]
    ] == [
        ("count", ["read", "write"]),
        ("step", ["read"]),
        ("ready", ["read"]),
        ("rows", ["read"]),
        ("flag", ["read"]),
    ]
    assert profile["if_guards"]["site_count"] == 1
    assert profile["comparisons"]["site_count"] == 1
    assert profile["comprehensions"]["site_count"] == 1


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("[x if ready else 0 for x in rows]", [(True, False)]),
        ("[[x if ready else 0 for x in row] for row in rows]", [(False, True), (True, False)]),
        ("[(lambda: x if ready else 0) for x in rows]", [(False, False)]),
        ("{x if ready else 0: x for x in rows}", [(True, False)]),
        ("{x: x if ready else 0 for x in rows}", [(True, False)]),
        ("[x for x in (rows if ready else [])]", [(False, False)]),
        ("(x for x in rows if (ready if flag else False))", [(False, False)]),
        ("[x for x in [y for y in rows]]", [(False, True), (False, False)]),
    ],
)
def test_comprehension_evidence_distinguishes_result_conditions_from_nested_scopes(
    expression, expected
):
    profile = evidence(f"def sample(rows, ready, flag):\n    return {expression}\n")

    assert [
        (site["conditional_result"], site["nested_comprehension"])
        for site in profile["comprehensions"]["sites"]
    ] == expected


@pytest.mark.parametrize("count", [0, 16, 17])
def test_each_evidence_stream_preserves_count_order_and_independent_limit(count):
    body = (
        "".join(
            f"    if item.value > {index}: pass\n    result = [x for x in rows]\n"
            for index in range(count)
        )
        or "    pass\n"
    )
    profile = evidence("def sample(item, rows):\n" + body)

    for name in ("if_guards", "comparisons", "attribute_accesses", "comprehensions"):
        stream = profile[name]
        assert stream["site_count"] == count
        assert stream["truncated"] is (count > 16)
        assert len(stream["sites"]) == min(count, 16)
        assert [site["line"] for site in stream["sites"]] == list(
            range(3 if name == "comprehensions" else 2, 2 * min(count, 16) + 2, 2)
        )
