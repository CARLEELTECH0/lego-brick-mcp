"""Unified LEGO compiler & cross-ecosystem transpiler.

Supports:
1. Compiling a `RobotProgram` IR to ANY of the 9 targets:
   `lmsp`, `llsp3`, `llsp3_python`, `spike_python`, `sb3_ev3`, `sb3_boost`,
   `sb3_wedo2`, `pybricks`, `ev3dev`.
2. Lifting existing `.lmsp`, `.llsp3` (Word Blocks), `.sb3` (EV3/BOOST/WeDo2),
   or `.json` projects into `RobotProgram` IR so projects can be converted
   across LEGO ecosystems (e.g., EV3 Classroom `.lmsp` -> Pybricks `.py` or SPIKE `.llsp3`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from .builders import (
    build_ev3_classroom_lmsp,
    build_ev3dev_python,
    build_pybricks_python,
    build_scratch3_lego_sb3,
    build_spike_llsp3,
    build_spike_llsp3_python,
    build_spike_python_code,
)
from .catalog import EV3_OUTPUT_CODE_TO_PORT, TARGETS
from .inspector import _load_archive_components, validate_project
from .ir import Action, Expr, HardwareConfig, HubId, RobotProgram, Script, SensorConfig, Trigger


TargetId = Literal[
    "lmsp",
    "llsp3",
    "llsp3_python",
    "spike_python",
    "sb3_ev3",
    "sb3_boost",
    "sb3_wedo2",
    "pybricks",
    "ev3dev",
]


def compile_program(
    program: RobotProgram,
    target: TargetId,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Compile a `RobotProgram` into the requested LEGO target format."""
    if target not in TARGETS:
        raise ValueError(f"Unknown target '{target}'. Valid targets: {sorted(TARGETS.keys())}")

    content_bytes: bytes | None = None
    content_text: str | None = None

    if target == "lmsp":
        content_bytes = build_ev3_classroom_lmsp(program)
    elif target == "llsp3":
        content_bytes = build_spike_llsp3(program)
    elif target == "llsp3_python":
        content_bytes = build_spike_llsp3_python(program)
    elif target == "spike_python":
        content_text = build_spike_python_code(program)
    elif target == "sb3_ev3":
        content_bytes = build_scratch3_lego_sb3(program, extension="ev3")
    elif target == "sb3_boost":
        content_bytes = build_scratch3_lego_sb3(program, extension="boost")
    elif target == "sb3_wedo2":
        content_bytes = build_scratch3_lego_sb3(program, extension="wedo2")
    elif target == "pybricks":
        content_text = build_pybricks_python(program)
    elif target == "ev3dev":
        content_text = build_ev3dev_python(program)

    written_path: str | None = None
    validation: dict[str, Any] | None = None
    if output_path is not None:
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        if content_bytes is not None:
            out_p.write_bytes(content_bytes)
        elif content_text is not None:
            out_p.write_text(content_text, encoding="utf-8")
        written_path = str(out_p)
        validation = validate_project(out_p)

    return {
        "target": target,
        "hub": program.hub,
        "project_name": program.name,
        "output_path": written_path,
        "size_bytes": len(content_bytes) if content_bytes is not None else len((content_text or "").encode("utf-8")),
        "code": content_text,
        "bytes": content_bytes,
        "validation": validation,
    }


# ---------------------------------------------------------------------------
# Lifter: `.lmsp` / `.llsp3` / `.sb3` -> `RobotProgram` IR
# ---------------------------------------------------------------------------

def _input_num(blocks: dict[str, Any], inp: Any, default: float = 0.0) -> float | Expr:
    if not isinstance(inp, list) or len(inp) < 2:
        return default
    val = inp[1]
    if isinstance(val, list) and len(val) >= 2:
        if val[0] == 12:
            return Expr(kind="var", name=str(val[1]))
        try:
            f = float(val[1])
            return int(f) if f.is_integer() else f
        except (TypeError, ValueError):
            return default
    if isinstance(val, str) and val in blocks:
        expr = _lift_expr(blocks, val)
        if expr is not None:
            return expr
    return default


