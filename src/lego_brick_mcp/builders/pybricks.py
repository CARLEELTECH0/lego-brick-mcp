"""Pybricks MicroPython code generator for all Pybricks-compatible LEGO hubs.

Supports:
- EV3 (`EV3Brick`, `pybricks.ev3devices`)
- SPIKE Prime (`PrimeHub`, `pybricks.pupdevices`)
- SPIKE Essential (`EssentialHub`, `pybricks.pupdevices`)
- MINDSTORMS Robot Inventor (`InventorHub`, `pybricks.pupdevices`)
- Technic Hub (`TechnicHub`, `pybricks.pupdevices`)
- City Hub (`CityHub`, `pybricks.pupdevices`)
- BOOST Move Hub (`MoveHub`, `pybricks.pupdevices`)
"""

from __future__ import annotations

import ast
from typing import Any

from ..catalog import HUBS
from ..ir import Action, Expr, RobotProgram


def _pybricks_port(port: str, hub: str) -> str:
    p = port.upper()
    if hub == "ev3" and p in ("1", "2", "3", "4"):
        return f"Port.S{p}"
    if hub != "ev3" and p in ("1", "2", "3", "4"):
        mapped = {"1": "C", "2": "D", "3": "E", "4": "F"}[p]
        return f"Port.{mapped}"
    return f"Port.{p}"


def _sensor_var(port: str, stype: str) -> str:
    clean_p = port.upper().replace("S", "")
    return f"sensor_{stype}_{clean_p.lower()}"


