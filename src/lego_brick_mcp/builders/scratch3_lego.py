"""MIT Scratch 3.0 (.sb3) builder for built-in LEGO extensions: ev3, boost, and wedo2."""

from __future__ import annotations

from typing import Literal

from ..ir import Action, Expr, RobotProgram, Script
from ..sb3_core import build_sb3_project_dict, pack_sb3_bytes
from ._block_common import ScratchBaseCompiler


ScratchLegoExt = Literal["ev3", "boost", "wedo2"]

COLOR_TO_HUE = {
    "red": 0,
    "orange": 10,
    "yellow": 18,
    "green": 35,
    "cyan": 50,
    "blue": 65,
    "purple": 80,
    "magenta": 90,
    "white": 0,
}


class Scratch3LegoCompiler(ScratchBaseCompiler):
    """Compile `RobotProgram` IR to MIT Scratch 3.0 `.sb3` with `ev3`, `boost`, or `wedo2` extension."""

    def __init__(self, program: RobotProgram, extension: ScratchLegoExt = "ev3") -> None:
        super().__init__(program, id_prefix=f"s3_{extension}")
        self.extension: ScratchLegoExt = extension
        self.use_extension(extension)

    def _ev3_motor_port(self, port: str | None, default: str = "A") -> str:
        # scratch3_ev3 MOTOR_PORTS menu values: "0"=A, "1"=B, "2"=C, "3"=D
        p = (port or default).upper()
        return {"A": "0", "B": "1", "C": "2", "D": "3"}.get(p, "0")

    def _ev3_sensor_port(self, port: str | None, default: str = "1") -> str:
        # scratch3_ev3 SENSOR_PORTS menu values: "0"=1, "1"=2, "2"=3, "3"=4
        p = str(port or default).upper()
        return {"1": "0", "2": "1", "3": "2", "4": "3", "A": "0", "B": "1", "C": "2", "D": "3"}.get(p, "0")

    def _boost_motor_id(self, port: str | None, default: str = "A") -> str:
        p = (port or default).upper()
        return p if p in ("A", "B", "C", "D", "AB") else default

    def _wedo2_motor_id(self, port: str | None, default: str = "motor") -> str:
        p = (port or default).upper()
        if p == "A":
            return "motor A"
        if p == "B":
            return "motor B"
        return "all motors"

    def compile_trigger(self, script: Script, x: int, y: int) -> str:
        t = script.trigger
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

        if self.extension == "ev3":
            if t.kind in ("button_pressed", "touch_pressed"):
                hat = self.graph.add_block("ev3_whenButtonPressed", top_level=True, x=x, y=y)
                port = self._ev3_sensor_port(t.port or self.program.hardware.sensor_port("touch", default="1"))
                self.graph.blocks[hat]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                    "ev3_menu_sensorPorts", "sensorPorts", port, hat
                )
                return hat
            if t.kind == "distance_less_than":
                hat = self.graph.add_block("ev3_whenDistanceLessThan", top_level=True, x=x, y=y)
                self.graph.blocks[hat]["inputs"]["DISTANCE"] = self.graph.num_input(t.value)
                return hat

        elif self.extension == "boost":
            if t.kind == "color_detected":
                hat = self.graph.add_block("boost_whenColor", top_level=True, x=x, y=y)
                self.graph.blocks[hat]["inputs"]["COLOR"] = self.graph.add_shadow_menu(
                    "boost_menu_COLOR", "COLOR", t.color.lower(), hat
                )
                return hat
            if t.kind == "tilted":
                hat = self.graph.add_block("boost_whenTilted", top_level=True, x=x, y=y)
                self.graph.blocks[hat]["inputs"]["TILT_DIRECTION_ANY"] = self.graph.add_shadow_menu(
                    "boost_menu_TILT_DIRECTION_ANY", "TILT_DIRECTION_ANY", t.direction or "any", hat
                )
                return hat

        elif self.extension == "wedo2":
            if t.kind == "distance_less_than":
                hat = self.graph.add_block("wedo2_whenDistance", top_level=True, x=x, y=y)
                self.graph.blocks[hat]["inputs"]["OP"] = self.graph.add_shadow_menu(
                    "wedo2_menu_OP", "OP", "<", hat
                )
                self.graph.blocks[hat]["inputs"]["REFERENCE"] = self.graph.num_input(t.value)
                return hat
            if t.kind == "tilted":
                hat = self.graph.add_block("wedo2_whenTilted", top_level=True, x=x, y=y)
                self.graph.blocks[hat]["inputs"]["TILT_DIRECTION_ANY"] = self.graph.add_shadow_menu(
                    "wedo2_menu_TILT_DIRECTION_ANY", "TILT_DIRECTION_ANY", t.direction or "any", hat
                )
                return hat

        return self.graph.add_block("event_whenflagclicked", top_level=True, x=x, y=y)

    def _duration_seconds(self, action: Action) -> float:
        val = action.value if isinstance(action.value, (int, float)) else 1.0
        if action.unit == "seconds":
            return float(val)
        if action.unit == "degrees":
            return round(abs(float(val)) / 360.0, 2)
        if action.unit == "cm":
            return round(abs(float(val)) / 15.0, 2)
        return float(val)

    def compile_lego_action(self, action: Action) -> str | None:
        if self.extension == "ev3":
            return self._compile_ev3_action(action)
        if self.extension == "boost":
            return self._compile_boost_action(action)
        return self._compile_wedo2_action(action)

    def _compile_ev3_action(self, action: Action) -> str | None:
        k = action.kind
        hw = self.program.hardware

        if k in ("set_drive_speed", "motor_set_speed"):
            port = self._ev3_motor_port(action.port or hw.left_motor, "B")
            bid = self.graph.add_block("ev3_motorSetPower")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3_menu_motorPorts", "motorPorts", port, bid
            )
            self.graph.blocks[bid]["inputs"]["POWER"] = self.compile_value_input(
                action.speed if action.speed is not None else 75, bid, numeric=True
            )
            return bid

        if k in ("drive_for", "drive_steer", "motor_run_for", "turn_degrees"):
            port = self._ev3_motor_port(action.port or hw.left_motor, "B")
            rev = action.direction in ("backward", "counterclockwise", "left")
            opcode = "ev3_motorTurnCounterClockwise" if rev else "ev3_motorTurnClockwise"
            dur = 0.6 if k == "turn_degrees" else self._duration_seconds(action)
            bid = self.graph.add_block(opcode)
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3_menu_motorPorts", "motorPorts", port, bid
            )
            self.graph.blocks[bid]["inputs"]["TIME"] = self.graph.num_input(dur)
            return bid

        if k in ("start_driving", "motor_start", "drive_tank"):
            port = self._ev3_motor_port(action.port or hw.left_motor, "B")
            bid = self.graph.add_block("ev3_motorTurnClockwise")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3_menu_motorPorts", "motorPorts", port, bid
            )
            self.graph.blocks[bid]["inputs"]["TIME"] = self.graph.num_input(0.5)
            return bid

        if k in ("stop_driving", "motor_stop"):
            port = self._ev3_motor_port(action.port or hw.left_motor, "B")
            bid = self.graph.add_block("ev3_motorSetPower")
            self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                "ev3_menu_motorPorts", "motorPorts", port, bid
            )
            self.graph.blocks[bid]["inputs"]["POWER"] = self.graph.num_input(0)
            return bid

        if k == "beep":
            bid = self.graph.add_block("ev3_beep")
            self.graph.blocks[bid]["inputs"]["NOTE"] = self.graph.num_input(action.note if action.note is not None else 60)
            self.graph.blocks[bid]["inputs"]["TIME"] = self.graph.num_input(action.duration if action.duration is not None else 0.5)
            return bid

        if k == "display_text":
            bid = self.graph.add_block("looks_sayforsecs")
            self.graph.blocks[bid]["inputs"]["MESSAGE"] = self.compile_value_input(action.text or "", bid, numeric=False)
            self.graph.blocks[bid]["inputs"]["SECS"] = self.graph.num_input(2)
            return bid

        return None

    def _compile_boost_action(self, action: Action) -> str | None:
        k = action.kind
        mid = self._boost_motor_id(action.port, "AB")

        if k in ("set_drive_speed", "motor_set_speed"):
            bid = self.graph.add_block("boost_setMotorPower")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "boost_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            self.graph.blocks[bid]["inputs"]["POWER"] = self.compile_value_input(
                action.speed if action.speed is not None else 75, bid, numeric=True
            )
            return bid

        if k in ("drive_for", "drive_steer", "motor_run_for", "turn_degrees"):
            if action.unit == "rotations":
                bid = self.graph.add_block("boost_motorOnForRotation")
                self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                    "boost_menu_MOTOR_ID", "MOTOR_ID", mid, bid
                )
                self.graph.blocks[bid]["inputs"]["ROTATION"] = self.compile_value_input(
                    action.value if action.value is not None else 1, bid, numeric=True
                )
                return bid
            bid = self.graph.add_block("boost_motorOnFor")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "boost_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            self.graph.blocks[bid]["inputs"]["DURATION"] = self.graph.num_input(self._duration_seconds(action))
            return bid

        if k in ("start_driving", "motor_start", "drive_tank"):
            bid = self.graph.add_block("boost_motorOn")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "boost_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            return bid

        if k in ("stop_driving", "motor_stop"):
            bid = self.graph.add_block("boost_motorOff")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "boost_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            return bid

        if k == "set_light":
            hue = COLOR_TO_HUE.get((action.color or "green").lower(), 35)
            bid = self.graph.add_block("boost_setLightHue")
            self.graph.blocks[bid]["inputs"]["HUE"] = self.graph.num_input(hue)
            return bid

        if k == "display_text":
            bid = self.graph.add_block("looks_sayforsecs")
            self.graph.blocks[bid]["inputs"]["MESSAGE"] = self.compile_value_input(action.text or "", bid, numeric=False)
            self.graph.blocks[bid]["inputs"]["SECS"] = self.graph.num_input(2)
            return bid

        return None

    def _compile_wedo2_action(self, action: Action) -> str | None:
        k = action.kind
        mid = self._wedo2_motor_id(action.port)

        if k in ("set_drive_speed", "motor_set_speed"):
            bid = self.graph.add_block("wedo2_startMotorPower")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "wedo2_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            self.graph.blocks[bid]["inputs"]["POWER"] = self.compile_value_input(
                action.speed if action.speed is not None else 75, bid, numeric=True
            )
            return bid

        if k in ("drive_for", "drive_steer", "motor_run_for", "turn_degrees"):
            bid = self.graph.add_block("wedo2_motorOnFor")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "wedo2_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            self.graph.blocks[bid]["inputs"]["DURATION"] = self.graph.num_input(self._duration_seconds(action))
            return bid

        if k in ("start_driving", "motor_start", "drive_tank"):
            bid = self.graph.add_block("wedo2_motorOn")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "wedo2_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            return bid

        if k in ("stop_driving", "motor_stop"):
            bid = self.graph.add_block("wedo2_motorOff")
            self.graph.blocks[bid]["inputs"]["MOTOR_ID"] = self.graph.add_shadow_menu(
                "wedo2_menu_MOTOR_ID", "MOTOR_ID", mid, bid
            )
            return bid

        if k == "set_light":
            hue = COLOR_TO_HUE.get((action.color or "green").lower(), 35)
            bid = self.graph.add_block("wedo2_setLightHue")
            self.graph.blocks[bid]["inputs"]["HUE"] = self.graph.num_input(hue)
            return bid

        if k == "beep":
            bid = self.graph.add_block("wedo2_playNoteFor")
            self.graph.blocks[bid]["inputs"]["NOTE"] = self.graph.num_input(action.note if action.note is not None else 60)
            self.graph.blocks[bid]["inputs"]["DURATION"] = self.graph.num_input(action.duration if action.duration is not None else 0.5)
            return bid

        if k == "display_text":
            bid = self.graph.add_block("looks_sayforsecs")
            self.graph.blocks[bid]["inputs"]["MESSAGE"] = self.compile_value_input(action.text or "", bid, numeric=False)
            self.graph.blocks[bid]["inputs"]["SECS"] = self.graph.num_input(2)
            return bid

        return None

    def compile_sensor_expr(self, expr: Expr, parent_id: str) -> str | None:
        if expr.kind == "timer":
            return self.graph.add_block("sensing_timer", parent=parent_id)

        if self.extension == "ev3":
            if expr.kind == "motor_position":
                port = self._ev3_motor_port(expr.port, "A")
                bid = self.graph.add_block("ev3_getMotorPosition", parent=parent_id)
                self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                    "ev3_menu_motorPorts", "motorPorts", port, bid
                )
                return bid
            if expr.kind == "sensor":
                if expr.sensor_type in ("ultrasonic", "distance"):
                    return self.graph.add_block("ev3_getDistance", parent=parent_id)
                if expr.sensor_type == "color":
                    return self.graph.add_block("ev3_getBrightness", parent=parent_id)
                if expr.sensor_type in ("touch", "force"):
                    port = self._ev3_sensor_port(expr.port, "1")
                    bid = self.graph.add_block("ev3_buttonPressed", parent=parent_id)
                    self.graph.blocks[bid]["inputs"]["PORT"] = self.graph.add_shadow_menu(
                        "ev3_menu_sensorPorts", "sensorPorts", port, bid
                    )
                    return bid

        elif self.extension == "boost":
            if expr.kind == "motor_position":
                bid = self.graph.add_block("boost_getMotorPosition", parent=parent_id)
                self.graph.blocks[bid]["inputs"]["MOTOR_REPORTER_ID"] = self.graph.add_shadow_menu(
                    "boost_menu_MOTOR_REPORTER_ID", "MOTOR_REPORTER_ID", (expr.port or "A").upper(), bid
                )
                return bid
            if expr.kind == "sensor":
                if expr.sensor_type == "color":
                    bid = self.graph.add_block("boost_seeingColor", parent=parent_id)
                    self.graph.blocks[bid]["inputs"]["COLOR"] = self.graph.add_shadow_menu(
                        "boost_menu_COLOR", "COLOR", "red", bid
                    )
                    return bid
                bid = self.graph.add_block("boost_getTiltAngle", parent=parent_id)
                self.graph.blocks[bid]["inputs"]["TILT_DIRECTION"] = self.graph.add_shadow_menu(
                    "boost_menu_TILT_DIRECTION", "TILT_DIRECTION", "up", bid
                )
                return bid

        elif self.extension == "wedo2":
            if expr.kind == "sensor":
                if expr.sensor_type in ("ultrasonic", "distance"):
                    return self.graph.add_block("wedo2_getDistance", parent=parent_id)
                bid = self.graph.add_block("wedo2_getTiltAngle", parent=parent_id)
                self.graph.blocks[bid]["inputs"]["TILT_DIRECTION"] = self.graph.add_shadow_menu(
                    "wedo2_menu_TILT_DIRECTION", "TILT_DIRECTION", "up", bid
                )
                return bid

        return None


def build_scratch3_lego_sb3(program: RobotProgram, extension: ScratchLegoExt = "ev3") -> bytes:
    """Build a standard MIT Scratch 3.0 `.sb3` archive with a built-in LEGO hardware extension."""
    compiler = Scratch3LegoCompiler(program, extension=extension)
    graph = compiler.compile_all()
    project_json, assets = build_sb3_project_dict(
        sprite_name=program.name,
        sprite_graph=graph,
        extensions=compiler.extensions,
        agent=f"lego-brick-mcp/scratch3-{extension}",
    )
    return pack_sb3_bytes(project_json, assets)