def _input_str(blocks: dict[str, Any], inp: Any, default: str = "") -> str:
    if not isinstance(inp, list) or len(inp) < 2:
        return default
    val = inp[1]
    if isinstance(val, list) and len(val) >= 2:
        return str(val[1])
    if isinstance(val, str) and val in blocks:
        blk = blocks[val]
        fields = blk.get("fields") or {}
        if fields:
            fval = next(iter(fields.values()))
            return str(fval[0] if isinstance(fval, list) and fval else fval)
    return default


def _lift_expr(blocks: dict[str, Any], bid: str) -> Expr | None:
    blk = blocks.get(bid)
    if not isinstance(blk, dict):
        return None
    op = blk.get("opcode", "")
    inputs = blk.get("inputs") or {}
    fields = blk.get("fields") or {}

    bin_ops = {
        "operator_add": ("+", "NUM1", "NUM2"),
        "operator_subtract": ("-", "NUM1", "NUM2"),
        "operator_multiply": ("*", "NUM1", "NUM2"),
        "operator_divide": ("/", "NUM1", "NUM2"),
        "operator_mod": ("mod", "NUM1", "NUM2"),
        "operator_lt": ("<", "OPERAND1", "OPERAND2"),
        "operator_gt": (">", "OPERAND1", "OPERAND2"),
        "operator_equals": ("==", "OPERAND1", "OPERAND2"),
        "operator_and": ("and", "OPERAND1", "OPERAND2"),
        "operator_or": ("or", "OPERAND1", "OPERAND2"),
    }
    if op in bin_ops:
        sym, k1, k2 = bin_ops[op]
        l_val = _input_num(blocks, inputs.get(k1), 0)
        r_val = _input_num(blocks, inputs.get(k2), 0)
        left = l_val if isinstance(l_val, Expr) else Expr(kind="literal", value=l_val)
        right = r_val if isinstance(r_val, Expr) else Expr(kind="literal", value=r_val)
        return Expr(kind="binary", op=sym, left=left, right=right)

    if op == "operator_not":
        ref = inputs.get("OPERAND")
        if isinstance(ref, list) and len(ref) >= 2 and isinstance(ref[1], str):
            inner = _lift_expr(blocks, ref[1])
            if inner:
                return Expr(kind="not", operand=inner)

    if op in ("ev3sensors_getEV3UltrasonicSensorDistance", "flippersensors_distance", "ev3_getDistance", "wedo2_getDistance"):
        port = _input_str(blocks, inputs.get("PORT"), "4" if op.startswith("ev3") else "C")
        return Expr(kind="sensor", sensor_type="ultrasonic", metric="distance_cm", port=port)

    if op in ("ev3sensors_getEV3ColorSensorReflected", "flippersensors_reflectivity", "ev3_getBrightness"):
        port = _input_str(blocks, inputs.get("PORT"), "3" if op.startswith("ev3") else "D")
        return Expr(kind="sensor", sensor_type="color", metric="reflection", port=port)

    if op in ("ev3sensors_getEV3ColorSensorColor", "flippersensors_color"):
        port = _input_str(blocks, inputs.get("PORT"), "3" if op.startswith("ev3") else "D")
        return Expr(kind="sensor", sensor_type="color", metric="color", port=port)

    if op in ("ev3sensors_isEV3TouchSensorPressed", "flippersensors_isPressed", "ev3_buttonPressed"):
        port = _input_str(blocks, inputs.get("PORT"), "1")
        return Expr(kind="sensor", sensor_type="touch", metric="pressed", port=port)

    if op in ("ev3sensors_getEV3GyroSensorAngle", "flippersensors_orientationAxis"):
        port = _input_str(blocks, inputs.get("PORT"), "2")
        return Expr(kind="sensor", sensor_type="gyro", metric="angle", port=port)

    if op in ("ev3sensors_timer", "flippersensors_timer", "sensing_timer"):
        return Expr(kind="timer")

    if op in ("ev3motor_position", "flippermoremotor_position", "flippermotor_absolutePosition"):
        raw_p = _input_str(blocks, inputs.get("PORT"), "A")
        port = EV3_OUTPUT_CODE_TO_PORT.get(raw_p, raw_p) if op.startswith("ev3") else raw_p
        return Expr(kind="motor_position", port=port)

    if op == "ev3sensors_isEV3BrickButtonPressed":
        return Expr(kind="button_pressed", button="center")

    if fields and blk.get("shadow"):
        val = next(iter(fields.values()))
        return Expr(kind="literal", value=val[0] if isinstance(val, list) else val)

    return None


