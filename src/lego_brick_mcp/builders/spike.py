"""LEGO Education SPIKE Prime / Essential / MINDSTORMS Robot Inventor (.llsp3) builder.

Supports both:
1. SPIKE App 3 Word Blocks `.llsp3` (`manifest.json`, `icon.svg`, `scratch.sb3` with
   authentic `flipperevents_*`, `flippermotor_*`, `flippermove_*`, `flipperlight_*`,
   `flippersound_*`, `flippersensors_*` opcodes).
2. SPIKE App 3 Official Async Python (`.py` standalone and `.llsp3` with `type="python"`
   and `projectbody.json`).
"""

from __future__ import annotations

import ast
import io
import json
import zipfile
from typing import Any

from ..catalog import SPIKE_COLOR_CODES
from ..ir import Action, Expr, RobotProgram, Script
from ..sb3_core import LEGO_ICON_SVG, build_sb3_project_dict, pack_sb3_bytes
from ._block_common import ScratchBaseCompiler, iso_utc_now, lego_project_id


SPIKE_EXTENSIONS = [
    "flipperevents",
    "flippermotor",
    "flippermoremotor",
    "flippermove",
    "flippermoremove",
    "flipperlight",
    "flippersound",
    "flippersensors",
    "flippermoresensors",
    "flipperoperator",
]


