"""LEGO MINDSTORMS Education EV3 Classroom (.lmsp) builder.

Produces a genuine `.lmsp` archive (`manifest.json`, `icon.svg`, `scratch.sb3`)
using official EV3 Classroom Scratch Word Block opcodes (`ev3events_*`, `ev3motor_*`,
`ev3move_*`, `ev3display_*`, `ev3sound_*`, `ev3sensors_*`, `ev3control_*`).
"""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

from ..catalog import (
    EV3_COLOR_CODES,
    EV3_OUTPUT_PORT_CODES,
    EV3_STATUS_LIGHT_CODES,
)
from ..ir import Action, Expr, RobotProgram, Script
from ..sb3_core import LEGO_ICON_SVG, build_sb3_project_dict, pack_sb3_bytes
from ._block_common import ScratchBaseCompiler, iso_utc_now, lego_project_id


EV3_CLASSROOM_EXTENSIONS = [
    "ev3events",
    "ev3motor",
    "ev3move",
    "ev3display",
    "ev3sound",
    "ev3sensors",
    "ev3control",
]

EV3_BUTTON_CODES = {
    "none": "0",
    "left": "1",
    "center": "2",
    "right": "3",
    "up": "4",
    "down": "5",
}


class EV3ClassroomCompiler(ScratchBaseCompiler):
    """Compile `RobotProgram` IR into EV3 Classroom Scratch Word Blocks."""

    def __init__(self, program: RobotProgram) -> None:
        super().__init__(program, id_prefix="ev3")
        for ext in EV3_CLASSROOM_EXTENSIONS:
            self.use_extension(ext)

    def _out_port(self, port: str | None, default: str = "B") -> str:
        p = (port or default).upper()
        return EV3_OUTPUT_PORT_CODES.get(p, "2")

    def _in_port(self, port: str | None, default: str = "1") -> str:
        p = str(port or default)
        if p in ("1", "2", "3", "4"):
            return p
        # Map A-D fallback if cross-compiled from SPIKE
        return {"A": "1", "B": "2", "C": "3", "D": "4"}.get(p.upper(), default)

    def _unit(self, unit: str) -> str:
        return {
            "rotations": "rotations",
            "degrees": "degrees",
            "seconds": "seconds",
            "cm": "rotations",
            "mm": "degrees",
            "inches": "rotations",
        }.get(unit, "rotations")

    def _motor_dir(self, direction: str) -> str:
        return "counterclockwise" if direction in ("backward", "counterclockwise", "left") else "clockwise"

    def _move_dir(self, direction: str) -> str:
        return "backward" if direction in ("backward", "counterclockwise") else "forward"

    def compile_trigger(self, script: Script, x: int, y: int) -> str:
        t = script.trigger
        if t.kind == "program_start":
            return self.graph.add_block("ev3events_whenProgramStarts", top_level=True, x=x, y=y)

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
            hat = self.graph.add_block(
                "ev3events_whenEV3BrickButtonPressed",
                fields={"EVENT": ["1", None]},
                top_level=True,
                x=x,
                y=y,
            )
            btn_code = EV3_BUTTON_CODES.get(t.button.lower(), "2")
            self.graph.blocks[hat]["inputs"]["BUTTON"] = self.graph.add_shadow_menu(
                "ev3events_menu_button", "button", btn_code, hat
            )
            return hat

        if t.kind == "touch_pressed":
            hat = self.graph.add_block(
                "ev3events_whenEV3TouchSensorPressed",
                fields={"EVENT": ["1", None]},
                top_level=True,
                x=x,
                y=y,
            )
            port = self._in_port(t.port or self.program.hardware.sensor_port("touch", "force", default="1"))
            self.graph.blocks[hat]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3events_menu_inputPort", "inputPort", port, hat
            )
            return hat

        if t.kind == "color_detected":
            hat = self.graph.add_block("ev3events_whenEV3ColorSensorColor", top_level=True, x=x, y=y)
            port = self._in_port(t.port or self.program.hardware.sensor_port("color", default="3"))
            color_code = EV3_COLOR_CODES.get(t.color.lower(), "5")
            self.graph.blocks[hat]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3events_menu_inputPort", "inputPort", port, hat
            )
            self.graph.blocks[hat]["inputs"]["EVENT"] = self.graph.add_shadow_menu(
                "ev3events_menu_colorEvent", "colorEvent", color_code, hat
            )
            return hat

        if t.kind == "distance_less_than":
            hat = self.graph.add_block(
                "ev3events_whenEV3UltrasonicSensorDistance",
                fields={"EVENT": ["4", None], "UNIT": ["cm", None]},
                top_level=True,
                x=x,
                y=y,
            )
            port = self._in_port(t.port or self.program.hardware.sensor_port("ultrasonic", "distance", default="4"))
            self.graph.blocks[hat]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3events_menu_inputPort", "inputPort", port, hat
            )
            self.graph.blocks[hat]["inputs"]["VALUE"] = self.graph.num_input(t.value)
            return hat

        if t.kind == "timer_greater_than":
            hat = self.graph.add_block("ev3events_whenTimer", top_level=True, x=x, y=y)
            self.graph.blocks[hat]["inputs"]["VALUE"] = self.graph.num_input(t.value)
            return hat

        return self.graph.add_block("ev3events_whenProgramStarts", top_level=True, x=x, y=y)

    def compile_lego_action(self, action: Action) -> str | None:
        k = action.kind
        hw = self.program.hardware

        if k == "set_drive_motors":
            bid = self.graph.add_block("ev3move_setMovementPair")
            lp = self._out_port(action.left_port or hw.left_motor, "B")
            rp = self._out_port(action.right_port or hw.right_motor, "C")
            self.graph.blocks[bid]["inputs"]["LEFT_PORT"] = self.graph.add_shadow_menu(
                "ev3move_menu_outputPort", "outputPort", lp, bid
            )
            self.graph.blocks[bid]["inputs"]["RIGHT_PORT"] = self.graph.add_shadow_menu(
                "ev3move_menu_outputPort", "outputPort", rp, bid
            )
            return bid

        if k == "set_drive_speed":
            bid = self.graph.add_block("ev3move_movementSpeed")
            self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(
                action.speed if action.speed is not None else 50, bid, numeric=True
            )
            return bid

        if k == "drive_for":
            bid = self.graph.add_block(
                "ev3move_move",
                fields={"DIRECTION": [self._move_dir(action.direction), None], "UNIT": [self._unit(action.unit), None]},
            )
            val = action.value if action.value is not None else 1
            if action.unit == "cm" and isinstance(val, (int, float)):
                # Convert cm to rotations using configured wheel circumference
                circ_cm = (hw.wheel_diameter_mm * 3.14159265) / 10.0
                val = round(val / circ_cm, 2)
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(val, bid, numeric=True)
            return bid

        if k == "drive_steer":
            has_speed = action.speed is not None
            opcode = "ev3move_steerDistanceAtSpeed" if has_speed else "ev3move_steer"
            bid = self.graph.add_block(opcode, fields={"UNIT": [self._unit(action.unit), None]})
            self.graph.blocks[bid]["inputs"]["STEERING"] = self.compile_value_input(
                action.steering if action.steering is not None else 0, bid, numeric=True
            )
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(
                action.value if action.value is not None else 1, bid, numeric=True
            )
            if has_speed:
                self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(action.speed, bid, numeric=True)
            return bid

        if k == "drive_tank":
            if action.value is not None:
                bid = self.graph.add_block(
                    "ev3move_moveDistanceAtSpeed",
                    fields={"UNIT": [self._unit(action.unit), None]},
                )
                self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(action.value, bid, numeric=True)
            else:
                bid = self.graph.add_block("ev3move_startDualSpeed")
            self.graph.blocks[bid]["inputs"]["LEFT_SPEED"] = self.compile_value_input(
                action.left_speed if action.left_speed is not None else 50, bid, numeric=True
            )
            self.graph.blocks[bid]["inputs"]["RIGHT_SPEED"] = self.compile_value_input(
                action.right_speed if action.right_speed is not None else 50, bid, numeric=True
            )
            return bid

        if k == "start_driving":
            steer_val = action.steering if action.steering is not None else 0
            if action.direction == "backward":
                bid = self.graph.add_block("ev3move_startDualSpeed")
                spd = action.speed if isinstance(action.speed, (int, float)) else 50
                self.graph.blocks[bid]["inputs"]["LEFT_SPEED"] = self.graph.num_input(-abs(spd))
                self.graph.blocks[bid]["inputs"]["RIGHT_SPEED"] = self.graph.num_input(-abs(spd))
                return bid
            if action.speed is not None:
                bid = self.graph.add_block("ev3move_startSteerAtSpeed")
                self.graph.blocks[bid]["inputs"]["STEERING"] = self.compile_value_input(steer_val, bid, numeric=True)
                self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(action.speed, bid, numeric=True)
                return bid
            bid = self.graph.add_block("ev3move_startSteer")
            self.graph.blocks[bid]["inputs"]["STEERING"] = self.compile_value_input(steer_val, bid, numeric=True)
            return bid

        if k == "stop_driving":
            return self.graph.add_block("ev3move_stopMove")

        if k == "turn_degrees":
            # Tank turn in place: steering +100 (right) or -100 (left)
            angle = action.angle if isinstance(action.angle, (int, float)) else 90
            sign = -100 if action.direction in ("left", "counterclockwise") else 100
            # Approximate motor degrees needed for robot spin using axle_track / wheel_diameter
            motor_deg = round(abs(angle) * (hw.axle_track_mm / hw.wheel_diameter_mm), 1)
            bid = self.graph.add_block("ev3move_steer", fields={"UNIT": ["degrees", None]})
            self.graph.blocks[bid]["inputs"]["STEERING"] = self.graph.num_input(sign)
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.graph.num_input(motor_deg)
            return bid

        if k == "motor_run_for":
            port = self._out_port(action.port, "A")
            if action.speed is not None:
                bid = self.graph.add_block("ev3motor_motorTurnForSpeed", fields={"UNIT": [self._unit(action.unit), None]})
                self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(action.speed, bid, numeric=True)
            else:
                bid = self.graph.add_block(
                    "ev3motor_motorTurnFor",
                    fields={"DIRECTION": [self._motor_dir(action.direction), None], "UNIT": [self._unit(action.unit), None]},
                )
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3motor_menu_outputPort", "outputPort", port, bid
            )
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(
                action.value if action.value is not None else 1, bid, numeric=True
            )
            return bid

        if k == "motor_start":
            port = self._out_port(action.port, "A")
            if action.speed is not None:
                bid = self.graph.add_block("ev3motor_motorStartSpeed")
                self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(action.speed, bid, numeric=True)
            else:
                bid = self.graph.add_block("ev3motor_motorStart", fields={"DIRECTION": [self._motor_dir(action.direction), None]})
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3motor_menu_outputPort", "outputPort", port, bid
            )
            return bid

        if k == "motor_stop":
            port = self._out_port(action.port, "A")
            bid = self.graph.add_block("ev3motor_motorStop")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3motor_menu_outputPort", "outputPort", port, bid
            )
            return bid

        if k == "motor_set_speed":
            port = self._out_port(action.port, "A")
            bid = self.graph.add_block("ev3motor_motorSetSpeed")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3motor_menu_outputPort", "outputPort", port, bid
            )
            self.graph.blocks[bid]["inputs"]["SPEED"] = self.compile_value_input(
                action.speed if action.speed is not None else 50, bid, numeric=True
            )
            return bid

        if k == "motor_reset":
            port = self._out_port(action.port, "A")
            bid = self.graph.add_block("ev3motor_motorReset")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3motor_menu_outputPort", "outputPort", port, bid
            )
            return bid

        if k == "display_text":
            bid = self.graph.add_block("ev3display_displayText")
            self.graph.blocks[bid]["inputs"]["TEXT"] = self.compile_value_input(action.text or "", bid, numeric=False)
            self.graph.blocks[bid]["inputs"]["LINE"] = self.graph.num_input(action.line)
            return bid

        if k == "display_image":
            opcode = "ev3display_displayImageForTime" if action.duration is not None else "ev3display_displayImage"
            bid = self.graph.add_block(opcode)
            self.graph.blocks[bid]["inputs"]["IMAGE"] = self.graph.str_input(action.image or "neutral")
            if action.duration is not None:
                self.graph.blocks[bid]["inputs"]["DURATION"] = self.compile_value_input(action.duration, bid, numeric=True)
            return bid

        if k == "display_clear":
            return self.graph.add_block("ev3display_displayClear")

        if k == "set_light":
            code = EV3_STATUS_LIGHT_CODES.get((action.color or "green").lower(), "1")
            return self.graph.add_block("ev3display_setStatusLight", fields={"OPTION": [code, None]})

        if k == "beep":
            note = action.note if action.note is not None else 60
            dur = action.duration if action.duration is not None else 0.5
            bid = self.graph.add_block("ev3sound_beepForTime")
            self.graph.blocks[bid]["inputs"]["NOTE"] = self.graph.num_input(note)
            self.graph.blocks[bid]["inputs"]["DURATION"] = self.compile_value_input(dur, bid, numeric=True)
            return bid

        if k == "play_sound":
            opcode = "ev3sound_playSoundUntilDone" if action.wait_done else "ev3sound_playSound"
            bid = self.graph.add_block(opcode)
            self.graph.blocks[bid]["inputs"]["SOUND"] = self.graph.str_input(action.sound or "Hello")
            return bid

        if k == "stop_sound":
            return self.graph.add_block("ev3sound_stopSound")

        if k == "reset_gyro":
            port = self._in_port(action.port or hw.sensor_port("gyro", default="2"))
            bid = self.graph.add_block("ev3sensors_resetEV3GyroSensorAngle")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3sensors_menu_inputPort", "inputPort", port, bid
            )
            return bid

        if k == "reset_timer":
            return self.graph.add_block("ev3sensors_resetTimer")

        return None

    def compile_sensor_expr(self, expr: Expr, parent_id: str) -> str | None:
        hw = self.program.hardware

        if expr.kind == "timer":
            return self.graph.add_block("ev3sensors_timer", parent=parent_id)

        if expr.kind == "motor_position":
            port = self._out_port(expr.port, hw.left_motor)
            bid = self.graph.add_block("ev3motor_position", parent=parent_id)
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3motor_menu_outputPort", "outputPort", port, bid
            )
            return bid

        if expr.kind == "button_pressed":
            bid = self.graph.add_block("ev3sensors_isEV3BrickButtonPressed", parent=parent_id)
            btn_code = EV3_BUTTON_CODES.get((expr.button or "center").lower(), "2")
            self.graph.blocks[bid]["inputs"]["BUTTON"] = self.graph.add_shadow_menu(
                "ev3sensors_menu_button", "button", btn_code, bid
            )
            return bid

        if expr.kind == "sensor":
            st = expr.sensor_type or "ultrasonic"
            metric = expr.metric
            if st in ("ultrasonic", "distance"):
                port = self._in_port(expr.port or hw.sensor_port("ultrasonic", "distance", default="4"))
                bid = self.graph.add_block(
                    "ev3sensors_getEV3UltrasonicSensorDistance",
                    parent=parent_id,
                    fields={"UNIT": ["cm", None]},
                )
            elif st == "color":
                port = self._in_port(expr.port or hw.sensor_port("color", default="3"))
                if metric == "reflection":
                    op = "ev3sensors_getEV3ColorSensorReflected"
                elif metric == "ambient":
                    op = "ev3sensors_getEV3ColorSensorAmbient"
                else:
                    op = "ev3sensors_getEV3ColorSensorColor"
                bid = self.graph.add_block(op, parent=parent_id)
            elif st in ("touch", "force"):
                port = self._in_port(expr.port or hw.sensor_port("touch", "force", default="1"))
                bid = self.graph.add_block("ev3sensors_isEV3TouchSensorPressed", parent=parent_id)
            elif st == "gyro":
                port = self._in_port(expr.port or hw.sensor_port("gyro", default="2"))
                op = "ev3sensors_getEV3GyroSensorRate" if metric == "rate" else "ev3sensors_getEV3GyroSensorAngle"
                bid = self.graph.add_block(op, parent=parent_id)
            elif st == "infrared":
                port = self._in_port(expr.port or hw.sensor_port("infrared", default="4"))
                bid = self.graph.add_block("ev3sensors_getEV3InfraredSensorProximity", parent=parent_id)
            else:
                port = self._in_port(expr.port or "1")
                bid = self.graph.add_block("ev3sensors_getEV3UltrasonicSensorDistance", parent=parent_id, fields={"UNIT": ["cm", None]})

            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3sensors_menu_inputPort", "inputPort", port, bid
            )
            return bid

        return None