def _lift_chain(blocks: dict[str, Any], start_id: str | None, discovered_sensors: dict[tuple[str, str], SensorConfig]) -> list[Action]:
    actions: list[Action] = []
    visited: set[str] = set()
    cur = start_id
    while cur and cur not in visited and cur in blocks:
        visited.add(cur)
        blk = blocks[cur]
        op = blk.get("opcode", "")
        inputs = blk.get("inputs") or {}
        fields = blk.get("fields") or {}

        def _f(name: str, default: str = "") -> str:
            v = fields.get(name)
            return str(v[0] if isinstance(v, list) and v else (v or default))

        if op == "control_wait":
            actions.append(Action(kind="wait", duration=_input_num(blocks, inputs.get("DURATION"), 1)))
        elif op == "control_repeat":
            sub = inputs.get("SUBSTACK")
            body = _lift_chain(blocks, sub[1], discovered_sensors) if (isinstance(sub, list) and len(sub) >= 2 and isinstance(sub[1], str)) else []
            actions.append(Action(kind="repeat", times=_input_num(blocks, inputs.get("TIMES"), 4), body=body))
        elif op == "control_forever":
            sub = inputs.get("SUBSTACK")
            body = _lift_chain(blocks, sub[1], discovered_sensors) if (isinstance(sub, list) and len(sub) >= 2 and isinstance(sub[1], str)) else []
            actions.append(Action(kind="forever", body=body))
        elif op in ("control_if", "control_if_else"):
            cond_ref = inputs.get("CONDITION")
            cond = _lift_expr(blocks, cond_ref[1]) if (isinstance(cond_ref, list) and len(cond_ref) >= 2 and isinstance(cond_ref[1], str)) else None
            _record_sensors_from_expr(cond, discovered_sensors)
            sub1 = inputs.get("SUBSTACK")
            sub2 = inputs.get("SUBSTACK2")
            body = _lift_chain(blocks, sub1[1], discovered_sensors) if (isinstance(sub1, list) and len(sub1) >= 2 and isinstance(sub1[1], str)) else []
            else_body = _lift_chain(blocks, sub2[1], discovered_sensors) if (isinstance(sub2, list) and len(sub2) >= 2 and isinstance(sub2[1], str)) else []
            actions.append(Action(kind="if_else", condition=cond, body=body, else_body=else_body))
        elif op == "control_wait_until":
            cond_ref = inputs.get("CONDITION")
            cond = _lift_expr(blocks, cond_ref[1]) if (isinstance(cond_ref, list) and len(cond_ref) >= 2 and isinstance(cond_ref[1], str)) else None
            _record_sensors_from_expr(cond, discovered_sensors)
            actions.append(Action(kind="wait_until", condition=cond))
        elif op == "control_repeat_until":
            cond_ref = inputs.get("CONDITION")
            cond = _lift_expr(blocks, cond_ref[1]) if (isinstance(cond_ref, list) and len(cond_ref) >= 2 and isinstance(cond_ref[1], str)) else None
            _record_sensors_from_expr(cond, discovered_sensors)
            sub = inputs.get("SUBSTACK")
            body = _lift_chain(blocks, sub[1], discovered_sensors) if (isinstance(sub, list) and len(sub) >= 2 and isinstance(sub[1], str)) else []
            actions.append(Action(kind="repeat_until", condition=cond, body=body))
        elif op == "data_setvariableto":
            actions.append(Action(kind="set_var", name=_f("VARIABLE", "x"), value=_input_num(blocks, inputs.get("VALUE"), 0)))
        elif op == "data_changevariableby":
            actions.append(Action(kind="change_var", name=_f("VARIABLE", "x"), value=_input_num(blocks, inputs.get("VALUE"), 1)))
        elif op == "ev3move_setMovementPair":
            lp = EV3_OUTPUT_CODE_TO_PORT.get(_input_str(blocks, inputs.get("LEFT_PORT"), "2"), "B")
            rp = EV3_OUTPUT_CODE_TO_PORT.get(_input_str(blocks, inputs.get("RIGHT_PORT"), "3"), "C")
            actions.append(Action(kind="set_drive_motors", left_port=lp, right_port=rp))
        elif op == "flippermove_setMovementPair":
            pair = _input_str(blocks, inputs.get("PAIR"), "AB")
            if "+" in pair:
                parts = pair.split("+")
                lp, rp = parts[0], parts[1] if len(parts) > 1 else "B"
            elif len(pair) >= 2:
                lp, rp = pair[0], pair[1]
            else:
                lp, rp = "A", "B"
            actions.append(Action(kind="set_drive_motors", left_port=lp, right_port=rp))
        elif op in ("ev3move_movementSpeed", "flippermove_movementSpeed"):
            actions.append(Action(kind="set_drive_speed", speed=_input_num(blocks, inputs.get("SPEED"), 50)))
        elif op in ("ev3move_move", "flippermove_move"):
            raw_dir = _f("DIRECTION", "") or _input_str(blocks, inputs.get("DIRECTION"), "forward")
            direction = "backward" if raw_dir in ("backward", "back") else "forward"
            unit = _f("UNIT", "rotations")
            if unit not in ("rotations", "degrees", "seconds", "cm", "inches", "mm"):
                unit = "rotations"
            actions.append(Action(kind="drive_for", direction=direction, value=_input_num(blocks, inputs.get("VALUE"), 1), unit=unit))
        elif op in ("ev3move_steer", "flippermove_steer"):
            steer = _input_num(blocks, inputs.get("STEERING"), 0)
            val = _input_num(blocks, inputs.get("VALUE"), 1)
            unit = _f("UNIT", "rotations")
            if unit not in ("rotations", "degrees", "seconds", "cm", "inches", "mm"):
                unit = "rotations"
            actions.append(Action(kind="drive_steer", steering=steer, value=val, unit=unit))
        elif op in ("ev3move_startDualSpeed", "flippermoremove_startDualSpeed"):
            ls = _input_num(blocks, inputs.get("LEFT_SPEED") or inputs.get("LEFT"), 50)
            rs = _input_num(blocks, inputs.get("RIGHT_SPEED") or inputs.get("RIGHT"), 50)
            actions.append(Action(kind="drive_tank", left_speed=ls, right_speed=rs))
        elif op in ("ev3move_startSteer", "ev3move_startSteerAtSpeed", "flippermove_startMove", "flippermove_startSteer"):
            actions.append(Action(kind="start_driving", direction="forward"))
        elif op in ("ev3move_stopMove", "flippermove_stopMove"):
            actions.append(Action(kind="stop_driving"))
        elif op in ("ev3display_displayText", "flipperlight_lightDisplayText", "looks_sayforsecs"):
            txt = _input_str(blocks, inputs.get("TEXT") or inputs.get("MESSAGE"), "")
            actions.append(Action(kind="display_text", text=txt))
        elif op in ("ev3display_displayClear", "flipperlight_lightDisplayOff"):
            actions.append(Action(kind="display_clear"))
        elif op in ("ev3display_setStatusLight", "flipperlight_centerButtonLight"):
            actions.append(Action(kind="set_light", color="green"))
        elif op in ("ev3sound_beepForTime", "flippersound_beepForTime", "ev3_beep", "wedo2_playNoteFor"):
            note = _input_num(blocks, inputs.get("NOTE"), 60)
            dur = _input_num(blocks, inputs.get("DURATION") or inputs.get("TIME"), 0.5)
            actions.append(Action(kind="beep", note=note if isinstance(note, (int, float)) else 60, duration=dur))
        elif op in ("ev3motor_motorTurnFor", "flippermotor_motorTurnForDirection", "ev3_motorTurnClockwise", "ev3_motorTurnCounterClockwise", "boost_motorOnFor", "wedo2_motorOnFor"):
            raw_p = _input_str(blocks, inputs.get("PORT") or inputs.get("MOTOR_ID"), "A")
            port = EV3_OUTPUT_CODE_TO_PORT.get(raw_p, raw_p) if op.startswith("ev3motor") else raw_p
            if port not in ("A", "B", "C", "D", "E", "F"):
                port = "A"
            direction = "counterclockwise" if "CounterClockwise" in op else "clockwise"
            val = _input_num(blocks, inputs.get("VALUE") or inputs.get("TIME") or inputs.get("DURATION"), 1)
            unit = "seconds" if op in ("ev3_motorTurnClockwise", "ev3_motorTurnCounterClockwise", "boost_motorOnFor", "wedo2_motorOnFor") else "rotations"
            actions.append(Action(kind="motor_run_for", port=port, direction=direction, value=val, unit=unit))
        elif op in ("ev3motor_motorStop", "flippermotor_motorStop", "boost_motorOff", "wedo2_motorOff"):
            raw_p = _input_str(blocks, inputs.get("PORT") or inputs.get("MOTOR_ID"), "A")
            port = EV3_OUTPUT_CODE_TO_PORT.get(raw_p, raw_p) if op.startswith("ev3motor") else raw_p
            if port not in ("A", "B", "C", "D", "E", "F"):
                port = "A"
            actions.append(Action(kind="motor_stop", port=port))
        elif op in ("ev3sensors_resetEV3GyroSensorAngle", "flippersensors_resetYaw"):
            actions.append(Action(kind="reset_gyro"))
        elif op in ("ev3sensors_resetTimer", "flippersensors_resetTimer"):
            actions.append(Action(kind="reset_timer"))
        elif op in ("control_stop", "ev3control_stop"):
            actions.append(Action(kind="stop_all"))

        cur = blk.get("next")
    return actions


