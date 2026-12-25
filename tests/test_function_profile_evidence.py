import pytest

from otter_kr.python_function_profile import profile_python_source
from otter_kr.python_source import PythonSource


def evidence(body: str) -> dict[str, object]:
    return profile_python_source(PythonSource("sample.py", body.encode()), "sample")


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