class SpikeWordBlocksCompiler(ScratchBaseCompiler):
    """Compile `RobotProgram` IR into SPIKE App 3 Word Blocks."""

    def __init__(self, program: RobotProgram) -> None:
        super().__init__(program, id_prefix="spk")
        for ext in SPIKE_EXTENSIONS:
            self.use_extension(ext)

    def _port(self, port: str | None, default: str = "A") -> str:
        p = str(port or default).upper()
        # Cross-compile EV3 sensor ports 1-4 -> SPIKE ports C-F
        mapped = {"1": "C", "2": "D", "3": "E", "4": "F"}.get(p, p)
        return mapped if mapped in ("A", "B", "C", "D", "E", "F") else default

    def _unit(self, unit: str) -> str:
        return {
            "rotations": "rotations",
            "degrees": "degrees",
            "seconds": "seconds",
            "cm": "cm",
            "inches": "inches",
            "mm": "cm",
        }.get(unit, "rotations")

    def _motor_dir(self, direction: str) -> str:
        return "counterclockwise" if direction in ("backward", "counterclockwise", "left") else "clockwise"

    def _move_dir(self, direction: str) -> str:
        return "back" if direction in ("backward", "counterclockwise") else "forward"

    def compile_trigger(self, script: Script, x: int, y: int) -> str:
        t = script.trigger
        if t.kind == "program_start":
            return self.graph.add_block("flipperevents_whenProgramStarts", top_level=True, x=x, y=y)

        if t.kind == "broadcast":
            msg = t.message or "message1"
            bid = self.graph.ensure_broadcast(msg)
            return self.graph.add_block(
                "event_whenbroadcastreceived",
                fields={"BROADCAST_OPTION": [msg, bid]},
                top_level=True,
                x=x,
                y=y,
            )

        if t.kind == "button_pressed":
            btn = "left" if t.button.lower() == "left" else "right"
            return self.graph.add_block(
                "flipperevents_whenButton",
                fields={"BUTTON": [btn, None], "EVENT": ["pressed", None]},
                top_level=True,
                x=x,
                y=y,
            )

        if t.kind == "touch_pressed":
            hat = self.graph.add_block(
                "flipperevents_whenPressed",
                fields={"OPTION": ["pressed", None]},
                top_level=True,
                x=x,
                y=y,
            )
            port = self._port(t.port or self.program.hardware.sensor_port("force", "touch", default="C"))
            self.graph.blocks[hat]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippersensors_force-sensor-selector", "field_flippersensors_force-sensor-selector", port, hat
            )
            return hat

        if t.kind == "color_detected":
            color_code = SPIKE_COLOR_CODES.get(t.color.lower(), "9")
            hat = self.graph.add_block(
                "flipperevents_whenColor",
                fields={"OPTION": [color_code, None]},
                top_level=True,
                x=x,
                y=y,
            )
            port = self._port(t.port or self.program.hardware.sensor_port("color", default="D"))
            self.graph.blocks[hat]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippersensors_color-sensor-selector", "field_flippersensors_color-sensor-selector", port, hat
            )
            return hat

        if t.kind == "distance_less_than":
            hat = self.graph.add_block(
                "flipperevents_whenDistance",
                fields={"COMPARATOR": ["closer", None], "UNIT": ["cm", None]},
                top_level=True,
                x=x,
                y=y,
            )
            port = self._port(t.port or self.program.hardware.sensor_port("ultrasonic", "distance", default="C"))
            self.graph.blocks[hat]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippersensors_distance-sensor-selector", "field_flippersensors_distance-sensor-selector", port, hat
            )
            self.graph.blocks[hat]["inputs"]["VALUE"] = self.graph.num_input(t.value)
            return hat

        if t.kind == "tilted":
            hat = self.graph.add_block("flipperevents_whenTilted", top_level=True, x=x, y=y)
            self.graph.blocks[hat]["inputs"]["VALUE"] = self.graph.add_shadow_menu(
                "flippersensors_custom-tilted", "field_flippersensors_custom-tilted", t.direction or "any", hat
            )
            return hat

        if t.kind == "timer_greater_than":
            hat = self.graph.add_block("flipperevents_whenTimer", top_level=True, x=x, y=y)
            self.graph.blocks[hat]["inputs"]["VALUE"] = self.graph.num_input(t.value)
            return hat

        return self.graph.add_block("flipperevents_whenProgramStarts", top_level=True, x=x, y=y)

    def compile_lego_action(self, action: Action) -> str | None:
        k = action.kind
        hw = self.program.hardware

        if k == "set_drive_motors":
            lp = self._port(action.left_port or hw.left_motor, "A")
            rp = self._port(action.right_port or hw.right_motor, "B")
            bid = self.graph.add_block("flippermove_setMovementPair")
            self.graph.blocks[bid]["inputs"]["PAIR"] = self.graph.add_shadow_menu(
                "flippermove_movement-port-selector", "field_flippermove_movement-port-selector", f"{lp}{rp}", bid
            )
            return bid

        if k == "set_drive_speed":
            bid = self.graph.add_block("flippermove_movementSpeed")
            self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(
                action.speed if action.speed is not None else 50, bid, numeric=True
            )
            return bid

        if k == "drive_for":
            unit = self._unit(action.unit)
            val = action.value if action.value is not None else 1
            if action.unit == "mm" and isinstance(val, (int, float)):
                val = round(val / 10.0, 2)
            bid = self.graph.add_block("flippermove_move", fields={"UNIT": [unit, None]})
            self.graph.blocks[bid]["inputs"]["DIRECTION"] = self.graph.add_shadow_menu(
                "flippermove_custom-icon-direction", "field_flippermove_custom-icon-direction", self._move_dir(action.direction), bid
            )
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(val, bid, numeric=True)
            return bid

        if k == "drive_steer":
            unit = self._unit(action.unit)
            has_speed = action.speed is not None
            opcode = "flippermoremove_steerDistanceAtSpeed" if has_speed else "flippermove_steer"
            bid = self.graph.add_block(opcode, fields={"UNIT": [unit, None]})
            self.graph.blocks[bid]["inputs"]["STEERING"] = self.compile_value_input(
                action.steering if action.steering is not None else 0, bid, numeric=True
            )
            dist_key = "DISTANCE" if has_speed else "VALUE"
            self.graph.blocks[bid]["inputs"][dist_key] = self.compile_value_input(
                action.value if action.value is not None else 1, bid, numeric=True
            )
            if has_speed:
                self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(action.speed, bid, numeric=True)
            return bid

        if k == "drive_tank":
            if action.value is not None:
                bid = self.graph.add_block(
                    "flippermoremove_moveDistanceAtSpeed",
                    fields={"UNIT": [self._unit(action.unit), None]},
                )
                self.graph.blocks[bid]["inputs"]["DISTANCE"] = self.compile_value_input(action.value, bid, numeric=True)
            else:
                bid = self.graph.add_block("flippermoremove_startDualSpeed")
            self.graph.blocks[bid]["inputs"]["LEFT"] = self.compile_value_input(
                action.left_speed if action.left_speed is not None else 50, bid, numeric=True
            )
            self.graph.blocks[bid]["inputs"]["RIGHT"] = self.compile_value_input(
                action.right_speed if action.right_speed is not None else 50, bid, numeric=True
            )
            return bid

        if k == "start_driving":
            if action.steering is not None:
                bid = self.graph.add_block("flippermove_startSteer")
                self.graph.blocks[bid]["inputs"]["STEERING"] = self.compile_value_input(action.steering, bid, numeric=True)
                return bid
            bid = self.graph.add_block("flippermove_startMove")
            self.graph.blocks[bid]["inputs"]["DIRECTION"] = self.graph.add_shadow_menu(
                "flippermove_custom-icon-direction", "field_flippermove_custom-icon-direction", self._move_dir(action.direction), bid
            )
            return bid

        if k == "stop_driving":
            return self.graph.add_block("flippermove_stopMove")

        if k == "turn_degrees":
            angle = action.angle if isinstance(action.angle, (int, float)) else 90
            sign = -100 if action.direction in ("left", "counterclockwise") else 100
            motor_deg = round(abs(angle) * (hw.axle_track_mm / hw.wheel_diameter_mm), 1)
            bid = self.graph.add_block("flippermove_steer", fields={"UNIT": ["degrees", None]})
            self.graph.blocks[bid]["inputs"]["STEERING"] = self.graph.num_input(sign)
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.graph.num_input(motor_deg)
            return bid

        if k == "motor_run_for":
            port = self._port(action.port, "A")
            unit = self._unit(action.unit)
            if action.speed is not None:
                bid = self.graph.add_block("flippermoremotor_motorTurnForSpeed", fields={"UNIT": [unit, None]})
                self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                    "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
                )
                self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(
                    action.value if action.value is not None else 1, bid, numeric=True
                )
                spd_val = action.speed
                if isinstance(spd_val, (int, float)) and action.direction in ("backward", "counterclockwise", "left"):
                    spd_val = -abs(spd_val)
                self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(spd_val, bid, numeric=True)
                return bid
            bid = self.graph.add_block("flippermotor_motorTurnForDirection", fields={"UNIT": [unit, None]})
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
            )
            self.graph.blocks[bid]["inputs"]["DIRECTION"] = self.graph.add_shadow_menu(
                "flippermotor_custom-icon-direction", "field_flippermotor_custom-icon-direction", self._motor_dir(action.direction), bid
            )
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(
                action.value if action.value is not None else 1, bid, numeric=True
            )
            return bid

        if k == "motor_start":
            port = self._port(action.port, "A")
            if action.speed is not None:
                bid = self.graph.add_block("flippermoremotor_motorStartSpeed")
                self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                    "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
                )
                spd_val = action.speed
                if isinstance(spd_val, (int, float)) and action.direction in ("backward", "counterclockwise", "left"):
                    spd_val = -abs(spd_val)
                self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(spd_val, bid, numeric=True)
                return bid
            bid = self.graph.add_block("flippermotor_motorStartDirection")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
            )
            self.graph.blocks[bid]["inputs"]["DIRECTION"] = self.graph.add_shadow_menu(
                "flippermotor_custom-icon-direction", "field_flippermotor_custom-icon-direction", self._motor_dir(action.direction), bid
            )
            return bid

        if k == "motor_stop":
            port = self._port(action.port, "A")
            bid = self.graph.add_block("flippermotor_motorStop")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
            )
            return bid

        if k == "motor_set_speed":
            port = self._port(action.port, "A")
            bid = self.graph.add_block("flippermotor_motorSetSpeed")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
            )
            self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(
                action.speed if action.speed is not None else 50, bid, numeric=True
            )
            return bid

        if k == "motor_reset":
            port = self._port(action.port, "A")
            bid = self.graph.add_block("flippermoremotor_motorSetDegreeCounted")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
            )
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.graph.num_input(0)
            return bid

        if k == "display_text":
            bid = self.graph.add_block("flipperlight_lightDisplayText")
            self.graph.blocks[bid]["inputs"]["TEXT"] = self.compile_value_input(action.text or "", bid, numeric=False)
            return bid

        if k == "display_image":
            opcode = "flipperlight_lightDisplayImageOnForTime" if action.duration is not None else "flipperlight_lightDisplayImageOn"
            bid = self.graph.add_block(opcode)
            matrix_str = action.image if (action.image and len(action.image) == 25 and action.image.isdigit()) else "0909009090000009000909990"
            self.graph.blocks[bid]["inputs"]["MATRIX"] = self.graph.add_shadow_menu(
                "flipperlight_matrix-5x5-brightness-image", "field_flipperlight_matrix-5x5-brightness-image", matrix_str, bid
            )
            if action.duration is not None:
                self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(action.duration, bid, numeric=True)
            return bid

        if k == "display_clear":
            return self.graph.add_block("flipperlight_lightDisplayOff")

        if k == "set_light":
            code = SPIKE_COLOR_CODES.get((action.color or "green").lower(), "6")
            bid = self.graph.add_block("flipperlight_centerButtonLight")
            self.graph.blocks[bid]["inputs"]["COLOR"] = self.graph.add_shadow_menu(
                "flipperlight_color-selector-vertical", "field_flipperlight_color-selector-vertical", code, bid
            )
            return bid

        if k == "beep":
            note = int(action.note) if action.note is not None else 60
            dur = action.duration if action.duration is not None else 0.5
            bid = self.graph.add_block("flippersound_beepForTime")
            self.graph.blocks[bid]["inputs"]["NOTE"] = self.graph.add_shadow_menu(
                "flippersound_custom-piano", "field_flippersound_custom-piano", str(note), bid
            )
            self.graph.blocks[bid]["inputs"]["DURATION"] = self.compile_value_input(dur, bid, numeric=True)
            return bid

        if k == "play_sound":
            opcode = "flippersound_playSoundUntilDone" if action.wait_done else "flippersound_playSound"
            bid = self.graph.add_block(opcode)
            self.graph.blocks[bid]["inputs"]["SOUND"] = self.graph.str_input(action.sound or "Cat Meow 1")
            return bid

        if k == "stop_sound":
            return self.graph.add_block("flippersound_stopSound")

        if k == "reset_gyro":
            return self.graph.add_block("flippersensors_resetYaw")

        if k == "reset_timer":
            return self.graph.add_block("flippersensors_resetTimer")

        return None

    def compile_sensor_expr(self, expr: Expr, parent_id: str) -> str | None:
        hw = self.program.hardware

        if expr.kind == "timer":
            return self.graph.add_block("flippersensors_timer", parent=parent_id)

        if expr.kind == "motor_position":
            port = self._port(expr.port, hw.left_motor)
            bid = self.graph.add_block("flippermoremotor_position", parent=parent_id)
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "flippermotor_single-motor-selector", "field_flippermotor_single-motor-selector", port, bid
            )
            return bid

        if expr.kind == "button_pressed":
            btn = "left" if (expr.button or "left").lower() == "left" else "right"
            return self.graph.add_block(
                "flippersensors_buttonIsPressed",
                parent=parent_id,
                fields={"BUTTON": [btn, None], "EVENT": ["pressed", None]},
            )

        if expr.kind == "sensor":
            st = expr.sensor_type or "distance"
            metric = expr.metric
            if st in ("ultrasonic", "distance"):
                port = self._port(expr.port or hw.sensor_port("ultrasonic", "distance", default="C"))
                bid = self.graph.add_block("flippersensors_distance", parent=parent_id, fields={"UNIT": ["cm", None]})
                self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                    "flippersensors_distance-sensor-selector", "field_flippersensors_distance-sensor-selector", port, bid
                )
                return bid
            if st == "color":
                port = self._port(expr.port or hw.sensor_port("color", default="D"))
                op = "flippersensors_reflectivity" if metric == "reflection" else "flippersensors_color"
                bid = self.graph.add_block(op, parent=parent_id)
                self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                    "flippersensors_color-sensor-selector", "field_flippersensors_color-sensor-selector", port, bid
                )
                return bid
            if st in ("touch", "force"):
                port = self._port(expr.port or hw.sensor_port("force", "touch", default="E"))
                if metric == "force_n":
                    bid = self.graph.add_block("flippersensors_force", parent=parent_id, fields={"UNIT": ["newton", None]})
                else:
                    bid = self.graph.add_block("flippersensors_isPressed", parent=parent_id, fields={"OPTION": ["pressed", None]})
                self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                    "flippersensors_force-sensor-selector", "field_flippersensors_force-sensor-selector", port, bid
                )
                return bid
            if st == "gyro":
                bid = self.graph.add_block("flippersensors_orientationAxis", parent=parent_id)
                self.graph.blocks[bid]["inputs"]["AXIS"] = self.graph.add_shadow_menu(
                    "flippersensors_custom-icon-orientation", "field_flippersensors_custom-icon-orientation", "yaw", bid
                )
                return bid
        return None


