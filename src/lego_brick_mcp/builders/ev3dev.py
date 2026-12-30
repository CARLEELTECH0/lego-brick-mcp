"""ev3dev2 Python code generator for LEGO MINDSTORMS EV3 running ev3dev Linux."""

from __future__ import annotations

import ast
from typing import Any

from ..ir import Action, Expr, RobotProgram


def _ev3dev_out(port: str) -> str:
    p = port.upper()
    return f"OUTPUT_{p}" if p in ("A", "B", "C", "D") else "OUTPUT_B"


def _ev3dev_in(port: str) -> str:
    p = str(port).upper()
    if p in ("1", "2", "3", "4"):
        return f"INPUT_{p}"
    mapped = {"A": "1", "B": "2", "C": "3", "D": "4"}.get(p, "1")
    return f"INPUT_{mapped}"


def _sensor_var(port: str, stype: str) -> str:
    return f"sensor_{stype}_{str(port).lower()}"


def _expr_code(expr: Expr | Any, program: RobotProgram, sensor_vars: dict[tuple[str, str], str]) -> str:
    if not isinstance(expr, Expr):
        return repr(expr)
    if expr.kind == "literal":
        return repr(expr.value)
    if expr.kind == "var":
        return str(expr.name or "x")
    if expr.kind == "timer":
        return "(time.monotonic() - start_time)"
    if expr.kind == "motor_position":
        p = (expr.port or program.hardware.left_motor).upper()
        return f"motor_{p.lower()}.position"
    if expr.kind == "button_pressed":
        btn = (expr.button or "enter").lower()
        btn = "enter" if btn == "center" else btn
        return f"btn.{btn}"
    if expr.kind == "not" and expr.operand:
        return f"(not ({_expr_code(expr.operand, program, sensor_vars)}))"
    if expr.kind == "binary" and expr.op:
        op = "%" if expr.op == "mod" else expr.op
        return f"({_expr_code(expr.left, program, sensor_vars)} {op} {_expr_code(expr.right, program, sensor_vars)})"
    if expr.kind == "sensor":
        st = expr.sensor_type or "ultrasonic"
        port = str(expr.port or program.hardware.sensor_port(st, default="4")).upper()
        var = sensor_vars.get((st, port), _sensor_var(port, st))
        if st in ("ultrasonic", "distance"):
            return f"{var}.distance_centimeters"
        if st == "color":
            if expr.metric == "reflection":
                return f"{var}.reflected_light_intensity"
            if expr.metric == "ambient":
                return f"{var}.ambient_light_intensity"
            return f"{var}.color_name"
        if st in ("touch", "force"):
            return f"{var}.is_pressed"
        if st == "gyro":
            return f"{var}.rate" if expr.metric == "rate" else f"{var}.angle"
        if st == "infrared":
            return f"{var}.proximity"
    return "0"


