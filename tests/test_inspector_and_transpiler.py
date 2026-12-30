"""Tests for unified inspection, decompilation, diffing, stack merging, and cross-ecosystem transpiling."""

from __future__ import annotations

from pathlib import Path

from lego_brick_mcp.deploy import build_deploy_plan
from lego_brick_mcp.inspector import diff_projects, inspect_project, merge_lego_stacks
from lego_brick_mcp.ir import Action, RobotProgram, Script, Trigger, preset_program
from lego_brick_mcp.transpiler import compile_program, convert_project


def test_inspect_and_decompile_lmsp(tmp_path: Path):
    prog = preset_program("obstacle_avoider", hub="ev3")
    lmsp = tmp_path / "avoider.lmsp"
    compile_program(prog, target="lmsp", output_path=lmsp)

    info = inspect_project(lmsp)
    assert info["valid"] is True
    assert info["format"] == "lmsp"
    assert "when program starts" in info["pseudocode"]
    assert "set movement motors to B and C" in info["pseudocode"]
    assert "distance in cm" in info["pseudocode"]


def test_cross_ecosystem_conversion_chain(tmp_path: Path):
    # Start in EV3 Classroom (.lmsp) -> convert to SPIKE Word Blocks (.llsp3) -> Pybricks (.py) -> ev3dev (.py)
    prog = preset_program("obstacle_avoider", hub="ev3")
    lmsp = tmp_path / "origin.lmsp"
    compile_program(prog, target="lmsp", output_path=lmsp)

    llsp3 = tmp_path / "converted_spike.llsp3"
    r1 = convert_project(lmsp, target="llsp3", output_path=llsp3)
    assert r1["validation"]["valid"] is True
    spike_info = inspect_project(llsp3)
    assert "flipperevents_whenProgramStarts" in [s["opcode"] for s in spike_info["stacks"]]

    pybricks_py = tmp_path / "converted_pybricks.py"
    r2 = convert_project(llsp3, target="pybricks", output_path=pybricks_py, hub="spike_prime")
    assert r2["validation"]["valid"] is True
    assert "PrimeHub()" in pybricks_py.read_text(encoding="utf-8")

    ev3dev_py = tmp_path / "converted_ev3dev.py"
    r3 = convert_project(lmsp, target="ev3dev", output_path=ev3dev_py, hub="ev3")
    assert r3["validation"]["valid"] is True
    assert "MoveTank(" in ev3dev_py.read_text(encoding="utf-8")


def test_diff_and_merge_lego_stacks(tmp_path: Path):
    p1 = preset_program("square_drive", hub="ev3")
    p2 = RobotProgram(
        name="extra_stack",
        hub="ev3",
        variables={"counter": 1},
        scripts=[
            Script(
                name="Button Beep",
                trigger=Trigger(kind="button_pressed", button="center"),
                actions=[
                    Action(kind="change_var", name="counter", value=1),
                    Action(kind="beep", note=67, duration=0.3),
                ],
            )
        ],
    )
    f1 = tmp_path / "base.lmsp"
    f2 = tmp_path / "extra.lmsp"
    merged = tmp_path / "merged.lmsp"
    compile_program(p1, target="lmsp", output_path=f1)
    compile_program(p2, target="lmsp", output_path=f2)

    diff = diff_projects(f1, f2)
    assert diff.startswith("---")

    res = merge_lego_stacks(f2, f1, merged, stack_indices=[1])
    assert res["merged_stacks"] == 1
    assert res["validation"]["valid"] is True

    merged_info = inspect_project(merged)
    assert len(merged_info["stacks"]) == 2
    assert "counter" in merged_info["variables"]


def test_deploy_plans(tmp_path: Path):
    pb = tmp_path / "bot.py"
    compile_program(preset_program("square_drive", hub="spike_prime"), target="pybricks", output_path=pb)
    pb_plan = build_deploy_plan(pb)
    assert pb_plan["method"] == "pybricks"
    assert "pybricksdev run ble" in pb_plan["shell_preview"]

    ev3d = tmp_path / "ev3bot.py"
    compile_program(preset_program("square_drive", hub="ev3"), target="ev3dev", output_path=ev3d)
    ev3_plan = build_deploy_plan(ev3d)
    assert ev3_plan["method"] == "ev3dev"
    assert "scp" in ev3_plan["shell_preview"]

    lmsp = tmp_path / "bot.lmsp"
    compile_program(preset_program("square_drive", hub="ev3"), target="lmsp", output_path=lmsp)
    lmsp_plan = build_deploy_plan(lmsp)
    assert lmsp_plan["method"] == "ev3_classroom"
    assert lmsp_plan["automated"] is False