def _spike_manifest(program: RobotProgram, proj_type: str, size: int, extensions: list[str] | None = None) -> dict[str, Any]:
    now = iso_utc_now()
    hw_type = "essential" if program.hub == "spike_essential" else "flipper"
    app_type = "mindstorms" if program.hub == "robot_inventor" else "spike"
    return {
        "type": proj_type,
        "appType": app_type,
        "autoDelete": False,
        "created": now,
        "id": lego_project_id(),
        "lastsaved": now,
        "size": size,
        "name": program.name,
        "slotIndex": program.slot_index,
        "workspaceX": 120,
        "workspaceY": 120,
        "zoomLevel": 0.6,
        "hardware": {},
        "state": {
            "playMode": "download",
            "canvasDrawerOpen": False,
        },
        "extraFiles": [],
        "lastConnectedHubType": hw_type,
        "extensions": extensions or [],
    }


def build_spike_llsp3(program: RobotProgram) -> bytes:
    """Build a SPIKE App 3 / Robot Inventor Word Blocks `.llsp3` archive."""
    compiler = SpikeWordBlocksCompiler(program)
    graph = compiler.compile_all()
    project_json, assets = build_sb3_project_dict(
        sprite_name="Sprite1",
        sprite_graph=graph,
        extensions=compiler.extensions,
        vm_version="1.2.58",
        agent="",
        vars_on_sprite=True,
    )
    sb3_bytes = pack_sb3_bytes(project_json, assets)
    manifest = _spike_manifest(program, "word-blocks", len(sb3_bytes), compiler.extensions)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("icon.svg", LEGO_ICON_SVG)
        zf.writestr("monitors.json", "[]")
        zf.writestr("scratch.sb3", sb3_bytes)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# SPIKE App 3 Official Async Python generator (`runloop`, `hub`, `motor_pair`)