def build_ev3_classroom_lmsp(program: RobotProgram) -> bytes:
    """Build a complete LEGO MINDSTORMS EV3 Classroom `.lmsp` archive."""
    compiler = EV3ClassroomCompiler(program)
    graph = compiler.compile_all()
    project_json, assets = build_sb3_project_dict(
        sprite_name=program.name,
        sprite_graph=graph,
        extensions=compiler.extensions,
        agent="lego-brick-mcp/ev3-classroom",
    )
    sb3_bytes = pack_sb3_bytes(project_json, assets)

    now = iso_utc_now()
    manifest: dict[str, Any] = {
        "type": "word-blocks",
        "appType": "ev3",
        "autoDelete": False,
        "created": now,
        "id": lego_project_id(),
        "lastsaved": now,
        "size": len(sb3_bytes),
        "name": program.name,
        "slotIndex": program.slot_index,
        "workspaceX": 0,
        "workspaceY": 0,
        "zoomLevel": 0.7,
        "hardware": {
            "ev3": {
                "name": "EV3",
                "type": "ev3",
                "connection": "usb",
            }
        },
        "state": {"canvasDrawerOpen": False},
        "extraFiles": [],
        "extensions": compiler.extensions,
    }

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("icon.svg", LEGO_ICON_SVG)
        zf.writestr("scratch.sb3", sb3_bytes)
    return buf.getvalue()
