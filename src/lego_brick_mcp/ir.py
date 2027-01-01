"""Unified Intermediate Representation (IR) for all LEGO robotics programs.

A single `RobotProgram` can be compiled to:
- LEGO EV3 Classroom Word Blocks (`.lmsp`)
- LEGO Education SPIKE Prime / Essential / Robot Inventor Word Blocks (`.llsp3`)
- LEGO Education SPIKE App 3 Python (`.llsp3` Python project or `.py`)
- MIT Scratch 3.0 with LEGO EV3 / BOOST / WeDo 2.0 extensions (`.sb3`)
- Pybricks MicroPython (`.py`) for EV3, SPIKE, Robot Inventor, Technic, City, BOOST
- ev3dev2 Python (`.py`) for EV3
"""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator

from .catalog import HUBS


HubId = Literal[
    "ev3",
    "spike_prime",
    "spike_essential",
    "robot_inventor",
    "technic",
    "city",
    "boost",
    "wedo2",
]

SensorType = Literal[
    "ultrasonic",
    "distance",
    "color",
    "touch",
    "force",
    "gyro",
    "infrared",
    "tilt",
]

MotorType = Literal[
    "large",
    "medium",
    "small",
    "angular_large",
    "angular_medium",
    "train",
    "boost_internal",
]


class MotorConfig(BaseModel):
    port: str = Field(description="Hub port letter (A-F depending on hub).")
    motor_type: MotorType = "large"
    inverted: bool = False


class SensorConfig(BaseModel):
    port: str = Field(description="Port (1-4 on EV3, A-F on SPIKE/Technic/etc.).")
    sensor_type: SensorType
    name: str | None = None


class HardwareConfig(BaseModel):
    left_motor: str = "B"
    right_motor: str = "C"
    wheel_diameter_mm: float = 56.0
    axle_track_mm: float = 114.0
    motors: list[MotorConfig] = Field(default_factory=list)
    sensors: list[SensorConfig] = Field(default_factory=list)

    def sensor_port(self, *sensor_types: str, default: str | None = None) -> str:
        for s in self.sensors:
            if s.sensor_type in sensor_types:
                return s.port
        if default is not None:
            return default
        return "1"


class Expr(BaseModel):
    """Value or boolean expression usable in conditions, variable assignments, and parameters."""

    kind: Literal[
        "literal",
        "var",
        "sensor",
        "motor_position",
        "timer",
        "binary",
        "not",
        "abs",
        "button_pressed",
    ] = "literal"
    # literal
    value: Any = None
    # var
    name: str | None = None
    # sensor / motor_position
    sensor_type: SensorType | None = None
    metric: Literal[
        "distance_cm",
        "distance_mm",
        "color",
        "reflection",
        "ambient",
        "pressed",
        "force_n",
        "angle",
        "rate",
        "proximity",
        "tilt",
    ] | None = None
    port: str | None = None
    # button_pressed
    button: str | None = None
    # binary / not
    op: Literal["+", "-", "*", "/", "mod", "<", "<=", ">", ">=", "==", "!=", "and", "or"] | None = None
    left: Expr | None = None
    right: Expr | None = None
    operand: Expr | None = None


class Action(BaseModel):
    """Unified robotics action block."""

    kind: Literal[
        "set_drive_motors",
        "set_drive_speed",
        "drive_for",
        "drive_steer",
        "drive_tank",
        "start_driving",
        "stop_driving",
        "turn_degrees",
        "motor_run_for",
        "motor_start",
        "motor_stop",
        "motor_set_speed",
        "motor_reset",
        "display_text",
        "display_image",
        "display_clear",
        "set_light",
        "beep",
        "play_sound",
        "stop_sound",
        "wait",
        "wait_until",
        "repeat",
        "forever",
        "if_else",
        "repeat_until",
        "stop_all",
        "broadcast",
        "set_var",
        "change_var",
        "list_add",
        "list_clear",
        "reset_gyro",
        "reset_timer",
        "call_procedure",
        "comment",
    ]

    # Motor / Drive parameters
    port: str | None = None
    left_port: str | None = None
    right_port: str | None = None
    direction: Literal["forward", "backward", "clockwise", "counterclockwise", "left", "right"] = "forward"
    value: float | int | str | Expr | None = None
    unit: Literal["rotations", "degrees", "seconds", "cm", "inches", "mm"] = "rotations"
    speed: float | int | Expr | None = None
    left_speed: float | int | Expr | None = None
    right_speed: float | int | Expr | None = None
    steering: float | int | Expr | None = None  # -100..100
    angle: float | int | Expr | None = None
    stop_action: Literal["brake", "hold", "coast", "float"] | None = None

    # Display / Light / Sound
    text: str | Expr | None = None
    line: int = 1
    image: str | None = None
    color: str | None = None
    note: int | float | None = None  # MIDI note (e.g. 60 = C4) or Hz when > 127
    duration: float | Expr | None = None
    sound: str | None = None
    wait_done: bool = True

    # Control flow
    times: int | Expr | None = None
    condition: Expr | None = None
    body: list[Action] = Field(default_factory=list)
    else_body: list[Action] = Field(default_factory=list)

    # Variables / Lists / Broadcast / Procedures
    name: str | None = None
    message: str | None = None
    args: list[Any] = Field(default_factory=list)