# ---------------------------------------------------------------------------

def _spike_py_port(port: str | None, default: str = "A") -> str:
    p = str(port or default).upper()
    mapped = {"1": "C", "2": "D", "3": "E", "4": "F"}.get(p, p)
    return mapped if mapped in ("A", "B", "C", "D", "E", "F") else default


def _spike_py_expr(expr: Expr | Any, hw: Any) -> str:
    if not isinstance(expr, Expr):
        return repr(expr)
    if expr.kind == "literal":
        return repr(expr.value)
    if expr.kind == "var":
        return str(expr.name or "x")
    if expr.kind == "timer":
        return "(time.ticks_ms() / 1000)"
    if expr.kind == "motor_position":
        p = _spike_py_port(expr.port, hw.left_motor)
        return f"motor.relative_position(port.{p})"
    if expr.kind == "button_pressed":
        btn = "LEFT" if (expr.button or "left").lower() == "left" else "RIGHT"
        return f"button.pressed(button.{btn}) > 0"
    if expr.kind == "not" and expr.operand:
        return f"(not ({_spike_py_expr(expr.operand, hw)}))"
    if expr.kind == "abs" and expr.operand:
        return f"abs({_spike_py_expr(expr.operand, hw)})"
    if expr.kind == "binary" and expr.op:
        op = "%" if expr.op == "mod" else expr.op
        return f"({_spike_py_expr(expr.left, hw)} {op} {_spike_py_expr(expr.right, hw)})"
    if expr.kind == "sensor":
        st = expr.sensor_type or "distance"
        if st in ("ultrasonic", "distance"):
            p = _spike_py_port(expr.port or hw.sensor_port("ultrasonic", "distance", default="C"))
            return f"(distance_sensor.distance(port.{p}) / 10)"
        if st == "color":
            p = _spike_py_port(expr.port or hw.sensor_port("color", default="D"))
            if expr.metric == "reflection":
                return f"color_sensor.reflection(port.{p})"
            return f"color_sensor.color(port.{p})"
        if st in ("touch", "force"):
            p = _spike_py_port(expr.port or hw.sensor_port("force", "touch", default="E"))
            if expr.metric == "force_n":
                return f"(force_sensor.force(port.{p}) / 10)"
            return f"force_sensor.pressed(port.{p})"
        if st == "gyro":
            return "(motion_sensor.tilt_angles()[0] / 10)"
    return "0"


