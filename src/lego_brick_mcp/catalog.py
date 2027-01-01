"""Authoritative catalog of LEGO robotics hubs, targets, and verified Scratch/LEGO block opcodes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class HubSpec:
    id: str
    name: str
    family: str
    motor_ports: tuple[str, ...]
    sensor_ports: tuple[str, ...]
    universal_ports: bool
    has_imu: bool
    display: str
    supported_targets: tuple[str, ...]
    pybricks_class: str | None = None
    pybricks_import: str | None = None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "family": self.family,
            "motor_ports": list(self.motor_ports),
            "sensor_ports": list(self.sensor_ports),
            "universal_ports": self.universal_ports,
            "has_imu": self.has_imu,
            "display": self.display,
            "supported_targets": list(self.supported_targets),
            "pybricks_class": self.pybricks_class,
            "pybricks_import": self.pybricks_import,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class BlockSpec:
    opcode: str
    ecosystem: str
    category: str
    block_type: str  # hat, command, reporter, boolean, menu
    template: str
    inputs: tuple[str, ...] = field(default_factory=tuple)
    fields: tuple[str, ...] = field(default_factory=tuple)
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "opcode": self.opcode,
            "ecosystem": self.ecosystem,
            "category": self.category,
            "block_type": self.block_type,
            "template": self.template,
            "inputs": list(self.inputs),
            "fields": list(self.fields),
            "description": self.description,
        }


HUBS: dict[str, HubSpec] = {
    "ev3": HubSpec(
        id="ev3",
        name="LEGO MINDSTORMS EV3",
        family="MINDSTORMS",
        motor_ports=("A", "B", "C", "D"),
        sensor_ports=("1", "2", "3", "4"),
        universal_ports=False,
        has_imu=False,
        display="178x128 monochrome LCD + brick status LED",
        supported_targets=("lmsp", "sb3_ev3", "pybricks", "ev3dev"),
        pybricks_class="EV3Brick",
        pybricks_import="from pybricks.hubs import EV3Brick",
        notes="Motor ports A-D and sensor ports 1-4. Supports EV3 Classroom (.lmsp), Scratch 3.0 EV3 extension (.sb3 via Scratch Link), Pybricks, and ev3dev2.",
    ),
    "spike_prime": HubSpec(
        id="spike_prime",
        name="LEGO Education SPIKE Prime (Large Hub)",
        family="SPIKE",
        motor_ports=("A", "B", "C", "D", "E", "F"),
        sensor_ports=("A", "B", "C", "D", "E", "F"),
        universal_ports=True,
        has_imu=True,
        display="5x5 LED matrix + center button RGB light",
        supported_targets=("llsp3", "llsp3_python", "spike_python", "pybricks"),
        pybricks_class="PrimeHub",
        pybricks_import="from pybricks.hubs import PrimeHub",
        notes="6 universal LPF2 ports A-F with built-in 6-axis IMU. Supports SPIKE App 3 Word Blocks & Python (.llsp3) and Pybricks.",
    ),
    "spike_essential": HubSpec(
        id="spike_essential",
        name="LEGO Education SPIKE Essential (Small Hub)",
        family="SPIKE",
        motor_ports=("A", "B"),
        sensor_ports=("A", "B"),
        universal_ports=True,
        has_imu=True,
        display="RGB status light (external 3x3 color light matrix optional)",
        supported_targets=("llsp3", "llsp3_python", "spike_python", "pybricks"),
        pybricks_class="EssentialHub",
        pybricks_import="from pybricks.hubs import EssentialHub",
        notes="2 universal LPF2 ports A-B with built-in 6-axis IMU.",
    ),
    "robot_inventor": HubSpec(
        id="robot_inventor",
        name="LEGO MINDSTORMS Robot Inventor (51515)",
        family="MINDSTORMS",
        motor_ports=("A", "B", "C", "D", "E", "F"),
        sensor_ports=("A", "B", "C", "D", "E", "F"),
        universal_ports=True,
        has_imu=True,
        display="5x5 LED matrix + center button RGB light",
        supported_targets=("llsp3", "llsp3_python", "spike_python", "pybricks"),
        pybricks_class="InventorHub",
        pybricks_import="from pybricks.hubs import InventorHub",
        notes="Hardware-compatible with SPIKE Prime Large Hub (6 universal ports A-F + 6-axis IMU).",
    ),
    "technic": HubSpec(
        id="technic",
        name="LEGO Technic Hub (88012 / Control+)",
        family="Powered Up",
        motor_ports=("A", "B", "C", "D"),
        sensor_ports=("A", "B", "C", "D"),
        universal_ports=True,
        has_imu=True,
        display="RGB status light",
        supported_targets=("pybricks",),
        pybricks_class="TechnicHub",
        pybricks_import="from pybricks.hubs import TechnicHub",
        notes="4 universal LPF2 ports A-D + built-in 6-axis IMU. Programmed autonomously via Pybricks.",
    ),
    "city": HubSpec(
        id="city",
        name="LEGO City Hub (88009 / Powered Up Trains)",
        family="Powered Up",
        motor_ports=("A", "B"),
        sensor_ports=("A", "B"),
        universal_ports=True,
        has_imu=False,
        display="RGB status light",
        supported_targets=("pybricks",),
        pybricks_class="CityHub",
        pybricks_import="from pybricks.hubs import CityHub",
        notes="2 universal LPF2 ports A-B. Ideal for LEGO trains and compact models via Pybricks.",
    ),
    "boost": HubSpec(
        id="boost",
        name="LEGO BOOST Move Hub (88006)",
        family="BOOST",
        motor_ports=("A", "B", "C", "D"),
        sensor_ports=("C", "D"),
        universal_ports=False,
        has_imu=True,
        display="RGB status light",
        supported_targets=("sb3_boost", "pybricks"),
        pybricks_class="MoveHub",
        pybricks_import="from pybricks.hubs import MoveHub",
        notes="2 built-in encoded motors (A, B) + 2 external ports (C, D) + tilt sensor. Supports Scratch 3.0 BOOST (.sb3) and Pybricks.",
    ),
    "wedo2": HubSpec(
        id="wedo2",
        name="LEGO Education WeDo 2.0 SmartHub",
        family="WeDo",
        motor_ports=("A", "B"),
        sensor_ports=("A", "B"),
        universal_ports=True,
        has_imu=False,
        display="RGB status light + piezo buzzer",
        supported_targets=("sb3_wedo2",),
        pybricks_class=None,
        pybricks_import=None,
        notes="2 LPF2 ports. Programmed via Scratch 3.0 WeDo 2.0 extension (.sb3 + Scratch Link).",
    ),
}


TARGETS: dict[str, dict[str, str]] = {
    "lmsp": {
        "name": "LEGO MINDSTORMS EV3 Classroom (.lmsp)",
        "extension": ".lmsp",
        "format": "ZIP containing manifest.json, icon.svg, scratch.sb3",
        "hubs": "ev3",
        "execution": "Open in LEGO EV3 Classroom App and download/run on EV3 Brick",
    },
    "llsp3": {
        "name": "LEGO Education SPIKE App 3 Word Blocks (.llsp3)",
        "extension": ".llsp3",
        "format": "ZIP containing manifest.json, icon.svg, scratch.sb3",
        "hubs": "spike_prime, spike_essential, robot_inventor",
        "execution": "Open in LEGO Education SPIKE App 3 and download/run on Hub",
    },
    "llsp3_python": {
        "name": "LEGO Education SPIKE App 3 Python Project (.llsp3)",
        "extension": ".llsp3",
        "format": "ZIP containing manifest.json, icon.svg, projectbody.json",
        "hubs": "spike_prime, spike_essential, robot_inventor",
        "execution": "Open in LEGO Education SPIKE App 3 (Python mode) and run on Hub",
    },
    "spike_python": {
        "name": "LEGO SPIKE App 3 Standalone Python (.py)",
        "extension": ".py",
        "format": "SPIKE 3 async runloop MicroPython script",
        "hubs": "spike_prime, spike_essential, robot_inventor",
        "execution": "Paste into SPIKE App 3 or package into .llsp3",
    },
    "sb3_ev3": {
        "name": "MIT Scratch 3.0 with LEGO MINDSTORMS EV3 Extension (.sb3)",
        "extension": ".sb3",
        "format": "Scratch 3.0 ZIP (project.json + assets) with extensions=['ev3']",
        "hubs": "ev3",
        "execution": "Open in MIT Scratch 3.0 / TurboWarp + Scratch Link over Bluetooth",
    },
    "sb3_boost": {
        "name": "MIT Scratch 3.0 with LEGO BOOST Extension (.sb3)",
        "extension": ".sb3",
        "format": "Scratch 3.0 ZIP (project.json + assets) with extensions=['boost']",
        "hubs": "boost",
        "execution": "Open in MIT Scratch 3.0 / TurboWarp + Scratch Link over Bluetooth",
    },
    "sb3_wedo2": {
        "name": "MIT Scratch 3.0 with LEGO WeDo 2.0 Extension (.sb3)",
        "extension": ".sb3",
        "format": "Scratch 3.0 ZIP (project.json + assets) with extensions=['wedo2']",
        "hubs": "wedo2",
        "execution": "Open in MIT Scratch 3.0 / TurboWarp + Scratch Link over Bluetooth",
    },
    "pybricks": {
        "name": "Pybricks MicroPython (.py)",
        "extension": ".py",
        "format": "Autonomous MicroPython script for Pybricks firmware",
        "hubs": "ev3, spike_prime, spike_essential, robot_inventor, technic, city, boost",
        "execution": "Flash/run directly on hub via pybricksdev CLI or code.pybricks.com",
    },
    "ev3dev": {
        "name": "ev3dev2 Python (.py)",
        "extension": ".py",
        "format": "Python 3 script using python-ev3dev2",
        "hubs": "ev3",
        "execution": "Copy via SCP and run over SSH on ev3dev Linux on the EV3 Brick",
    },
}


# ---------------------------------------------------------------------------
# Verified block opcodes across all LEGO Scratch-based environments
# ---------------------------------------------------------------------------

EV3_CLASSROOM_BLOCKS: tuple[BlockSpec, ...] = (
    # Events
    BlockSpec("ev3events_whenProgramStarts", "ev3_classroom", "events", "hat", "when program starts"),
    BlockSpec("ev3events_whenEV3BrickButtonPressed", "ev3_classroom", "events", "hat", "when {BUTTON} button {EVENT}", ("BUTTON",), ("EVENT",)),
    BlockSpec("ev3events_whenEV3TouchSensorPressed", "ev3_classroom", "events", "hat", "{PORT} when {EVENT}", ("PORT",), ("EVENT",)),
    BlockSpec("ev3events_whenEV3ColorSensorColor", "ev3_classroom", "events", "hat", "{PORT} when color is {EVENT}", ("PORT", "EVENT")),
    BlockSpec("ev3events_whenEV3UltrasonicSensorDistance", "ev3_classroom", "events", "hat", "{PORT} when distance is {EVENT} {VALUE} {UNIT}", ("PORT", "VALUE"), ("EVENT", "UNIT")),
    BlockSpec("ev3events_whenEV3GyroSensorAngle", "ev3_classroom", "events", "hat", "{PORT} when angle is {EVENT} {VALUE} °", ("PORT", "VALUE"), ("EVENT",)),
    BlockSpec("ev3events_whenEV3InfraredSensorProximity", "ev3_classroom", "events", "hat", "{PORT} when proximity is {EVENT} {VALUE} %", ("PORT", "VALUE"), ("EVENT",)),
    BlockSpec("ev3events_whenTimer", "ev3_classroom", "events", "hat", "when timer > {VALUE}", ("VALUE",)),
    BlockSpec("ev3events_whenCondition", "ev3_classroom", "events", "hat", "when {CONDITION}", ("CONDITION",)),
    # Motors
    BlockSpec("ev3motor_motorTurnFor", "ev3_classroom", "motors", "command", "{PORT} run {DIRECTION} for {VALUE} {UNIT}", ("PORT", "VALUE"), ("DIRECTION", "UNIT")),
    BlockSpec("ev3motor_motorTurnForSpeed", "ev3_classroom", "motors", "command", "{PORT} run for {VALUE} {UNIT} at {SPEED} % speed", ("PORT", "VALUE", "SPEED"), ("UNIT",)),
    BlockSpec("ev3motor_motorStart", "ev3_classroom", "motors", "command", "{PORT} start motor {DIRECTION}", ("PORT",), ("DIRECTION",)),
    BlockSpec("ev3motor_motorStartSpeed", "ev3_classroom", "motors", "command", "{PORT} start motor at {SPEED} % speed", ("PORT", "SPEED")),
    BlockSpec("ev3motor_motorStartPower", "ev3_classroom", "motors", "command", "{PORT} start motor at {POWER} % power", ("PORT", "POWER")),
    BlockSpec("ev3motor_motorStop", "ev3_classroom", "motors", "command", "{PORT} stop motor", ("PORT",)),
    BlockSpec("ev3motor_motorSetSpeed", "ev3_classroom", "motors", "command", "{PORT} set speed to {SPEED} %", ("PORT", "SPEED")),
    BlockSpec("ev3motor_motorSetStopAction", "ev3_classroom", "motors", "command", "{PORT} set motor to {OPTION} at stop", ("PORT",), ("OPTION",)),
    BlockSpec("ev3motor_motorReset", "ev3_classroom", "motors", "command", "{PORT} reset degrees counted", ("PORT",)),
    BlockSpec("ev3motor_position", "ev3_classroom", "motors", "reporter", "{PORT} degrees counted", ("PORT",)),
    BlockSpec("ev3motor_speed", "ev3_classroom", "motors", "reporter", "{PORT} speed", ("PORT",)),
    # Movement
    BlockSpec("ev3move_setMovementPair", "ev3_classroom", "movement", "command", "set movement motors to {LEFT_PORT} and {RIGHT_PORT}", ("LEFT_PORT", "RIGHT_PORT")),
    BlockSpec("ev3move_movementSpeed", "ev3_classroom", "movement", "command", "set movement speed to {SPEED} %", ("SPEED",)),
    BlockSpec("ev3move_moveSetStopAction", "ev3_classroom", "movement", "command", "set movement motors to {OPTION} at stop", (), ("OPTION",)),
    BlockSpec("ev3move_move", "ev3_classroom", "movement", "command", "move {DIRECTION} for {VALUE} {UNIT}", ("VALUE",), ("DIRECTION", "UNIT")),
    BlockSpec("ev3move_steer", "ev3_classroom", "movement", "command", "move {STEERING} for {VALUE} {UNIT}", ("STEERING", "VALUE"), ("UNIT",)),
    BlockSpec("ev3move_steerDistanceAtSpeed", "ev3_classroom", "movement", "command", "move {STEERING} for {VALUE} {UNIT} at {SPEED} % speed", ("STEERING", "VALUE", "SPEED"), ("UNIT",)),
    BlockSpec("ev3move_moveDistanceAtSpeed", "ev3_classroom", "movement", "command", "move for {VALUE} {UNIT} at {LEFT_SPEED} {RIGHT_SPEED} % speed", ("VALUE", "LEFT_SPEED", "RIGHT_SPEED"), ("UNIT",)),
    BlockSpec("ev3move_startSteer", "ev3_classroom", "movement", "command", "start moving {STEERING}", ("STEERING",)),
    BlockSpec("ev3move_startSteerAtSpeed", "ev3_classroom", "movement", "command", "start moving {STEERING} at {SPEED} % speed", ("STEERING", "SPEED")),
    BlockSpec("ev3move_startDualSpeed", "ev3_classroom", "movement", "command", "start moving at {LEFT_SPEED} {RIGHT_SPEED} % speed", ("LEFT_SPEED", "RIGHT_SPEED")),
    BlockSpec("ev3move_stopMove", "ev3_classroom", "movement", "command", "stop moving"),
    # Display
    BlockSpec("ev3display_displayText", "ev3_classroom", "display", "command", "write {TEXT} at line {LINE}", ("TEXT", "LINE")),
    BlockSpec("ev3display_displayTextWithFont", "ev3_classroom", "display", "command", "write {TEXT} at {X},{Y} with font {OPTION}", ("TEXT", "X", "Y"), ("OPTION",)),
    BlockSpec("ev3display_displayImage", "ev3_classroom", "display", "command", "display {IMAGE}", ("IMAGE",)),
    BlockSpec("ev3display_displayImageForTime", "ev3_classroom", "display", "command", "display {IMAGE} for {DURATION} seconds", ("IMAGE", "DURATION")),
    BlockSpec("ev3display_displayClear", "ev3_classroom", "display", "command", "clear display"),
    BlockSpec("ev3display_setStatusLight", "ev3_classroom", "display", "command", "set status light to {OPTION}", (), ("OPTION",)),
    # Sound
    BlockSpec("ev3sound_beep", "ev3_classroom", "sound", "command", "start playing beep {NOTE}", ("NOTE",)),
    BlockSpec("ev3sound_beepForTime", "ev3_classroom", "sound", "command", "play beep {NOTE} for {DURATION} seconds", ("NOTE", "DURATION")),
    BlockSpec("ev3sound_playSound", "ev3_classroom", "sound", "command", "play sound {SOUND}", ("SOUND",)),
    BlockSpec("ev3sound_playSoundUntilDone", "ev3_classroom", "sound", "command", "play sound {SOUND} until done", ("SOUND",)),
    BlockSpec("ev3sound_setVolumeTo", "ev3_classroom", "sound", "command", "set volume to {VOLUME} %", ("VOLUME",)),
    BlockSpec("ev3sound_stopSound", "ev3_classroom", "sound", "command", "stop all sounds"),
    # Sensors
    BlockSpec("ev3sensors_getEV3UltrasonicSensorDistance", "ev3_classroom", "sensors", "reporter", "{PORT} distance in {UNIT}", ("PORT",), ("UNIT",)),
    BlockSpec("ev3sensors_isEV3UltrasonicSensorDistance", "ev3_classroom", "sensors", "boolean", "{PORT} is distance {COMPARATOR} {VALUE} {UNIT}?", ("PORT", "VALUE"), ("COMPARATOR", "UNIT")),
    BlockSpec("ev3sensors_getEV3ColorSensorColor", "ev3_classroom", "sensors", "reporter", "{PORT} color", ("PORT",)),
    BlockSpec("ev3sensors_isEV3ColorSensorColor", "ev3_classroom", "sensors", "boolean", "{PORT} is color {VALUE}?", ("PORT", "VALUE")),
    BlockSpec("ev3sensors_getEV3ColorSensorReflected", "ev3_classroom", "sensors", "reporter", "{PORT} reflected light intensity", ("PORT",)),
    BlockSpec("ev3sensors_isEV3ColorSensorReflected", "ev3_classroom", "sensors", "boolean", "{PORT} is reflected light intensity {COMPARATOR} {VALUE} %?", ("PORT", "VALUE"), ("COMPARATOR",)),
    BlockSpec("ev3sensors_getEV3ColorSensorAmbient", "ev3_classroom", "sensors", "reporter", "{PORT} ambient light intensity", ("PORT",)),
    BlockSpec("ev3sensors_isEV3TouchSensorPressed", "ev3_classroom", "sensors", "boolean", "{PORT} is pressed?", ("PORT",)),
    BlockSpec("ev3sensors_getEV3GyroSensorAngle", "ev3_classroom", "sensors", "reporter", "{PORT} angle", ("PORT",)),
    BlockSpec("ev3sensors_getEV3GyroSensorRate", "ev3_classroom", "sensors", "reporter", "{PORT} angular velocity", ("PORT",)),
    BlockSpec("ev3sensors_resetEV3GyroSensorAngle", "ev3_classroom", "sensors", "command", "{PORT} reset angle", ("PORT",)),
    BlockSpec("ev3sensors_getEV3InfraredSensorProximity", "ev3_classroom", "sensors", "reporter", "{PORT} proximity", ("PORT",)),
    BlockSpec("ev3sensors_isEV3BrickButtonPressed", "ev3_classroom", "sensors", "boolean", "is {BUTTON} button pressed?", ("BUTTON",)),
    BlockSpec("ev3sensors_timer", "ev3_classroom", "sensors", "reporter", "timer"),
    BlockSpec("ev3sensors_resetTimer", "ev3_classroom", "sensors", "command", "reset timer"),
    # Control
    BlockSpec("ev3control_stop", "ev3_classroom", "control", "command", "stop {STOP_OPTION}", (), ("STOP_OPTION",)),
    BlockSpec("ev3control_stopOtherStacks", "ev3_classroom", "control", "command", "stop other stacks"),
)

SPIKE_WORD_BLOCKS: tuple[BlockSpec, ...] = (
    # Events
    BlockSpec("flipperevents_whenProgramStarts", "spike_word_blocks", "events", "hat", "when program starts"),
    BlockSpec("flipperevents_whenColor", "spike_word_blocks", "events", "hat", "{PORT} when color is {OPTION}", ("PORT",), ("OPTION",)),
    BlockSpec("flipperevents_whenPressed", "spike_word_blocks", "events", "hat", "{PORT} when {OPTION}", ("PORT",), ("OPTION",)),
    BlockSpec("flipperevents_whenDistance", "spike_word_blocks", "events", "hat", "{PORT} when {COMPARATOR} {VALUE} {UNIT}", ("PORT", "VALUE"), ("COMPARATOR", "UNIT")),
    BlockSpec("flipperevents_whenTilted", "spike_word_blocks", "events", "hat", "when tilted {VALUE}", ("VALUE",)),
    BlockSpec("flipperevents_whenOrientation", "spike_word_blocks", "events", "hat", "when {VALUE} is up", (), ("VALUE",)),
    BlockSpec("flipperevents_whenGesture", "spike_word_blocks", "events", "hat", "when {EVENT}", (), ("EVENT",)),
    BlockSpec("flipperevents_whenButton", "spike_word_blocks", "events", "hat", "when {BUTTON} Button {EVENT}", (), ("BUTTON", "EVENT")),
    BlockSpec("flipperevents_whenTimer", "spike_word_blocks", "events", "hat", "when timer > {VALUE}", ("VALUE",)),
    BlockSpec("flipperevents_whenCondition", "spike_word_blocks", "events", "hat", "when {CONDITION}", ("CONDITION",)),
    # Motors
    BlockSpec("flippermotor_motorTurnForDirection", "spike_word_blocks", "motors", "command", "{PORT} run {DIRECTION} for {VALUE} {UNIT}", ("PORT", "DIRECTION", "VALUE"), ("UNIT",)),
    BlockSpec("flippermotor_motorGoDirectionToPosition", "spike_word_blocks", "motors", "command", "{PORT} go {DIRECTION} to position {POSITION}", ("PORT", "POSITION"), ("DIRECTION",)),
    BlockSpec("flippermotor_motorStartDirection", "spike_word_blocks", "motors", "command", "{PORT} start motor {DIRECTION}", ("PORT", "DIRECTION")),
    BlockSpec("flippermotor_motorStop", "spike_word_blocks", "motors", "command", "{PORT} stop motor", ("PORT",)),
    BlockSpec("flippermotor_motorSetSpeed", "spike_word_blocks", "motors", "command", "{PORT} set speed to {SPEED} %", ("PORT", "SPEED")),
    BlockSpec("flippermotor_absolutePosition", "spike_word_blocks", "motors", "reporter", "{PORT} position", ("PORT",)),
    BlockSpec("flippermotor_speed", "spike_word_blocks", "motors", "reporter", "{PORT} speed", ("PORT",)),
    BlockSpec("flippermoremotor_motorTurnForSpeed", "spike_word_blocks", "more_motors", "command", "{PORT} run for {VALUE} {UNIT} at {SPEED} % speed", ("PORT", "VALUE", "SPEED"), ("UNIT",)),
    BlockSpec("flippermoremotor_motorStartSpeed", "spike_word_blocks", "more_motors", "command", "{PORT} start motor at {SPEED} % speed", ("PORT", "SPEED")),
    BlockSpec("flippermoremotor_motorSetDegreeCounted", "spike_word_blocks", "more_motors", "command", "{PORT} set relative position to {VALUE}", ("PORT", "VALUE")),
    BlockSpec("flippermoremotor_position", "spike_word_blocks", "more_motors", "reporter", "{PORT} relative position", ("PORT",)),
    # Movement
    BlockSpec("flippermove_setMovementPair", "spike_word_blocks", "movement", "command", "set movement motors to {PAIR}", ("PAIR",)),
    BlockSpec("flippermove_movementSpeed", "spike_word_blocks", "movement", "command", "set movement speed to {SPEED} %", ("SPEED",)),
    BlockSpec("flippermove_setDistance", "spike_word_blocks", "movement", "command", "set 1 motor rotation to {DISTANCE} {UNIT} moved", ("DISTANCE",), ("UNIT",)),
    BlockSpec("flippermove_move", "spike_word_blocks", "movement", "command", "move {DIRECTION} for {VALUE} {UNIT}", ("DIRECTION", "VALUE"), ("UNIT",)),
    BlockSpec("flippermove_steer", "spike_word_blocks", "movement", "command", "move {STEERING} for {VALUE} {UNIT}", ("STEERING", "VALUE"), ("UNIT",)),
    BlockSpec("flippermove_startMove", "spike_word_blocks", "movement", "command", "start moving {DIRECTION}", ("DIRECTION",)),
    BlockSpec("flippermove_startSteer", "spike_word_blocks", "movement", "command", "start moving {STEERING}", ("STEERING",)),
    BlockSpec("flippermove_stopMove", "spike_word_blocks", "movement", "command", "stop moving"),
    BlockSpec("flippermoremove_moveDistanceAtSpeed", "spike_word_blocks", "more_movement", "command", "move for {DISTANCE} {UNIT} at {LEFT} {RIGHT} % speed", ("DISTANCE", "LEFT", "RIGHT"), ("UNIT",)),
    BlockSpec("flippermoremove_startDualSpeed", "spike_word_blocks", "more_movement", "command", "start moving at {LEFT} {RIGHT} % speed", ("LEFT", "RIGHT")),
    BlockSpec("flippermoremove_steerDistanceAtSpeed", "spike_word_blocks", "more_movement", "command", "move {STEERING} for {DISTANCE} {UNIT} at {SPEED} % speed", ("STEERING", "DISTANCE", "SPEED"), ("UNIT",)),
    BlockSpec("flippermoremove_movementSetStopMethod", "spike_word_blocks", "more_movement", "command", "set movement motors to {STOP} at stop", (), ("STOP",)),
    # Light / Matrix
    BlockSpec("flipperlight_lightDisplayText", "spike_word_blocks", "light", "command", "write {TEXT}", ("TEXT",)),
    BlockSpec("flipperlight_lightDisplayImageOn", "spike_word_blocks", "light", "command", "turn on {MATRIX}", ("MATRIX",)),
    BlockSpec("flipperlight_lightDisplayImageOnForTime", "spike_word_blocks", "light", "command", "turn on {MATRIX} for {VALUE} seconds", ("MATRIX", "VALUE")),
    BlockSpec("flipperlight_lightDisplayOff", "spike_word_blocks", "light", "command", "turn off pixels"),
    BlockSpec("flipperlight_lightDisplaySetPixel", "spike_word_blocks", "light", "command", "set pixel at {X},{Y} to {BRIGHTNESS} %", ("X", "Y", "BRIGHTNESS")),
    BlockSpec("flipperlight_centerButtonLight", "spike_word_blocks", "light", "command", "set Power Button light to {COLOR}", ("COLOR",)),
    # Sound
    BlockSpec("flippersound_beep", "spike_word_blocks", "sound", "command", "start playing beep {NOTE}", ("NOTE",)),
    BlockSpec("flippersound_beepForTime", "spike_word_blocks", "sound", "command", "play beep {NOTE} for {DURATION} seconds", ("NOTE", "DURATION")),
    BlockSpec("flippersound_playSound", "spike_word_blocks", "sound", "command", "start sound {SOUND}", ("SOUND",)),
    BlockSpec("flippersound_playSoundUntilDone", "spike_word_blocks", "sound", "command", "play sound {SOUND} until done", ("SOUND",)),
    BlockSpec("flippersound_stopSound", "spike_word_blocks", "sound", "command", "stop all sounds"),
    # Sensors
    BlockSpec("flippersensors_distance", "spike_word_blocks", "sensors", "reporter", "{PORT} distance in {UNIT}", ("PORT",), ("UNIT",)),
    BlockSpec("flippersensors_isDistance", "spike_word_blocks", "sensors", "boolean", "{PORT} is {COMPARATOR} {VALUE} {UNIT}?", ("PORT", "VALUE"), ("COMPARATOR", "UNIT")),
    BlockSpec("flippersensors_color", "spike_word_blocks", "sensors", "reporter", "{PORT} color", ("PORT",)),
    BlockSpec("flippersensors_isColor", "spike_word_blocks", "sensors", "boolean", "{PORT} is color {VALUE}?", ("PORT", "VALUE")),
    BlockSpec("flippersensors_reflectivity", "spike_word_blocks", "sensors", "reporter", "{PORT} reflected light", ("PORT",)),
    BlockSpec("flippersensors_isReflectivity", "spike_word_blocks", "sensors", "boolean", "{PORT} reflection {COMPARATOR} {VALUE} %?", ("PORT", "VALUE"), ("COMPARATOR",)),
    BlockSpec("flippersensors_isPressed", "spike_word_blocks", "sensors", "boolean", "{PORT} is {OPTION}", ("PORT",), ("OPTION",)),
    BlockSpec("flippersensors_force", "spike_word_blocks", "sensors", "reporter", "{PORT} pressure in {UNIT}", ("PORT",), ("UNIT",)),
    BlockSpec("flippersensors_orientationAxis", "spike_word_blocks", "sensors", "reporter", "{AXIS} angle", (), ("AXIS",)),
    BlockSpec("flippersensors_resetYaw", "spike_word_blocks", "sensors", "command", "set yaw angle to 0"),
    BlockSpec("flippersensors_buttonIsPressed", "spike_word_blocks", "sensors", "boolean", "is {BUTTON} button {EVENT}?", (), ("BUTTON", "EVENT")),
    BlockSpec("flippersensors_timer", "spike_word_blocks", "sensors", "reporter", "timer"),
    BlockSpec("flippersensors_resetTimer", "spike_word_blocks", "sensors", "command", "reset timer"),
)

SCRATCH3_EV3_BLOCKS: tuple[BlockSpec, ...] = (
    BlockSpec("ev3_motorTurnClockwise", "scratch3_ev3", "ev3", "command", "motor [PORT] turn this way for [TIME] seconds", ("PORT", "TIME")),
    BlockSpec("ev3_motorTurnCounterClockwise", "scratch3_ev3", "ev3", "command", "motor [PORT] turn that way for [TIME] seconds", ("PORT", "TIME")),
    BlockSpec("ev3_motorSetPower", "scratch3_ev3", "ev3", "command", "motor [PORT] set power [POWER] %", ("PORT", "POWER")),
    BlockSpec("ev3_getMotorPosition", "scratch3_ev3", "ev3", "reporter", "motor [PORT] position", ("PORT",)),
    BlockSpec("ev3_whenButtonPressed", "scratch3_ev3", "ev3", "hat", "when button [PORT] pressed", ("PORT",)),
    BlockSpec("ev3_whenDistanceLessThan", "scratch3_ev3", "ev3", "hat", "when distance < [DISTANCE]", ("DISTANCE",)),
    BlockSpec("ev3_whenBrightnessLessThan", "scratch3_ev3", "ev3", "hat", "when brightness < [DISTANCE]", ("DISTANCE",)),
    BlockSpec("ev3_buttonPressed", "scratch3_ev3", "ev3", "boolean", "button [PORT] pressed?", ("PORT",)),
    BlockSpec("ev3_getDistance", "scratch3_ev3", "ev3", "reporter", "distance"),
    BlockSpec("ev3_getBrightness", "scratch3_ev3", "ev3", "reporter", "brightness"),
    BlockSpec("ev3_beep", "scratch3_ev3", "ev3", "command", "beep note [NOTE] for [TIME] secs", ("NOTE", "TIME")),
)

SCRATCH3_BOOST_BLOCKS: tuple[BlockSpec, ...] = (
    BlockSpec("boost_motorOnFor", "scratch3_boost", "boost", "command", "turn motor [MOTOR_ID] for [DURATION] seconds", ("MOTOR_ID", "DURATION")),
    BlockSpec("boost_motorOnForRotation", "scratch3_boost", "boost", "command", "turn motor [MOTOR_ID] for [ROTATION] rotations", ("MOTOR_ID", "ROTATION")),
    BlockSpec("boost_motorOn", "scratch3_boost", "boost", "command", "turn motor [MOTOR_ID] on", ("MOTOR_ID",)),
    BlockSpec("boost_motorOff", "scratch3_boost", "boost", "command", "turn motor [MOTOR_ID] off", ("MOTOR_ID",)),
    BlockSpec("boost_setMotorPower", "scratch3_boost", "boost", "command", "set motor [MOTOR_ID] speed to [POWER] %", ("MOTOR_ID", "POWER")),
    BlockSpec("boost_setMotorDirection", "scratch3_boost", "boost", "command", "set motor [MOTOR_ID] direction [MOTOR_DIRECTION]", ("MOTOR_ID", "MOTOR_DIRECTION")),
    BlockSpec("boost_getMotorPosition", "scratch3_boost", "boost", "reporter", "motor [MOTOR_REPORTER_ID] position", ("MOTOR_REPORTER_ID",)),
    BlockSpec("boost_whenColor", "scratch3_boost", "boost", "hat", "when [COLOR] brick seen", ("COLOR",)),
    BlockSpec("boost_seeingColor", "scratch3_boost", "boost", "boolean", "seeing [COLOR] brick?", ("COLOR",)),
    BlockSpec("boost_whenTilted", "scratch3_boost", "boost", "hat", "when tilted [TILT_DIRECTION_ANY]", ("TILT_DIRECTION_ANY",)),
    BlockSpec("boost_getTiltAngle", "scratch3_boost", "boost", "reporter", "tilt angle [TILT_DIRECTION]", ("TILT_DIRECTION",)),
    BlockSpec("boost_setLightHue", "scratch3_boost", "boost", "command", "set light color to [HUE]", ("HUE",)),
)

SCRATCH3_WEDO2_BLOCKS: tuple[BlockSpec, ...] = (
    BlockSpec("wedo2_motorOnFor", "scratch3_wedo2", "wedo2", "command", "turn [MOTOR_ID] on for [DURATION] seconds", ("MOTOR_ID", "DURATION")),
    BlockSpec("wedo2_motorOn", "scratch3_wedo2", "wedo2", "command", "turn [MOTOR_ID] on", ("MOTOR_ID",)),
    BlockSpec("wedo2_motorOff", "scratch3_wedo2", "wedo2", "command", "turn [MOTOR_ID] off", ("MOTOR_ID",)),
    BlockSpec("wedo2_startMotorPower", "scratch3_wedo2", "wedo2", "command", "set [MOTOR_ID] power to [POWER]", ("MOTOR_ID", "POWER")),
    BlockSpec("wedo2_setMotorDirection", "scratch3_wedo2", "wedo2", "command", "set [MOTOR_ID] direction to [MOTOR_DIRECTION]", ("MOTOR_ID", "MOTOR_DIRECTION")),
    BlockSpec("wedo2_setLightHue", "scratch3_wedo2", "wedo2", "command", "set light color to [HUE]", ("HUE",)),
    BlockSpec("wedo2_playNoteFor", "scratch3_wedo2", "wedo2", "command", "play note [NOTE] for [DURATION] seconds", ("NOTE", "DURATION")),
    BlockSpec("wedo2_whenDistance", "scratch3_wedo2", "wedo2", "hat", "when distance [OP] [REFERENCE]", ("OP", "REFERENCE")),
    BlockSpec("wedo2_whenTilted", "scratch3_wedo2", "wedo2", "hat", "when tilted [TILT_DIRECTION_ANY]", ("TILT_DIRECTION_ANY",)),
    BlockSpec("wedo2_getDistance", "scratch3_wedo2", "wedo2", "reporter", "distance"),
    BlockSpec("wedo2_isTilted", "scratch3_wedo2", "wedo2", "boolean", "tilted [TILT_DIRECTION_ANY]?", ("TILT_DIRECTION_ANY",)),
    BlockSpec("wedo2_getTiltAngle", "scratch3_wedo2", "wedo2", "reporter", "tilt angle [TILT_DIRECTION]", ("TILT_DIRECTION",)),
)

CORE_SCRATCH_BLOCKS: tuple[BlockSpec, ...] = (
    BlockSpec("event_whenflagclicked", "scratch3_core", "events", "hat", "when green flag clicked"),
    BlockSpec("event_whenbroadcastreceived", "scratch3_core", "events", "hat", "when I receive {BROADCAST_OPTION}", (), ("BROADCAST_OPTION",)),
    BlockSpec("event_broadcast", "scratch3_core", "events", "command", "broadcast {BROADCAST_INPUT}", ("BROADCAST_INPUT",)),
    BlockSpec("event_broadcastandwait", "scratch3_core", "events", "command", "broadcast {BROADCAST_INPUT} and wait", ("BROADCAST_INPUT",)),
    BlockSpec("control_wait", "scratch3_core", "control", "command", "wait {DURATION} seconds", ("DURATION",)),
    BlockSpec("control_repeat", "scratch3_core", "control", "command", "repeat {TIMES}", ("TIMES", "SUBSTACK")),
    BlockSpec("control_forever", "scratch3_core", "control", "command", "forever", ("SUBSTACK",)),
    BlockSpec("control_if", "scratch3_core", "control", "command", "if {CONDITION} then", ("CONDITION", "SUBSTACK")),
    BlockSpec("control_if_else", "scratch3_core", "control", "command", "if {CONDITION} then ... else ...", ("CONDITION", "SUBSTACK", "SUBSTACK2")),
    BlockSpec("control_wait_until", "scratch3_core", "control", "command", "wait until {CONDITION}", ("CONDITION",)),
    BlockSpec("control_repeat_until", "scratch3_core", "control", "command", "repeat until {CONDITION}", ("CONDITION", "SUBSTACK")),
    BlockSpec("control_stop", "scratch3_core", "control", "command", "stop {STOP_OPTION}", (), ("STOP_OPTION",)),
    BlockSpec("data_setvariableto", "scratch3_core", "variables", "command", "set {VARIABLE} to {VALUE}", ("VALUE",), ("VARIABLE",)),
    BlockSpec("data_changevariableby", "scratch3_core", "variables", "command", "change {VARIABLE} by {VALUE}", ("VALUE",), ("VARIABLE",)),
    BlockSpec("data_addtolist", "scratch3_core", "lists", "command", "add {ITEM} to {LIST}", ("ITEM",), ("LIST",)),
    BlockSpec("data_deletealloflist", "scratch3_core", "lists", "command", "delete all of {LIST}", (), ("LIST",)),
    BlockSpec("operator_add", "scratch3_core", "operators", "reporter", "{NUM1} + {NUM2}", ("NUM1", "NUM2")),
    BlockSpec("operator_subtract", "scratch3_core", "operators", "reporter", "{NUM1} - {NUM2}", ("NUM1", "NUM2")),
    BlockSpec("operator_multiply", "scratch3_core", "operators", "reporter", "{NUM1} * {NUM2}", ("NUM1", "NUM2")),
    BlockSpec("operator_divide", "scratch3_core", "operators", "reporter", "{NUM1} / {NUM2}", ("NUM1", "NUM2")),
    BlockSpec("operator_mod", "scratch3_core", "operators", "reporter", "{NUM1} mod {NUM2}", ("NUM1", "NUM2")),
    BlockSpec("operator_lt", "scratch3_core", "operators", "boolean", "{OPERAND1} < {OPERAND2}", ("OPERAND1", "OPERAND2")),
    BlockSpec("operator_gt", "scratch3_core", "operators", "boolean", "{OPERAND1} > {OPERAND2}", ("OPERAND1", "OPERAND2")),
    BlockSpec("operator_equals", "scratch3_core", "operators", "boolean", "{OPERAND1} = {OPERAND2}", ("OPERAND1", "OPERAND2")),
    BlockSpec("operator_and", "scratch3_core", "operators", "boolean", "{OPERAND1} and {OPERAND2}", ("OPERAND1", "OPERAND2")),
    BlockSpec("operator_or", "scratch3_core", "operators", "boolean", "{OPERAND1} or {OPERAND2}", ("OPERAND1", "OPERAND2")),
    BlockSpec("operator_not", "scratch3_core", "operators", "boolean", "not {OPERAND}", ("OPERAND",)),
    BlockSpec("operator_mathop", "scratch3_core", "operators", "reporter", "{OPERATOR} of {NUM}", ("NUM",), ("OPERATOR",)),
    BlockSpec("procedures_definition", "scratch3_core", "my_blocks", "hat", "define {custom_block}", ("custom_block",)),
    BlockSpec("procedures_call", "scratch3_core", "my_blocks", "command", "call custom block"),
)

ALL_BLOCKS: tuple[BlockSpec, ...] = (
    EV3_CLASSROOM_BLOCKS
    + SPIKE_WORD_BLOCKS
    + SCRATCH3_EV3_BLOCKS
    + SCRATCH3_BOOST_BLOCKS
    + SCRATCH3_WEDO2_BLOCKS
    + CORE_SCRATCH_BLOCKS
)

BLOCKS_BY_OPCODE: dict[str, BlockSpec] = {b.opcode: b for b in ALL_BLOCKS}


# LEGO color name -> numeric codes across EV3 Classroom / SPIKE / Pybricks
EV3_COLOR_CODES: dict[str, str] = {
    "none": "0",
    "black": "1",
    "blue": "2",
    "green": "3",
    "yellow": "4",
    "red": "5",
    "white": "6",
    "brown": "7",
}

SPIKE_COLOR_CODES: dict[str, str] = {
    "black": "0",
    "magenta": "1",
    "violet": "1",
    "purple": "1",
    "blue": "3",
    "azure": "4",
    "cyan": "4",
    "teal": "5",
    "green": "6",
    "yellow": "7",
    "orange": "8",
    "red": "9",
    "white": "10",
    "none": "-1",
}

EV3_STATUS_LIGHT_CODES: dict[str, str] = {
    "off": "0",
    "green": "1",
    "red": "2",
    "orange": "3",
    "yellow": "3",
    "green_pulse": "4",
    "red_pulse": "5",
    "orange_pulse": "6",
}

EV3_OUTPUT_PORT_CODES: dict[str, str] = {"A": "1", "B": "2", "C": "3", "D": "4"}
EV3_OUTPUT_CODE_TO_PORT: dict[str, str] = {v: k for k, v in EV3_OUTPUT_PORT_CODES.items()}

COMPARATOR_TO_EV3_CODE: dict[str, str] = {"==": "0", "=": "0", ">": "2", "<": "4"}
EV3_CODE_TO_COMPARATOR: dict[str, str] = {"0": "=", "2": ">", "4": "<"}


def list_blocks(ecosystem: str | None = None, category: str | None = None, query: str | None = None) -> list[dict[str, Any]]:
    """Filter and return block specifications from the catalog."""
    results: list[dict[str, Any]] = []
    q = query.lower().strip() if query else None
    for block in ALL_BLOCKS:
        if ecosystem and block.ecosystem != ecosystem:
            continue
        if category and block.category != category:
            continue
        if q and q not in block.opcode.lower() and q not in block.template.lower():
            continue
        results.append(block.to_dict())
    return results