class Trigger(BaseModel):
    kind: Literal[
        "program_start",
        "button_pressed",
        "color_detected",
        "distance_less_than",
        "touch_pressed",
        "tilted",
        "broadcast",
        "timer_greater_than",
    ] = "program_start"
    port: str | None = None
    button: str = "center"
    color: str = "red"
    value: float | int = 15
    unit: Literal["cm", "inches", "percent", "seconds"] = "cm"
    direction: str = "any"
    message: str | None = None


class Script(BaseModel):
    name: str | None = None
    trigger: Trigger = Field(default_factory=Trigger)
    actions: list[Action] = Field(default_factory=list)


class Procedure(BaseModel):
    name: str
    params: list[str] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list)


class RobotProgram(BaseModel):
    """Platform-independent LEGO robotics program."""

    name: str = "LEGO Robot Project"
    description: str = ""
    hub: HubId = "ev3"
    slot_index: int = Field(default=0, ge=0, le=19)
    hardware: HardwareConfig = Field(default_factory=HardwareConfig)
    variables: dict[str, int | float | str] = Field(default_factory=dict)
    lists: dict[str, list[Any]] = Field(default_factory=dict)
    procedures: list[Procedure] = Field(default_factory=list)
    scripts: list[Script] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_ports(self) -> RobotProgram:
        hub_spec = HUBS[self.hub]
        valid_motors = set(hub_spec.motor_ports)
        valid_sensors = set(hub_spec.sensor_ports)
        # Normalize port casing
        self.hardware.left_motor = self.hardware.left_motor.upper()
        self.hardware.right_motor = self.hardware.right_motor.upper()
        for m in self.hardware.motors:
            m.port = m.port.upper()
            if m.port not in valid_motors:
                raise ValueError(
                    f"Motor port '{m.port}' is invalid for hub '{self.hub}'. Valid motor ports: {sorted(valid_motors)}"
                )
        for s in self.hardware.sensors:
            s.port = s.port.upper()
            if s.port not in valid_sensors:
                raise ValueError(
                    f"Sensor port '{s.port}' is invalid for hub '{self.hub}'. Valid sensor ports: {sorted(valid_sensors)}"
                )
        return self


# Rebuild recursive Pydantic models
Expr.model_rebuild()
Action.model_rebuild()