def _emit_spike_actions(actions: list[Action], hw: Any, indent: int = 1) -> list[str]:
    pad = "    " * indent
    lines: list[str] = []
    if not actions:
        return [f"{pad}pass"]

    for a in actions:
        k = a.kind
        if k == "set_drive_motors":
            lp = _spike_py_port(a.left_port or hw.left_motor, "A")
            rp = _spike_py_port(a.right_port or hw.right_motor, "B")
            lines.append(f"{pad}motor_pair.pair(motor_pair.PAIR_1, port.{lp}, port.{rp})")
        elif k == "set_drive_speed":
            spd = _spike_py_expr(a.speed if a.speed is not None else 50, hw)
            lines.append(f"{pad}drive_velocity = int(({spd}) * 7.2)  # deg/s")
        elif k == "drive_for":
            val = a.value if a.value is not None else 1
            sign = "-" if a.direction == "backward" else ""
            if a.unit == "seconds":
                ms = int(float(val) * 1000) if isinstance(val, (int, float)) else f"int(({_spike_py_expr(val, hw)}) * 1000)"
                lines.append(f"{pad}await motor_pair.move_for_time(motor_pair.PAIR_1, {ms}, 0, velocity={sign}drive_velocity)")
            else:
                if a.unit == "rotations" and isinstance(val, (int, float)):
                    deg = int(round(val * 360))
                elif a.unit == "cm" and isinstance(val, (int, float)):
                    deg = int(round((val * 10.0 / (hw.wheel_diameter_mm * 3.14159265)) * 360))
                else:
                    deg = int(round(val)) if isinstance(val, (int, float)) else _spike_py_expr(val, hw)
                lines.append(f"{pad}await motor_pair.move_for_degrees(motor_pair.PAIR_1, {deg}, 0, velocity={sign}drive_velocity)")
        elif k == "drive_steer":
            steer = _spike_py_expr(a.steering if a.steering is not None else 0, hw)
            val = a.value if a.value is not None else 1
            deg = int(round(val * 360)) if (a.unit == "rotations" and isinstance(val, (int, float))) else _spike_py_expr(val, hw)
            lines.append(f"{pad}await motor_pair.move_for_degrees(motor_pair.PAIR_1, {deg}, {steer}, velocity=drive_velocity)")
        elif k == "drive_tank":
            ls = _spike_py_expr(a.left_speed if a.left_speed is not None else 50, hw)
            rs = _spike_py_expr(a.right_speed if a.right_speed is not None else 50, hw)
            if a.value is not None:
                deg = int(round(a.value * 360)) if (a.unit == "rotations" and isinstance(a.value, (int, float))) else _spike_py_expr(a.value, hw)
                lines.append(f"{pad}await motor_pair.move_tank_for_degrees(motor_pair.PAIR_1, {deg}, int(({ls}) * 7.2), int(({rs}) * 7.2))")
            else:
                lines.append(f"{pad}motor_pair.move_tank(motor_pair.PAIR_1, int(({ls}) * 7.2), int(({rs}) * 7.2))")
        elif k == "start_driving":
            steer = _spike_py_expr(a.steering if a.steering is not None else 0, hw)
            sign = "-" if a.direction == "backward" else ""
            lines.append(f"{pad}motor_pair.move(motor_pair.PAIR_1, {steer}, velocity={sign}drive_velocity)")
        elif k == "stop_driving":
            lines.append(f"{pad}motor_pair.stop(motor_pair.PAIR_1)")
        elif k == "turn_degrees":
            angle = a.angle if isinstance(a.angle, (int, float)) else 90
            steer = -100 if a.direction in ("left", "counterclockwise") else 100
            motor_deg = int(round(abs(angle) * (hw.axle_track_mm / hw.wheel_diameter_mm)))
            lines.append(f"{pad}await motor_pair.move_for_degrees(motor_pair.PAIR_1, {motor_deg}, {steer}, velocity=drive_velocity)")
        elif k == "motor_run_for":
            p = _spike_py_port(a.port, "A")
            val = a.value if a.value is not None else 1
            spd = _spike_py_expr(a.speed if a.speed is not None else 50, hw)
            sign = "-" if a.direction in ("backward", "counterclockwise") else ""
            deg = int(round(val * 360)) if (a.unit == "rotations" and isinstance(val, (int, float))) else _spike_py_expr(val, hw)
            lines.append(f"{pad}await motor.run_for_degrees(port.{p}, {deg}, {sign}int(({spd}) * 7.2))")
        elif k == "motor_start":
            p = _spike_py_port(a.port, "A")
            spd = _spike_py_expr(a.speed if a.speed is not None else 50, hw)
            sign = "-" if a.direction in ("backward", "counterclockwise") else ""
            lines.append(f"{pad}motor.run(port.{p}, {sign}int(({spd}) * 7.2))")
        elif k == "motor_stop":
            p = _spike_py_port(a.port, "A")
            lines.append(f"{pad}motor.stop(port.{p})")
        elif k == "motor_reset":
            p = _spike_py_port(a.port, "A")
            lines.append(f"{pad}motor.reset_relative_position(port.{p}, 0)")
        elif k == "display_text":
            lines.append(f"{pad}await light_matrix.write({repr(a.text or '')})")
        elif k == "display_image":
            lines.append(f"{pad}light_matrix.show_image(light_matrix.IMAGE_HAPPY)")
        elif k == "display_clear":
            lines.append(f"{pad}light_matrix.clear()")
        elif k == "set_light":
            cname = (a.color or "green").upper()
            lines.append(f"{pad}light.color(light.POWER, getattr(color, {repr(cname)}, color.GREEN))")
        elif k == "beep":
            note = int(a.note) if a.note is not None else 60
            freq = int(round(440.0 * (2.0 ** ((note - 69) / 12.0)))) if note <= 127 else int(note)
            ms = int(round(float(a.duration or 0.5) * 1000))
            lines.append(f"{pad}await sound.beep({freq}, {ms}, 100)")
        elif k == "stop_sound":
            lines.append(f"{pad}sound.stop()")
        elif k == "wait":
            ms = int(round(float(a.duration or a.value or 1) * 1000))
            lines.append(f"{pad}await runloop.sleep_ms({ms})")
        elif k == "wait_until":
            cond = _spike_py_expr(a.condition, hw) if a.condition else "True"
            lines.append(f"{pad}await runloop.until(lambda: {cond})")
        elif k == "repeat":
            n = _spike_py_expr(a.times if a.times is not None else 4, hw)
            lines.append(f"{pad}for _ in range(int({n})):")
            lines.extend(_emit_spike_actions(a.body, hw, indent + 1))
        elif k == "forever":
            lines.append(f"{pad}while True:")
            lines.extend(_emit_spike_actions(a.body, hw, indent + 1))
            lines.append(f"{pad}    await runloop.sleep_ms(10)")
        elif k == "repeat_until":
            cond = _spike_py_expr(a.condition, hw) if a.condition else "True"
            lines.append(f"{pad}while not ({cond}):")
            lines.extend(_emit_spike_actions(a.body, hw, indent + 1))
            lines.append(f"{pad}    await runloop.sleep_ms(10)")
        elif k == "if_else":
            cond = _spike_py_expr(a.condition, hw) if a.condition else "True"
            lines.append(f"{pad}if {cond}:")
            lines.extend(_emit_spike_actions(a.body, hw, indent + 1))
            if a.else_body:
                lines.append(f"{pad}else:")
                lines.extend(_emit_spike_actions(a.else_body, hw, indent + 1))
        elif k == "set_var":
            lines.append(f"{pad}{a.name or 'x'} = {_spike_py_expr(a.value, hw)}")
        elif k == "change_var":
            lines.append(f"{pad}{a.name or 'x'} += {_spike_py_expr(a.value, hw)}")
        elif k == "reset_gyro":
            lines.append(f"{pad}motion_sensor.reset_yaw(0)")
        elif k == "stop_all":
            lines.append(f"{pad}motor_pair.stop(motor_pair.PAIR_1)")
            lines.append(f"{pad}return")
        elif k == "call_procedure":
            args = ", ".join(_spike_py_expr(arg, hw) for arg in a.args)
            lines.append(f"{pad}await {a.name or 'custom'}({args})")
        elif k == "comment":
            lines.append(f"{pad}# {a.text or ''}")
    return lines