def _emit_actions(
    actions: list[Action],
    program: RobotProgram,
    sensor_vars: dict[tuple[str, str], str],
    indent: int = 0,
) -> list[str]:
    pad = "    " * indent
    lines: list[str] = []
    hw = program.hardware
    if not actions:
        return [f"{pad}pass"]

    for a in actions:
        k = a.kind
        if k == "set_drive_motors":
            lines.append(f"{pad}# Drive motors configured on {a.left_port or hw.left_motor} and {a.right_port or hw.right_motor}")
        elif k == "set_drive_speed":
            spd = _expr_code(a.speed if a.speed is not None else 50, program, sensor_vars)
            lines.append(f"{pad}drive_speed = {spd}")
        elif k == "drive_for":
            val = a.value if a.value is not None else 1
            sign = -1 if a.direction == "backward" else 1
            if a.unit == "seconds":
                lines.append(f"{pad}tank.on_for_seconds(SpeedPercent({sign} * drive_speed), SpeedPercent({sign} * drive_speed), {val})")
            elif a.unit == "degrees":
                lines.append(f"{pad}tank.on_for_degrees(SpeedPercent({sign} * drive_speed), SpeedPercent({sign} * drive_speed), {val})")
            else:
                rots = val
                if a.unit == "cm" and isinstance(val, (int, float)):
                    rots = round(val / ((hw.wheel_diameter_mm * 3.14159265) / 10.0), 2)
                lines.append(f"{pad}tank.on_for_rotations(SpeedPercent({sign} * drive_speed), SpeedPercent({sign} * drive_speed), {rots})")
        elif k == "turn_degrees":
            angle = a.angle if isinstance(a.angle, (int, float)) else 90
            steer = -100 if a.direction in ("left", "counterclockwise") else 100
            motor_deg = round(abs(angle) * (hw.axle_track_mm / hw.wheel_diameter_mm), 1)
            lines.append(f"{pad}steer.on_for_degrees({steer}, SpeedPercent(drive_speed), {motor_deg})")
        elif k == "drive_steer":
            st = _expr_code(a.steering if a.steering is not None else 0, program, sensor_vars)
            val = a.value if a.value is not None else 1
            lines.append(f"{pad}steer.on_for_rotations({st}, SpeedPercent(drive_speed), {val})")
        elif k == "drive_tank":
            ls = _expr_code(a.left_speed if a.left_speed is not None else 50, program, sensor_vars)
            rs = _expr_code(a.right_speed if a.right_speed is not None else 50, program, sensor_vars)
            if a.value is not None:
                lines.append(f"{pad}tank.on_for_rotations(SpeedPercent({ls}), SpeedPercent({rs}), {a.value})")
            else:
                lines.append(f"{pad}tank.on(SpeedPercent({ls}), SpeedPercent({rs}))")
        elif k == "start_driving":
            sign = -1 if a.direction == "backward" else 1
            st = _expr_code(a.steering, program, sensor_vars) if a.steering is not None else "0"
            lines.append(f"{pad}steer.on({st}, SpeedPercent({sign} * drive_speed))")
        elif k == "stop_driving":
            lines.append(f"{pad}tank.off()")
        elif k == "motor_run_for":
            p = (a.port or "A").lower()
            spd = _expr_code(a.speed if a.speed is not None else 50, program, sensor_vars)
            val = a.value if a.value is not None else 1
            sign = -1 if a.direction in ("backward", "counterclockwise") else 1
            if a.unit == "seconds":
                lines.append(f"{pad}motor_{p}.on_for_seconds(SpeedPercent({sign} * ({spd})), {val})")
            elif a.unit == "degrees":
                lines.append(f"{pad}motor_{p}.on_for_degrees(SpeedPercent({sign} * ({spd})), {val})")
            else:
                lines.append(f"{pad}motor_{p}.on_for_rotations(SpeedPercent({sign} * ({spd})), {val})")
        elif k == "motor_start":
            p = (a.port or "A").lower()
            spd = _expr_code(a.speed if a.speed is not None else 50, program, sensor_vars)
            sign = -1 if a.direction in ("backward", "counterclockwise") else 1
            lines.append(f"{pad}motor_{p}.on(SpeedPercent({sign} * ({spd})))")
        elif k == "motor_stop":
            p = (a.port or "A").lower()
            lines.append(f"{pad}motor_{p}.off()")
        elif k == "motor_reset":
            p = (a.port or "A").lower()
            lines.append(f"{pad}motor_{p}.position = 0")
        elif k == "display_text":
            lines.append(f"{pad}console.text_at({repr(a.text or '')}, column=1, row={a.line})")
        elif k == "display_clear":
            lines.append(f"{pad}console.reset_console()")
        elif k == "set_light":
            col = (a.color or "green").upper()
            if col == "OFF":
                lines.append(f"{pad}leds.all_off()")
            else:
                col_map = {"GREEN": "GREEN", "RED": "RED", "ORANGE": "ORANGE", "YELLOW": "YELLOW"}
                c = col_map.get(col, "GREEN")
                lines.append(f"{pad}leds.set_color('LEFT', {repr(c)})")
                lines.append(f"{pad}leds.set_color('RIGHT', {repr(c)})")
        elif k == "beep":
            note = int(a.note) if a.note is not None else 60
            freq = int(round(440.0 * (2.0 ** ((note - 69) / 12.0)))) if note <= 127 else int(note)
            dur = float(a.duration or 0.5)
            lines.append(f"{pad}sound.play_tone({freq}, {dur})")
        elif k == "wait":
            dur = float(a.duration or a.value or 1)
            lines.append(f"{pad}time.sleep({dur})")
        elif k == "wait_until":
            cond = _expr_code(a.condition, program, sensor_vars) if a.condition else "True"
            lines.append(f"{pad}while not ({cond}):")
            lines.append(f"{pad}    time.sleep(0.01)")
        elif k == "repeat":
            n = _expr_code(a.times if a.times is not None else 4, program, sensor_vars)
            lines.append(f"{pad}for _ in range(int({n})):")
            lines.extend(_emit_actions(a.body, program, sensor_vars, indent + 1))
        elif k == "forever":
            lines.append(f"{pad}while True:")
            lines.extend(_emit_actions(a.body, program, sensor_vars, indent + 1))
            lines.append(f"{pad}    time.sleep(0.01)")
        elif k == "repeat_until":
            cond = _expr_code(a.condition, program, sensor_vars) if a.condition else "True"
            lines.append(f"{pad}while not ({cond}):")
            lines.extend(_emit_actions(a.body, program, sensor_vars, indent + 1))
            lines.append(f"{pad}    time.sleep(0.01)")
        elif k == "if_else":
            cond = _expr_code(a.condition, program, sensor_vars) if a.condition else "True"
            lines.append(f"{pad}if {cond}:")
            lines.extend(_emit_actions(a.body, program, sensor_vars, indent + 1))
            if a.else_body:
                lines.append(f"{pad}else:")
                lines.extend(_emit_actions(a.else_body, program, sensor_vars, indent + 1))
        elif k == "set_var":
            lines.append(f"{pad}{a.name or 'x'} = {_expr_code(a.value, program, sensor_vars)}")
        elif k == "change_var":
            lines.append(f"{pad}{a.name or 'x'} += {_expr_code(a.value, program, sensor_vars)}")
        elif k == "reset_gyro":
            p = str(a.port or hw.sensor_port("gyro", default="2")).upper()
            gvar = sensor_vars.get(("gyro", p), _sensor_var(p, "gyro"))
            lines.append(f"{pad}{gvar}.reset()")
        elif k == "reset_timer":
            lines.append(f"{pad}start_time = time.monotonic()")
        elif k == "stop_all":
            lines.append(f"{pad}tank.off()")
            lines.append(f"{pad}raise SystemExit")
        elif k == "call_procedure":
            args = ", ".join(_expr_code(arg, program, sensor_vars) for arg in a.args)
            lines.append(f"{pad}{a.name or 'custom'}({args})")
        elif k == "comment":
            lines.append(f"{pad}# {a.text or ''}")
    return lines