def preset_program(preset: str, hub: HubId = "ev3") -> RobotProgram:
    """Return ready-to-build example RobotPrograms for common LEGO robotics tasks."""
    is_ev3 = hub == "ev3"
    dist_port = "4" if is_ev3 else ("C" if hub in ("boost",) else "B")
    color_port = "3" if is_ev3 else ("D" if hub in ("boost",) else "A")
    left_m = "B" if is_ev3 else ("A" if hub in ("spike_prime", "robot_inventor", "boost", "technic", "city", "spike_essential", "wedo2") else "B")
    right_m = "C" if is_ev3 else ("B" if hub in ("spike_prime", "robot_inventor", "boost", "technic", "city", "spike_essential", "wedo2") else "C")
    # Avoid port collision with sensors on SPIKE/Technic
    if hub in ("spike_prime", "robot_inventor"):
        left_m, right_m, dist_port, color_port = "A", "B", "C", "D"
    elif hub in ("spike_essential", "city", "wedo2"):
        left_m, right_m, dist_port, color_port = "A", "B", "B", "B"
    elif hub == "technic":
        left_m, right_m, dist_port, color_port = "A", "B", "C", "D"

    key = preset.lower().strip().replace("-", "_")

    if key == "square_drive":
        return RobotProgram(
            name=f"{hub}_square_drive",
            description="Drives in a square (4 sides with 90-degree turns) and beeps at completion.",
            hub=hub,
            hardware=HardwareConfig(left_motor=left_m, right_motor=right_m),
            scripts=[
                Script(
                    name="Drive Square",
                    trigger=Trigger(kind="program_start"),
                    actions=[
                        Action(kind="set_drive_motors", left_port=left_m, right_port=right_m),
                        Action(kind="set_drive_speed", speed=50),
                        Action(kind="set_light", color="green"),
                        Action(kind="display_text", text="Square!"),
                        Action(
                            kind="repeat",
                            times=4,
                            body=[
                                Action(kind="drive_for", direction="forward", value=2, unit="rotations"),
                                Action(kind="turn_degrees", direction="right", angle=90),
                            ],
                        ),
                        Action(kind="beep", note=72, duration=0.4),
                        Action(kind="stop_driving"),
                    ],
                )
            ],
        )

    if key == "obstacle_avoider":
        return RobotProgram(
            name=f"{hub}_obstacle_avoider",
            description="Drives forward until distance sensor detects an obstacle < 20 cm, then backs up and turns.",
            hub=hub,
            hardware=HardwareConfig(
                left_motor=left_m,
                right_motor=right_m,
                sensors=[SensorConfig(port=dist_port, sensor_type="ultrasonic")],
            ),
            scripts=[
                Script(
                    name="Avoid Obstacles",
                    trigger=Trigger(kind="program_start"),
                    actions=[
                        Action(kind="set_drive_motors", left_port=left_m, right_port=right_m),
                        Action(kind="set_drive_speed", speed=45),
                        Action(kind="set_light", color="green"),
                        Action(
                            kind="forever",
                            body=[
                                Action(
                                    kind="if_else",
                                    condition=Expr(
                                        kind="binary",
                                        op="<",
                                        left=Expr(kind="sensor", sensor_type="ultrasonic", metric="distance_cm", port=dist_port),
                                        right=Expr(kind="literal", value=20),
                                    ),
                                    body=[
                                        Action(kind="set_light", color="red"),
                                        Action(kind="stop_driving"),
                                        Action(kind="beep", note=60, duration=0.2),
                                        Action(kind="drive_for", direction="backward", value=1, unit="rotations"),
                                        Action(kind="turn_degrees", direction="right", angle=90),
                                        Action(kind="set_light", color="green"),
                                    ],
                                    else_body=[
                                        Action(kind="start_driving", direction="forward"),
                                    ],
                                )
                            ],
                        ),
                    ],
                )
            ],
        )

    if key == "line_follower":
        return RobotProgram(
            name=f"{hub}_line_follower",
            description="Bang-bang reflected-light line follower using a color sensor.",
            hub=hub,
            hardware=HardwareConfig(
                left_motor=left_m,
                right_motor=right_m,
                sensors=[SensorConfig(port=color_port, sensor_type="color")],
            ),
            variables={"threshold": 40},
            scripts=[
                Script(
                    name="Follow Line",
                    trigger=Trigger(kind="program_start"),
                    actions=[
                        Action(kind="set_drive_motors", left_port=left_m, right_port=right_m),
                        Action(kind="set_drive_speed", speed=35),
                        Action(kind="set_var", name="threshold", value=40),
                        Action(
                            kind="forever",
                            body=[
                                Action(
                                    kind="if_else",
                                    condition=Expr(
                                        kind="binary",
                                        op="<",
                                        left=Expr(kind="sensor", sensor_type="color", metric="reflection", port=color_port),
                                        right=Expr(kind="var", name="threshold"),
                                    ),
                                    body=[Action(kind="drive_tank", left_speed=15, right_speed=45)],
                                    else_body=[Action(kind="drive_tank", left_speed=45, right_speed=15)],
                                )
                            ],
                        ),
                    ],
                )
            ],
        )

    raise ValueError(f"Unknown preset '{preset}'. Available presets: square_drive, obstacle_avoider, line_follower")
