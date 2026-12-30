"""FastMCP server exposing all LEGO robotics programming tools, resources, and prompts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:  # pragma: no cover - fallback for mcp 1.x
    from mcp.server.fastmcp import FastMCP as _MCPServer  # type: ignore[no-redef]

from .builders import build_spike_llsp3_python
from .catalog import HUBS, TARGETS, list_blocks
from .deploy import check_toolchain, run_deploy
from .inspector import (
    diff_projects,
    inspect_project,
    merge_lego_stacks,
    validate_project,
)
from .ir import HubId, RobotProgram, preset_program
from .transpiler import TargetId, compile_program, convert_project


mcp = _MCPServer(
    "lego-brick-mcp",
    instructions=(
        "Unified MCP server for ALL LEGO robotics programming ecosystems: "
        "LEGO EV3 Classroom (.lmsp), LEGO SPIKE Prime/Essential & Robot Inventor (.llsp3 Word Blocks & Python), "
        "MIT Scratch 3.0 LEGO extensions (ev3, boost, wedo2 .sb3), Pybricks MicroPython (EV3, SPIKE, Technic, City, BOOST), "
        "and ev3dev2 Python. Call `get_ir_schema` or `list_lego_hubs` before authoring complex programs with `build_lego_project`."
    ),
)


# ---------------------------------------------------------------------------
# Resources
# ---------------------------------------------------------------------------

@mcp.resource("lego://hubs")
def resource_hubs() -> str:
    """Complete catalog of supported LEGO hubs, ports, sensors, and compatible targets."""
    return json.dumps({k: v.to_dict() for k, v in HUBS.items()}, indent=2)


@mcp.resource("lego://targets")
def resource_targets() -> str:
    """Complete catalog of supported output targets and file formats."""
    return json.dumps(TARGETS, indent=2)


@mcp.resource("lego://blocks/{ecosystem}")
def resource_blocks(ecosystem: str) -> str:
    """Verified block opcodes for a LEGO ecosystem (ev3_classroom, spike_word_blocks, scratch3_ev3, scratch3_boost, scratch3_wedo2, scratch3_core)."""
    return json.dumps(list_blocks(ecosystem=ecosystem), indent=2)


@mcp.resource("lego://schema/robot-program")
def resource_ir_schema() -> str:
    """JSON Schema for the unified RobotProgram Intermediate Representation."""
    return json.dumps(RobotProgram.model_json_schema(), indent=2)


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

@mcp.prompt()
def design_lego_robot_program(goal: str, hub: str = "ev3", target: str = "lmsp") -> str:
    """Prompt template guiding an AI assistant to design, build, and validate a LEGO robot program."""
    return (
        f"Design a LEGO robotics program for hub '{hub}' targeting '{target}' to accomplish:\n"
        f"{goal}\n\n"
        "Steps:\n"
        "1. Call `list_lego_hubs` to confirm valid motor/sensor ports for this hub.\n"
        "2. Call `get_ir_schema` if you need the exact `RobotProgram` IR fields.\n"
        "3. Call `build_lego_project` with the `RobotProgram` JSON, target, and output path.\n"
        "4. Call `inspect_lego_project` on the generated file to verify the decompiled blocks/code.\n"
        "5. Call `deploy_lego_project` (with execute=False) to give the user exact deployment instructions."
    )


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def list_lego_hubs() -> dict[str, Any]:
    """List all supported LEGO robotics hubs with valid motor/sensor ports, display/IMU specs, and supported output targets."""
    return {"hubs": {k: v.to_dict() for k, v in HUBS.items()}}


@mcp.tool()
def list_lego_targets() -> dict[str, Any]:
    """List all supported LEGO programming output targets (.lmsp, .llsp3, .sb3, Pybricks, ev3dev, SPIKE Python)."""
    return {"targets": TARGETS}


@mcp.tool()
def search_lego_blocks(
    ecosystem: str | None = None,
    category: str | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    """Search verified LEGO Scratch/Word-Block opcodes.

    Args:
        ecosystem: Optional filter: ev3_classroom, spike_word_blocks, scratch3_ev3, scratch3_boost, scratch3_wedo2, scratch3_core.
        category: Optional category filter (events, motors, movement, sensors, display, light, sound, control, etc.).
        query: Optional substring matched against opcode name or human-readable block template.
    """
    blocks = list_blocks(ecosystem=ecosystem, category=category, query=query)
    return {"count": len(blocks), "blocks": blocks}


@mcp.tool()
def get_ir_schema(include_example: bool = True) -> dict[str, Any]:
    """Return the JSON Schema for `RobotProgram` IR and an optional example program."""
    res: dict[str, Any] = {"schema": RobotProgram.model_json_schema()}
    if include_example:
        res["example"] = preset_program("obstacle_avoider", hub="ev3").model_dump(exclude_none=True)
    return res


@mcp.tool()
def create_preset_project(
    preset: str,
    target: TargetId,
    output_path: str,
    hub: HubId = "ev3",
) -> dict[str, Any]:
    """Build a ready-to-run LEGO robotics preset (`square_drive`, `obstacle_avoider`, `line_follower`).

    Args:
        preset: Preset name: square_drive, obstacle_avoider, or line_follower.
        target: Target format: lmsp, llsp3, llsp3_python, spike_python, sb3_ev3, sb3_boost, sb3_wedo2, pybricks, ev3dev.
        output_path: Destination file path on disk.
        hub: Target LEGO hub (ev3, spike_prime, spike_essential, robot_inventor, technic, city, boost, wedo2).
    """
    prog = preset_program(preset, hub=hub)
    res = compile_program(prog, target=target, output_path=output_path)
    res.pop("bytes", None)
    return res


@mcp.tool()
def build_lego_project(
    program: dict[str, Any],
    target: TargetId,
    output_path: str | None = None,
) -> dict[str, Any]:
    """Compile a unified `RobotProgram` IR dictionary into ANY LEGO programming target.

    Args:
        program: Valid `RobotProgram` JSON object (call `get_ir_schema` for schema & example).
        target: Output format: lmsp, llsp3, llsp3_python, spike_python, sb3_ev3, sb3_boost, sb3_wedo2, pybricks, ev3dev.
        output_path: Optional file path to save the compiled archive/script (required for binary formats .lmsp/.llsp3/.sb3 if you want it saved to disk).
    """
    ir_prog = RobotProgram.model_validate(program)
    res = compile_program(ir_prog, target=target, output_path=output_path)
    res.pop("bytes", None)
    return res


@mcp.tool()
def package_spike_python(
    python_code: str,
    output_path: str,
    name: str = "SPIKE Python Project",
    hub: HubId = "spike_prime",
    slot_index: int = 0,
) -> dict[str, Any]:
    """Package raw LEGO SPIKE App 3 Python source code into a valid `.llsp3` project archive."""
    prog = RobotProgram(name=name, hub=hub, slot_index=slot_index)
    data = build_spike_llsp3_python(prog, python_code=python_code)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return {
        "output_path": str(out),
        "size_bytes": len(data),
        "validation": validate_project(out),
    }


@mcp.tool()
def inspect_lego_project(path: str) -> dict[str, Any]:
    """Inspect, validate, and decompile any LEGO project file (.lmsp, .llsp3, .llsp, .sb3, .py, .json)."""
    return inspect_project(path)


@mcp.tool()
def validate_lego_project(path: str) -> dict[str, Any]:
    """Validate structural integrity, block pointers, assets, or Python AST of a LEGO project file."""
    return validate_project(path)


@mcp.tool()
def convert_lego_project(
    input_path: str,
    target: TargetId,
    output_path: str,
    hub: HubId | None = None,
) -> dict[str, Any]:
    """Cross-ecosystem transpiler: convert an existing LEGO project (.lmsp, .llsp3, .sb3, .json) to another target."""
    res = convert_project(input_path=input_path, target=target, output_path=output_path, hub=hub)
    res.pop("bytes", None)
    return res


@mcp.tool()
def diff_lego_projects(path_a: str, path_b: str) -> dict[str, Any]:
    """Return a unified diff of the decompiled pseudocode/code between two LEGO project files."""
    diff = diff_projects(path_a, path_b)
    return {"path_a": path_a, "path_b": path_b, "has_diff": bool(diff), "diff": diff}


@mcp.tool()
def merge_lego_projects(
    source_path: str,
    target_path: str,
    output_path: str,
    stack_indices: list[int] | None = None,
) -> dict[str, Any]:
    """Merge selected top-level stacks (1-indexed), My Blocks, variables, and lists from source into target (.lmsp, .llsp3, .sb3)."""
    return merge_lego_stacks(source_path, target_path, output_path, stack_indices=stack_indices)


@mcp.tool()
def deploy_lego_project(
    file_path: str,
    method: str = "auto",
    host: str = "robot@ev3dev.local",
    connection: str = "ble",
    hub_name: str | None = None,
    execute: bool = False,
) -> dict[str, Any]:
    """Generate deployment instructions/commands (and optionally run pybricksdev or ev3dev SSH/SCP when execute=True)."""
    plan = run_deploy(
        file_path=file_path,
        method=method,
        host=host,
        connection=connection,
        hub_name=hub_name,
        execute=execute,
    )
    plan["toolchain"] = check_toolchain()
    return plan


def main() -> None:
    """Run the `lego-brick-mcp` server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
