"""Tests for all 9 LEGO programming target builders and hardware validation."""

from __future__ import annotations

import ast
import io
import json
import zipfile
from pathlib import Path

import pytest

from lego_brick_mcp.catalog import HUBS, TARGETS, list_blocks
from lego_brick_mcp.ir import Action, HardwareConfig, Procedure, RobotProgram, Script, SensorConfig, Trigger, preset_program
from lego_brick_mcp.sb3_core import validate_sb3_bytes
from lego_brick_mcp.transpiler import compile_program


def test_catalog_completeness():
    assert {"ev3", "spike_prime", "spike_essential", "robot_inventor", "technic", "city", "boost", "wedo2"} <= set(HUBS)
    assert {"lmsp", "llsp3", "llsp3_python", "spike_python", "sb3_ev3", "sb3_boost", "sb3_wedo2", "pybricks", "ev3dev"} == set(TARGETS)
    assert len(list_blocks(ecosystem="ev3_classroom")) >= 45
    assert len(list_blocks(ecosystem="spike_word_blocks")) >= 45
    assert len(list_blocks(ecosystem="scratch3_ev3")) == 11
    assert len(list_blocks(ecosystem="scratch3_boost")) == 12
    assert len(list_blocks(ecosystem="scratch3_wedo2")) == 12


def test_invalid_port_rejected():
    with pytest.raises(ValueError, match="Sensor port '5' is invalid"):
        RobotProgram(
            hub="ev3",
            hardware=HardwareConfig(sensors=[SensorConfig(port="5", sensor_type="ultrasonic")]),
        )
    with pytest.raises(ValueError, match="Motor port 'E' is invalid"):
        RobotProgram(
            hub="ev3",
            hardware=HardwareConfig(motors=[{"port": "E", "motor_type": "large"}]),
        )


def test_build_ev3_classroom_lmsp(tmp_path: Path):
    prog = preset_program("obstacle_avoider", hub="ev3")
    out = tmp_path / "avoider.lmsp"
    res = compile_program(prog, target="lmsp", output_path=out)
    assert res["validation"]["valid"] is True
    assert out.exists()

    with zipfile.ZipFile(out, "r") as zf:
        names = set(zf.namelist())
        assert {"manifest.json", "icon.svg", "scratch.sb3"} <= names
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["type"] == "word-blocks"
        assert manifest["appType"] == "ev3"
        sb3_data = zf.read("scratch.sb3")
        val = validate_sb3_bytes(sb3_data)
        assert val["valid"] is True
        with zipfile.ZipFile(io.BytesIO(sb3_data), "r") as sf:
            pj = json.loads(sf.read("project.json"))
            opcodes = {b["opcode"] for b in pj["targets"][1]["blocks"].values()}
            assert "ev3events_whenProgramStarts" in opcodes
            assert "ev3move_setMovementPair" in opcodes
            assert "ev3sensors_getEV3UltrasonicSensorDistance" in opcodes
            assert "ev3sound_beepForTime" in opcodes


def test_build_spike_llsp3_word_blocks_and_python(tmp_path: Path):
    prog = preset_program("line_follower", hub="spike_prime")
    prog.procedures.append(
        Procedure(
            name="chime",
            params=[],
            actions=[Action(kind="beep", note=72, duration=0.2)],
        )
    )
    prog.scripts[0].actions.insert(0, Action(kind="call_procedure", name="chime"))

    wb_out = tmp_path / "line_follower.llsp3"
    wb_res = compile_program(prog, target="llsp3", output_path=wb_out)
    assert wb_res["validation"]["valid"] is True

    with zipfile.ZipFile(wb_out, "r") as zf:
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["type"] == "word-blocks"
        assert manifest["appType"] == "spike"
        with zipfile.ZipFile(io.BytesIO(zf.read("scratch.sb3")), "r") as sf:
            pj = json.loads(sf.read("project.json"))
            opcodes = {b["opcode"] for b in pj["targets"][1]["blocks"].values()}
            assert "flipperevents_whenProgramStarts" in opcodes
            assert "flippersensors_reflectivity" in opcodes
            assert "flippermoremove_startDualSpeed" in opcodes
            assert "procedures_definition" in opcodes
            assert "procedures_call" in opcodes

    py_out = tmp_path / "line_follower_py.llsp3"
    py_res = compile_program(prog, target="llsp3_python", output_path=py_out)
    assert py_res["validation"]["valid"] is True
    with zipfile.ZipFile(py_out, "r") as zf:
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["type"] == "python"
        body = json.loads(zf.read("projectbody.json"))
        ast.parse(body["main"])
        assert "import runloop" in body["main"]
        assert "color_sensor.reflection" in body["main"]


@pytest.mark.parametrize(
    ("target", "hub", "expected_ext", "expected_opcode"),
    [
        ("sb3_ev3", "ev3", "ev3", "ev3_beep"),
        ("sb3_boost", "boost", "boost", "boost_setLightHue"),
        ("sb3_wedo2", "wedo2", "wedo2", "wedo2_playNoteFor"),
    ],
)
def test_build_scratch3_lego_extensions(tmp_path: Path, target: str, hub: str, expected_ext: str, expected_opcode: str):
    prog = preset_program("square_drive", hub=hub)  # type: ignore[arg-type]
    out = tmp_path / f"{target}.sb3"
    res = compile_program(prog, target=target, output_path=out)  # type: ignore[arg-type]
    assert res["validation"]["valid"] is True
    with zipfile.ZipFile(out, "r") as zf:
        pj = json.loads(zf.read("project.json"))
        assert expected_ext in pj["extensions"]
        opcodes = {b["opcode"] for b in pj["targets"][1]["blocks"].values()}
        assert expected_opcode in opcodes


@pytest.mark.parametrize(
    ("hub", "expected_hub_cls"),
    [
        ("ev3", "EV3Brick"),
        ("spike_prime", "PrimeHub"),
        ("spike_essential", "EssentialHub"),
        ("robot_inventor", "InventorHub"),
        ("technic", "TechnicHub"),
        ("city", "CityHub"),
        ("boost", "MoveHub"),
    ],
)
def test_build_pybricks_all_hubs(tmp_path: Path, hub: str, expected_hub_cls: str):
    prog = preset_program("square_drive", hub=hub)  # type: ignore[arg-type]
    out = tmp_path / f"{hub}_pybricks.py"
    res = compile_program(prog, target="pybricks", output_path=out)
    assert res["validation"]["valid"] is True
    code = out.read_text(encoding="utf-8")
    ast.parse(code)
    assert expected_hub_cls in code
    assert "DriveBase(" in code


def test_build_ev3dev_python(tmp_path: Path):
    prog = preset_program("obstacle_avoider", hub="ev3")
    out = tmp_path / "ev3dev_avoider.py"
    res = compile_program(prog, target="ev3dev", output_path=out)
    assert res["validation"]["valid"] is True
    code = out.read_text(encoding="utf-8")
    ast.parse(code)
    assert "from ev3dev2.motor import" in code
    assert "UltrasonicSensor(INPUT_4)" in code
