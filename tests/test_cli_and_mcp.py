"""Tests for the Typer CLI (`lego-brick`) and FastMCP server (`lego-brick-mcp`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from lego_brick_mcp.cli import app
from lego_brick_mcp.server import (
    build_lego_project,
    convert_lego_project,
    create_preset_project,
    deploy_lego_project,
    diff_lego_projects,
    get_ir_schema,
    inspect_lego_project,
    list_lego_hubs,
    list_lego_targets,
    mcp,
    merge_lego_projects,
    package_spike_python,
    search_lego_blocks,
    validate_lego_project,
)

runner = CliRunner()


def test_cli_discovery_commands():
    r_hubs = runner.invoke(app, ["hubs", "--json"])
    assert r_hubs.exit_code == 0
    assert "ev3" in json.loads(r_hubs.stdout)

    r_targets = runner.invoke(app, ["targets", "--json"])
    assert r_targets.exit_code == 0
    assert "llsp3" in json.loads(r_targets.stdout)

    r_blocks = runner.invoke(app, ["blocks", "-e", "ev3_classroom", "-q", "ultrasonic", "--json"])
    assert r_blocks.exit_code == 0
    blocks = json.loads(r_blocks.stdout)
    assert len(blocks) >= 2


def test_cli_end_to_end_pipeline(tmp_path: Path):
    lmsp_file = tmp_path / "ev3_square.lmsp"
    r1 = runner.invoke(app, ["preset", "square_drive", "--hub", "ev3", "--target", "lmsp", "-o", str(lmsp_file)])
    assert r1.exit_code == 0
    assert lmsp_file.exists()

    r2 = runner.invoke(app, ["validate", str(lmsp_file), "--json"])
    assert r2.exit_code == 0
    assert json.loads(r2.stdout)["valid"] is True

    r3 = runner.invoke(app, ["inspect", str(lmsp_file), "--json"])
    assert r3.exit_code == 0
    assert "when program starts" in json.loads(r3.stdout)["pseudocode"]

    pb_file = tmp_path / "ev3_square.py"
    r4 = runner.invoke(app, ["convert", str(lmsp_file), "--target", "pybricks", "--hub", "ev3", "-o", str(pb_file)])
    assert r4.exit_code == 0
    assert pb_file.exists()

    r5 = runner.invoke(app, ["deploy", str(pb_file), "--json"])
    assert r5.exit_code == 0
    assert json.loads(r5.stdout)["method"] == "pybricks"


@pytest.mark.asyncio
async def test_mcp_server_registration_and_tools(tmp_path: Path):
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    assert {
        "list_lego_hubs",
        "list_lego_targets",
        "search_lego_blocks",
        "get_ir_schema",
        "create_preset_project",
        "build_lego_project",
        "package_spike_python",
        "inspect_lego_project",
        "validate_lego_project",
        "convert_lego_project",
        "diff_lego_projects",
        "merge_lego_projects",
        "deploy_lego_project",
    } <= tool_names

    resources = await mcp.list_resources()
    assert len(resources) >= 3

    prompts = await mcp.list_prompts()
    assert any(p.name == "design_lego_robot_program" for p in prompts)

    # Exercise MCP tool functions directly
    assert "ev3" in list_lego_hubs()["hubs"]
    assert "lmsp" in list_lego_targets()["targets"]
    assert search_lego_blocks(ecosystem="spike_word_blocks", query="distance")["count"] >= 2
    schema_res = get_ir_schema(include_example=True)
    assert "properties" in schema_res["schema"]

    lmsp_out = str(tmp_path / "mcp_demo.lmsp")
    built = build_lego_project(program=schema_res["example"], target="lmsp", output_path=lmsp_out)
    assert built["validation"]["valid"] is True

    inspected = inspect_lego_project(lmsp_out)
    assert inspected["valid"] is True
    assert validate_lego_project(lmsp_out)["valid"] is True

    llsp3_out = str(tmp_path / "mcp_demo.llsp3")
    conv = convert_lego_project(lmsp_out, target="llsp3", output_path=llsp3_out)
    assert conv["validation"]["valid"] is True

    diff_res = diff_lego_projects(lmsp_out, llsp3_out)
    assert isinstance(diff_res["diff"], str)

    preset_out = str(tmp_path / "preset.lmsp")
    create_preset_project("square_drive", target="lmsp", output_path=preset_out, hub="ev3")
    merged_out = str(tmp_path / "merged.lmsp")
    merged = merge_lego_projects(preset_out, lmsp_out, merged_out, stack_indices=[1])
    assert merged["validation"]["valid"] is True

    spike_py_pkg = str(tmp_path / "custom_py.llsp3")
    pkg = package_spike_python("import runloop\nasync def main(): pass\nrunloop.run(main())\n", spike_py_pkg)
    assert pkg["validation"]["valid"] is True

    dep = deploy_lego_project(lmsp_out, execute=False)
    assert dep["method"] == "ev3_classroom"