def _expr_code(expr: Expr | Any, program: RobotProgram, sensor_vars: dict[tuple[str, str], str]) -> str:
    if not isinstance(expr, Expr):
        return repr(expr)
    if expr.kind == "literal":
        return repr(expr.value)
    if expr.kind == "var":
        return str(expr.name or "x")
    if expr.kind == "timer":
        return "(stopwatch.time() / 1000.0)"
    if expr.kind == "motor_position":
        p = (expr.port or program.hardware.left_motor).upper()
        return f"motor_{p.lower()}.angle()"
    if expr.kind == "button_pressed":
        btn = (expr.button or "center").upper()
        if program.hub == "ev3":
            return f"(Button.{btn} in hub.buttons.pressed())"
        return f"(Button.{btn} in hub.buttons.pressed())"
    if expr.kind == "not" and expr.operand:
        return f"(not ({_expr_code(expr.operand, program, sensor_vars)}))"
    if expr.kind == "binary" and expr.op:
        op = "%" if expr.op == "mod" else expr.op
        return f"({_expr_code(expr.left, program, sensor_vars)} {op} {_expr_code(expr.right, program, sensor_vars)})"
    if expr.kind == "sensor":
        st = expr.sensor_type or "ultrasonic"
        default_port = "4" if program.hub == "ev3" else "C"
        port = (expr.port or program.hardware.sensor_port(st, default=default_port)).upper()
        var = sensor_vars.get((st, port), _sensor_var(port, st))
        if st in ("ultrasonic", "distance"):
            if expr.metric == "distance_mm":
                return f"{var}.distance()"
            return f"({var}.distance() / 10.0)"
        if st == "color":
            if expr.metric == "reflection":
                return f"{var}.reflection()"
            if expr.metric == "ambient":
                return f"{var}.ambient()"
            return f"{var}.color()"
        if st in ("touch", "force"):
            if expr.metric == "force_n":
                return f"{var}.force()"
            return f"{var}.pressed()"
        if st == "gyro":
            if program.hub == "ev3":
                return f"{var}.speed()" if expr.metric == "rate" else f"{var}.angle()"
            return "hub.imu.heading()"
        if st == "infrared":
            return f"{var}.distance()"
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
            lines.append(f"{pad}# DriveBase configured on ports {a.left_port or hw.left_motor} and {a.right_port or hw.right_motor}")
        elif k == "set_drive_speed":
            spd = _expr_code(a.speed if a.speed is not None else 50, program, sensor_vars)
            lines.append(f"{pad}drive_speed_mm_s = int(({spd}) * 4)  # % -> mm/s")
            lines.append(f"{pad}robot.settings(straight_speed=drive_speed_mm_s)")
        elif k == "drive_for":
            val = a.value if a.value is not None else 1
            sign = -1 if a.direction == "backward" else 1
            if a.unit == "seconds":
                ms = int(round(float(val) * 1000)) if isinstance(val, (int, float)) else f"int(({_expr_code(val, program, sensor_vars)}) * 1000)"
                lines.append(f"{pad}robot.drive({sign} * drive_speed_mm_s, 0)")
                lines.append(f"{pad}wait({ms})")
                lines.append(f"{pad}robot.stop()")
            else:
                if a.unit == "mm" and isinstance(val, (int, float)):
                    dist_mm = round(sign * float(val), 1)
                elif a.unit == "cm" and isinstance(val, (int, float)):
                    dist_mm = round(sign * float(val) * 10.0, 1)
                elif a.unit == "degrees" and isinstance(val, (int, float)):
                    dist_mm = round(sign * (float(val) / 360.0) * hw.wheel_diameter_mm * 3.14159265, 1)
                elif isinstance(val, (int, float)):
                    dist_mm = round(sign * float(val) * hw.wheel_diameter_mm * 3.14159265, 1)
                else:
                    dist_mm = f"({sign} * ({_expr_code(val, program, sensor_vars)}) * {round(hw.wheel_diameter_mm * 3.14159265, 2)})"
                lines.append(f"{pad}robot.straight({dist_mm})")
        elif k == "turn_degrees":
            angle = a.angle if isinstance(a.angle, (int, float)) else 90
            signed = -abs(angle) if a.direction in ("left", "counterclockwise") else abs(angle)
            lines.append(f"{pad}robot.turn({signed})")
        elif k == "drive_steer":
            steer = _expr_code(a.steering if a.steering is not None else 0, program, sensor_vars)
            val = a.value if a.value is not None else 1
            ms = int(round(float(val) * 1000)) if isinstance(val, (int, float)) else 1000
            lines.append(f"{pad}robot.drive(drive_speed_mm_s, int(({steer}) * 1.8))")
            lines.append(f"{pad}wait({ms})")
            lines.append(f"{pad}robot.stop()")
        elif k == "drive_tank":
            ls = _expr_code(a.left_speed if a.left_speed is not None else 50, program, sensor_vars)
            rs = _expr_code(a.right_speed if a.right_speed is not None else 50, program, sensor_vars)
            lines.append(f"{pad}left_motor.run(int(({ls}) * 7.2))")
            lines.append(f"{pad}right_motor.run(int(({rs}) * 7.2))")
            if a.value is not None:
                ms = int(round(float(a.value) * 1000)) if isinstance(a.value, (int, float)) else 1000
                lines.append(f"{pad}wait({ms})")
                lines.append(f"{pad}left_motor.stop()")
                lines.append(f"{pad}right_motor.stop()")
        elif k == "start_driving":
            sign = -1 if a.direction == "backward" else 1
            turn_rate = _expr_code(a.steering, program, sensor_vars) if a.steering is not None else "0"
            lines.append(f"{pad}robot.drive({sign} * drive_speed_mm_s, int(({turn_rate}) * 1.8))")
        elif k == "stop_driving":
            lines.append(f"{pad}robot.stop()")
        elif k == "motor_run_for":
            p = (a.port or hw.left_motor).upper()
            mvar = f"motor_{p.lower()}"
            spd = _expr_code(a.speed if a.speed is not None else 50, program, sensor_vars)
            val = a.value if a.value is not None else 1
            sign = -1 if a.direction in ("backward", "counterclockwise") else 1
            if a.unit == "seconds":
                ms = int(round(float(val) * 1000)) if isinstance(val, (int, float)) else 1000
                lines.append(f"{pad}{mvar}.run_time({sign} * int(({spd}) * 7.2), {ms})")
            else:
                deg = round(float(val) * 360.0, 1) if (a.unit == "rotations" and isinstance(val, (int, float))) else val
                lines.append(f"{pad}{mvar}.run_angle({sign} * int(({spd}) * 7.2), {deg})")
        elif k == "motor_start":
            p = (a.port or hw.left_motor).upper()
            spd = _expr_code(a.speed if a.speed is not None else 50, program, sensor_vars)
            sign = -1 if a.direction in ("backward", "counterclockwise") else 1
            lines.append(f"{pad}motor_{p.lower()}.run({sign} * int(({spd}) * 7.2))")
        elif k == "motor_stop":
            p = (a.port or hw.left_motor).upper()
            lines.append(f"{pad}motor_{p.lower()}.stop()")
        elif k == "motor_reset":
            p = (a.port or hw.left_motor).upper()
            lines.append(f"{pad}motor_{p.lower()}.reset_angle(0)")
        elif k == "display_text":
            txt = repr(a.text or "")
            if program.hub == "ev3":
                lines.append(f"{pad}hub.screen.print({txt})")
            elif program.hub in ("spike_prime", "robot_inventor"):
                lines.append(f"{pad}hub.display.text({txt})")
            else:
                lines.append(f"{pad}print({txt})")
        elif k == "display_clear":
            if program.hub == "ev3":
                lines.append(f"{pad}hub.screen.clear()")
            elif program.hub in ("spike_prime", "robot_inventor"):
                lines.append(f"{pad}hub.display.off()")
        elif k == "set_light":
            col = (a.color or "green").upper()
            if col == "OFF":
                lines.append(f"{pad}hub.light.off()")
            else:
                lines.append(f"{pad}hub.light.on(Color.{col})")
        elif k == "beep":
            note = int(a.note) if a.note is not None else 60
            freq = int(round(440.0 * (2.0 ** ((note - 69) / 12.0)))) if note <= 127 else int(note)
            ms = int(round(float(a.duration or 0.5) * 1000))
            if program.hub in ("ev3", "spike_prime", "robot_inventor"):
                lines.append(f"{pad}hub.speaker.beep({freq}, {ms})")
            else:
                lines.append(f"{pad}# Hub '{program.hub}' has no built-in speaker (beep {freq} Hz for {ms} ms)")
        elif k == "wait":
            ms = int(round(float(a.duration or a.value or 1) * 1000))
            lines.append(f"{pad}wait({ms})")
        elif k == "wait_until":
            cond = _expr_code(a.condition, program, sensor_vars) if a.condition else "True"
            lines.append(f"{pad}while not ({cond}):")
            lines.append(f"{pad}    wait(10)")
        elif k == "repeat":
            n = _expr_code(a.times if a.times is not None else 4, program, sensor_vars)
            lines.append(f"{pad}for _ in range(int({n})):")
            lines.extend(_emit_actions(a.body, program, sensor_vars, indent + 1))
        elif k == "forever":
            lines.append(f"{pad}while True:")
            lines.extend(_emit_actions(a.body, program, sensor_vars, indent + 1))
            lines.append(f"{pad}    wait(10)")
        elif k == "repeat_until":
            cond = _expr_code(a.condition, program, sensor_vars) if a.condition else "True"
            lines.append(f"{pad}while not ({cond}):")
            lines.extend(_emit_actions(a.body, program, sensor_vars, indent + 1))
            lines.append(f"{pad}    wait(10)")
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
        elif k == "list_add":
            lines.append(f"{pad}{a.name or 'items'}.append({_expr_code(a.value, program, sensor_vars)})")
        elif k == "list_clear":
            lines.append(f"{pad}{a.name or 'items'}.clear()")
        elif k == "reset_gyro":
            if program.hub == "ev3":
                p = (a.port or hw.sensor_port("gyro", default="2")).upper()
                gvar = sensor_vars.get(("gyro", p), _sensor_var(p, "gyro"))
                lines.append(f"{pad}{gvar}.reset_angle(0)")
            elif HUBS[program.hub].has_imu:
                lines.append(f"{pad}hub.imu.reset_heading(0)")
        elif k == "reset_timer":
            lines.append(f"{pad}stopwatch.reset()")
        elif k == "stop_all":
            lines.append(f"{pad}robot.stop()")
            lines.append(f"{pad}raise SystemExit")
        elif k == "call_procedure":
            args = ", ".join(_expr_code(arg, program, sensor_vars) for arg in a.args)
            lines.append(f"{pad}{a.name or 'custom'}({args})")
        elif k == "comment":
            lines.append(f"{pad}# {a.text or ''}")
    return lines