def build_ev3dev_python(program: RobotProgram) -> str:
    """Generate clean, AST-validated `ev3dev2` Python 3 script for LEGO MINDSTORMS EV3."""
    sensor_imports: set[str] = set()
    sensor_inits: list[str] = []
    sensor_vars: dict[tuple[str, str], str] = {}

    cls_map = {
        "ultrasonic": "UltrasonicSensor",
        "distance": "UltrasonicSensor",
        "color": "ColorSensor",
        "touch": "TouchSensor",
        "force": "TouchSensor",
        "gyro": "GyroSensor",
        "infrared": "InfraredSensor",
    }

    for s in program.hardware.sensors:
        cls = cls_map.get(s.sensor_type)
        if cls:
            sensor_imports.add(cls)
            vname = _sensor_var(s.port, s.sensor_type)
            sensor_vars[(s.sensor_type, str(s.port).upper())] = vname
            sensor_inits.append(f"{vname} = {cls}({_ev3dev_in(s.port)})")

    lines = [
        "#!/usr/bin/env python3",
        f'"""{program.name} — ev3dev2 Python for LEGO MINDSTORMS EV3 (generated by lego-brick-mcp)."""',
        "",
        "import time",
        "from ev3dev2.button import Button",
        "from ev3dev2.console import Console",
        "from ev3dev2.led import Leds",
        "from ev3dev2.motor import LargeMotor, MediumMotor, MoveSteering, MoveTank, SpeedPercent, OUTPUT_A, OUTPUT_B, OUTPUT_C, OUTPUT_D",
        "from ev3dev2.sensor import INPUT_1, INPUT_2, INPUT_3, INPUT_4",
    ]
    if sensor_imports:
        lines.append(f"from ev3dev2.sensor.lego import {', '.join(sorted(sensor_imports))}")
    lines.extend(
        [
            "from ev3dev2.sound import Sound",
            "",
            "btn = Button()",
            "console = Console()",
            "leds = Leds()",
            "sound = Sound()",
            "start_time = time.monotonic()",
            "",
            f"tank = MoveTank({_ev3dev_out(program.hardware.left_motor)}, {_ev3dev_out(program.hardware.right_motor)})",
            f"steer = MoveSteering({_ev3dev_out(program.hardware.left_motor)}, {_ev3dev_out(program.hardware.right_motor)})",
            "drive_speed = 50",
        ]
    )

    drive_ports = {program.hardware.left_motor.upper(), program.hardware.right_motor.upper()}
    for m in program.hardware.motors:
        if m.port.upper() not in drive_ports:
            mcls = "MediumMotor" if m.motor_type == "medium" else "LargeMotor"
            lines.append(f"motor_{m.port.lower()} = {mcls}({_ev3dev_out(m.port)})")

    if sensor_inits:
        lines.append("")
        lines.extend(sensor_inits)

    if program.variables or program.lists:
        lines.append("")
        for vname, vval in program.variables.items():
            lines.append(f"{vname} = {repr(vval)}")
        for lname, lval in program.lists.items():
            lines.append(f"{lname} = {repr(lval)}")

    lines.append("")
    for proc in program.procedures:
        params = ", ".join(proc.params)
        lines.append(f"def {proc.name}({params}):")
        lines.extend(_emit_actions(proc.actions, program, sensor_vars, indent=1))
        lines.append("")

    for idx, script in enumerate(program.scripts):
        if script.name:
            lines.append(f"# --- Script {idx + 1}: {script.name} ---")
        lines.extend(_emit_actions(script.actions, program, sensor_vars, indent=0))
        lines.append("")

    code = "\n".join(lines).rstrip() + "\n"
    ast.parse(code)
    return code