def build_spike_python_code(program: RobotProgram) -> str:
    """Generate official LEGO SPIKE App 3 async Python (`runloop`) source code."""
    hw = program.hardware
    lp = _spike_py_port(hw.left_motor, "A")
    rp = _spike_py_port(hw.right_motor, "B")

    lines = [
        f'"""{program.name} — LEGO SPIKE App 3 Python (generated by lego-brick-mcp)."""',
        "",
        "import time",
        "import color",
        "import color_sensor",
        "import distance_sensor",
        "import force_sensor",
        "import motor",
        "import motor_pair",
        "import runloop",
        "from hub import button, light, light_matrix, motion_sensor, port, sound",
        "",
        "drive_velocity = 360",
    ]

    for vname, vval in program.variables.items():
        lines.append(f"{vname} = {repr(vval)}")
    for lname, lval in program.lists.items():
        lines.append(f"{lname} = {repr(lval)}")
    lines.append("")

    for proc in program.procedures:
        params = ", ".join(proc.params)
        lines.append(f"async def {proc.name}({params}):")
        lines.extend(_emit_spike_actions(proc.actions, hw, indent=1))
        lines.append("")

    task_names: list[str] = []
    for idx, script in enumerate(program.scripts or [Script()]):
        fn_name = f"task_{idx + 1}"
        task_names.append(fn_name)
        lines.append(f"async def {fn_name}():")
        lines.append("    global drive_velocity")
        if program.variables:
            lines.append("    global " + ", ".join(program.variables.keys()))
        if idx == 0:
            lines.append(f"    motor_pair.pair(motor_pair.PAIR_1, port.{lp}, port.{rp})")
        lines.extend(_emit_spike_actions(script.actions, hw, indent=1))
        lines.append("")

    calls = ", ".join(f"{t}()" for t in task_names)
    lines.append(f"runloop.run({calls})")
    code = "\n".join(lines) + "\n"
    ast.parse(code)
    return code


def build_spike_llsp3_python(program: RobotProgram, python_code: str | None = None) -> bytes:
    """Package SPIKE App 3 Python code into an official `.llsp3` Python project archive."""
    code = python_code if python_code is not None else build_spike_python_code(program)
    ast.parse(code)
    body_bytes = json.dumps({"main": code}, indent=2).encode("utf-8")
    manifest = _spike_manifest(program, "python", len(body_bytes))

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("icon.svg", LEGO_ICON_SVG)
        zf.writestr("projectbody.json", body_bytes)
    return buf.getvalue()