def build_pybricks_python(program: RobotProgram) -> str:
    """Generate clean, AST-validated Pybricks MicroPython for the program's hub."""
    hub_spec = HUBS[program.hub]
    if not hub_spec.pybricks_class:
        raise ValueError(f"Hub '{program.hub}' is not supported by Pybricks firmware.")

    is_ev3 = program.hub == "ev3"
    device_mod = "pybricks.ev3devices" if is_ev3 else "pybricks.pupdevices"

    # Discover all sensors declared or referenced
    sensor_imports: set[str] = {"Motor"}
    sensor_inits: list[str] = []
    sensor_vars: dict[tuple[str, str], str] = {}

    for s in program.hardware.sensors:
        cls = _pybricks_sensor_class(s.sensor_type, is_ev3)
        if cls:
            sensor_imports.add(cls)
            vname = _sensor_var(s.port, s.sensor_type)
            sensor_vars[(s.sensor_type, s.port.upper())] = vname
            sensor_inits.append(f"{vname} = {cls}({_pybricks_port(s.port, program.hub)})")

    lines = [
        f'"""{program.name} — Pybricks MicroPython for {hub_spec.name} (generated by lego-brick-mcp)."""',
        "",
        hub_spec.pybricks_import or "",
        f"from {device_mod} import {', '.join(sorted(sensor_imports))}",
        "from pybricks.parameters import Button, Color, Direction, Port, Stop",
        "from pybricks.robotics import DriveBase",
        "from pybricks.tools import StopWatch, wait",
        "",
        f"hub = {hub_spec.pybricks_class}()",
        "stopwatch = StopWatch()",
        "",
        f"left_motor = Motor({_pybricks_port(program.hardware.left_motor, program.hub)}, Direction.COUNTERCLOCKWISE)",
        f"right_motor = Motor({_pybricks_port(program.hardware.right_motor, program.hub)})",
        f"robot = DriveBase(left_motor, right_motor, wheel_diameter={program.hardware.wheel_diameter_mm}, axle_track={program.hardware.axle_track_mm})",
        "drive_speed_mm_s = 200",
    ]

    # Extra motors
    drive_ports = {program.hardware.left_motor.upper(), program.hardware.right_motor.upper()}
    for m in program.hardware.motors:
        if m.port.upper() not in drive_ports:
            dir_arg = ", Direction.COUNTERCLOCKWISE" if m.inverted else ""
            lines.append(f"motor_{m.port.lower()} = Motor({_pybricks_port(m.port, program.hub)}{dir_arg})")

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


def _pybricks_sensor_class(sensor_type: str, is_ev3: bool) -> str | None:
    if is_ev3:
        return {
            "ultrasonic": "UltrasonicSensor",
            "distance": "UltrasonicSensor",
            "color": "ColorSensor",
            "touch": "TouchSensor",
            "force": "TouchSensor",
            "gyro": "GyroSensor",
            "infrared": "InfraredSensor",
        }.get(sensor_type)
    return {
        "ultrasonic": "UltrasonicSensor",
        "distance": "UltrasonicSensor",
        "color": "ColorSensor",
        "touch": "ForceSensor",
        "force": "ForceSensor",
        "infrared": "UltrasonicSensor",
    }.get(sensor_type)
