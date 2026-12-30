"""The example tools in tools/examples/ can be registered as they are."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

import pytest

from app.schemas.tool import ToolCreate

EXAMPLES = sorted((Path(__file__).resolve().parents[3] / "tools" / "examples").glob("*/tool.json"))


@pytest.mark.parametrize("path", EXAMPLES, ids=[p.parent.name for p in EXAMPLES])
def test_tool_json_is_a_valid_registration(path):
    """POST /tools accepts it: the API's field names, nothing unknown."""
    data = json.loads(path.read_text())
    unknown = set(data) - set(ToolCreate.model_fields)
    assert not unknown, f"{path.parent.name}: fields the API does not know: {sorted(unknown)}"
    ToolCreate.model_validate(data)


@pytest.mark.parametrize("path", EXAMPLES, ids=[p.parent.name for p in EXAMPLES])
def test_commands_need_no_shell(path):
    """Commands run without a shell: no redirects, pipes or command lists."""
    template = json.loads(path.read_text()).get("default_command_template") or ""
    for token in shlex.split(template):
        assert token not in {">", ">>", "<", "|", "&&", "||", ";", "&"}, (path, token)


def test_there_is_an_example_for_every_runner():
    from app.runners.registry import list_runners

    modes = {json.loads(p.read_text())["install_mode"] for p in EXAMPLES}
    assert modes >= {r["install_mode"] for r in list_runners()}


@pytest.mark.parametrize("path", EXAMPLES, ids=[p.parent.name for p in EXAMPLES])
def test_input_schemas_are_valid_json_schema(path):
    from app.services.validation import check_schema

    check_schema(json.loads(path.read_text()).get("input_schema_json"))