def _record_sensors_from_expr(expr: Expr | None, discovered: dict[tuple[str, str], SensorConfig]) -> None:
    if expr is None:
        return
    if expr.kind == "sensor" and expr.sensor_type and expr.port:
        key = (expr.sensor_type, expr.port.upper())
        if key not in discovered:
            discovered[key] = SensorConfig(port=expr.port.upper(), sensor_type=expr.sensor_type)
    if expr.left:
        _record_sensors_from_expr(expr.left, discovered)
    if expr.right:
        _record_sensors_from_expr(expr.right, discovered)
    if expr.operand:
        _record_sensors_from_expr(expr.operand, discovered)


def decompile_to_ir(path: str | Path, target_hub: HubId | None = None) -> RobotProgram:
    """Lift a `.lmsp`, `.llsp3`, `.llsp`, `.sb3`, or `.json` file into a `RobotProgram` IR."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        prog = RobotProgram.model_validate(json.loads(p.read_text(encoding="utf-8")))
        if target_hub:
            prog = prog.model_copy(update={"hub": target_hub})
        return prog

    comp = _load_archive_components(p)
    if comp["project_json"] is None:
        raise ValueError(f"Cannot lift Python-only archive '{p}' into Scratch IR (use inspect_project instead).")

    pj = comp["project_json"]
    exts = set(pj.get("extensions", []))
    inferred_hub: HubId = "ev3"
    if comp["format"] in ("llsp3", "llsp") or any(e.startswith("flipper") for e in exts):
        inferred_hub = "spike_prime"
    elif "boost" in exts:
        inferred_hub = "boost"
    elif "wedo2" in exts:
        inferred_hub = "wedo2"

    hub = target_hub or inferred_hub
    stage = next((t for t in pj["targets"] if t.get("isStage")), pj["targets"][0])
    sprite = next((t for t in pj["targets"] if not t.get("isStage")), pj["targets"][0])

    raw_vars = {**(stage.get("variables") or {}), **(sprite.get("variables") or {})}
    raw_lists = {**(stage.get("lists") or {}), **(sprite.get("lists") or {})}
    variables = {str(v[0]): v[1] for v in raw_vars.values() if isinstance(v, list) and len(v) >= 2}
    lists = {str(l[0]): list(l[1]) for l in raw_lists.values() if isinstance(l, list) and len(l) >= 2}

    blocks = sprite.get("blocks") or {}
    discovered_sensors: dict[tuple[str, str], SensorConfig] = {}
    scripts: list[Script] = []

    left_motor = "B" if hub == "ev3" else "A"
    right_motor = "C" if hub == "ev3" else "B"

    for bid, blk in blocks.items():
        if isinstance(blk, dict) and blk.get("topLevel") and not blk.get("shadow"):
            if blk.get("opcode") == "procedures_definition":
                continue
            body_actions = _lift_chain(blocks, blk.get("next"), discovered_sensors)
            for a in body_actions:
                if a.kind == "set_drive_motors" and a.left_port and a.right_port:
                    left_motor, right_motor = a.left_port, a.right_port
            scripts.append(Script(name=blk.get("opcode"), trigger=Trigger(kind="program_start"), actions=body_actions))

    # Remap sensor ports cleanly when cross-converting between EV3 (1-4) and SPIKE/Technic (A-F)
    remapped_sensors: list[SensorConfig] = []
    ev3_to_alpha = {"1": "C", "2": "D", "3": "E", "4": "F"}
    alpha_to_ev3 = {"A": "1", "B": "2", "C": "3", "D": "4", "E": "3", "F": "4"}
    for sc in discovered_sensors.values():
        port = sc.port
        if hub == "ev3" and port in alpha_to_ev3:
            port = alpha_to_ev3[port]
        elif hub != "ev3" and port in ev3_to_alpha:
            port = ev3_to_alpha[port]
        remapped_sensors.append(SensorConfig(port=port, sensor_type=sc.sensor_type))

    name = (comp["manifest"] or {}).get("name") or sprite.get("name") or p.stem
    return RobotProgram(
        name=name,
        hub=hub,
        hardware=HardwareConfig(left_motor=left_motor, right_motor=right_motor, sensors=remapped_sensors),
        variables=variables,
        lists=lists,
        scripts=scripts,
    )


def convert_project(
    input_path: str | Path,
    target: TargetId,
    output_path: str | Path,
    hub: HubId | None = None,
) -> dict[str, Any]:
    """Convert a LEGO project file from one ecosystem to another via the unified RobotProgram IR."""
    inferred_hub = hub
    if inferred_hub is None:
        if target in ("lmsp", "sb3_ev3", "ev3dev"):
            inferred_hub = "ev3"
        elif target in ("llsp3", "llsp3_python", "spike_python"):
            inferred_hub = "spike_prime"
        elif target == "sb3_boost":
            inferred_hub = "boost"
        elif target == "sb3_wedo2":
            inferred_hub = "wedo2"

    ir_prog = decompile_to_ir(input_path, target_hub=inferred_hub)
    result = compile_program(ir_prog, target=target, output_path=output_path)
    result["source_path"] = str(input_path)
    result["ir_summary"] = {
        "name": ir_prog.name,
        "hub": ir_prog.hub,
        "scripts": len(ir_prog.scripts),
        "sensors": [s.model_dump() for s in ir_prog.hardware.sensors],
    }
    return result
