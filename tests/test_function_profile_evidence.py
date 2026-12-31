import pytest

from otter_kr.python_function_profile import profile_python_source
from otter_kr.python_source import PythonSource


def evidence(body: str) -> dict[str, object]:
    return profile_python_source(PythonSource("sample.py", body.encode()), "sample")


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
