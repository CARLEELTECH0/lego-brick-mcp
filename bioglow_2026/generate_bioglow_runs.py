"""Generate 6 real, SPIKE App 3-compatible Scratch Word Blocks (.llsp3) programs
with CLOSED-LOOP GYRO-STRAIGHT & GYRO-TURN navigation for the 2026-2027 FLL BIOGLOW
Robot Game, tailored to Zachary Trautwein's SPIKE Prime FLL Robot (`T6zzdw4CQ94`).

Run with:
    uv run python bioglow_2026/generate_bioglow_runs.py
"""

from __future__ import annotations

import json
from pathlib import Path

from lego_brick_mcp.inspector import inspect_project
from lego_brick_mcp.ir import (
    Action,
    Expr,
    HardwareConfig,
    MotorConfig,
    RobotProgram,
    Script,
    SensorConfig,
    Trigger,
)
from lego_brick_mcp.transpiler import compile_program


OUT_DIR = Path(__file__).resolve().parent / "programs"
IR_DIR = Path(__file__).resolve().parent / "ir"

# Zachary Trautwein SPIKE Prime FLL Robot (56 mm small SPIKE wheels: 1 rotation = 17.59 cm -> 20.46 deg/cm)
DEG_PER_CM = 20.46

ZACH_HARDWARE = HardwareConfig(
    left_motor="A",
    right_motor="B",
    wheel_diameter_mm=56.0,
    axle_track_mm=112.0,
    motors=[
        MotorConfig(port="A", motor_type="medium", inverted=True),
        MotorConfig(port="B", motor_type="medium", inverted=False),
        MotorConfig(port="C", motor_type="large", inverted=False),
        MotorConfig(port="D", motor_type="large", inverted=False),
    ],
    sensors=[
        SensorConfig(port="E", sensor_type="color", name="left_color"),
        SensorConfig(port="F", sensor_type="color", name="right_color"),
    ],
)


def gyro_straight(cm: float | str, speed: int = 45, backward: bool = False, kp: float = 2.0) -> list[Action]:
    """Closed-loop proportional Gyro-Straight in genuine SPIKE App 3 Scratch Word Blocks."""
    # Convert cm (or variable name) to motor degrees using 56mm wheel (~20.46 deg/cm)
    if isinstance(cm, str):
        target_deg: Expr = Expr(
            kind="binary",
            op="*",
            left=Expr(kind="var", name=cm),
            right=Expr(kind="literal", value=round(DEG_PER_CM, 1)),
        )
    else:
        target_deg = Expr(kind="literal", value=round(abs(cm) * DEG_PER_CM))

    yaw = Expr(kind="sensor", sensor_type="gyro", metric="angle")
    correction = Expr(kind="binary", op="*", left=yaw, right=Expr(kind="literal", value=kp))
    signed_speed = -abs(speed) if backward else abs(speed)

    # Note: Right motor B rotates forward positively when driving forward; use motor B encoder
    if backward:
        cond = Expr(
            kind="binary",
            op="<",
            left=Expr(kind="motor_position", port="B"),
            right=Expr(kind="binary", op="*", left=target_deg, right=Expr(kind="literal", value=-1)),
        )
    else:
        cond = Expr(
            kind="binary",
            op=">",
            left=Expr(kind="motor_position", port="B"),
            right=target_deg,
        )

    left_cmd = Expr(kind="binary", op="-", left=Expr(kind="literal", value=signed_speed), right=correction)
    right_cmd = Expr(kind="binary", op="+", left=Expr(kind="literal", value=signed_speed), right=correction)

    return [
        Action(kind="reset_gyro"),
        Action(kind="motor_reset", port="B"),
        Action(
            kind="repeat_until",
            condition=cond,
            body=[Action(kind="drive_tank", left_speed=left_cmd, right_speed=right_cmd)],
        ),
        Action(kind="stop_driving"),
    ]


def gyro_turn(degrees: float, speed: int = 25) -> list[Action]:
    """Closed-loop Gyro-Turn in place (+degrees = right/clockwise, -degrees = left/counterclockwise)."""
    yaw = Expr(kind="sensor", sensor_type="gyro", metric="angle")
    # Subtract 2 deg overshoot compensation for SPIKE 56mm wheels at 25% speed
    mag = max(1, abs(degrees) - 2)
    if degrees >= 0:
        return [
            Action(kind="reset_gyro"),
            Action(kind="drive_tank", left_speed=abs(speed), right_speed=-abs(speed)),
            Action(kind="wait_until", condition=Expr(kind="binary", op=">", left=yaw, right=Expr(kind="literal", value=mag))),
            Action(kind="stop_driving"),
        ]
    return [
        Action(kind="reset_gyro"),
        Action(kind="drive_tank", left_speed=-abs(speed), right_speed=abs(speed)),
        Action(kind="wait_until", condition=Expr(kind="binary", op="<", left=yaw, right=Expr(kind="literal", value=-mag))),
        Action(kind="stop_driving"),
    ]


def build_all_programs() -> list[tuple[str, RobotProgram]]:
    programs: list[tuple[str, RobotProgram]] = []

    # -----------------------------------------------------------------------
    # 00: Calibration & Closed-Loop Gyro Verification (Slot 0)
    # -----------------------------------------------------------------------
    prog_00 = RobotProgram(
        name="00_BIOGLOW_Calibration",
        description="Tests ports A+B (drive), closed-loop Gyro-Straight 30cm, Gyro-Turn 90 deg right, and Front Motor C.",
        hub="spike_prime",
        slot_index=0,
        hardware=ZACH_HARDWARE,
        variables={"test_cm": 30},
        scripts=[
            Script(
                name="Calibrate GyroStraight + GyroTurn + Port C",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="display_text", text="CAL"),
                    Action(kind="set_light", color="cyan"),
                    *gyro_straight("test_cm", speed=40),
                    Action(kind="beep", note=60, duration=0.2),
                    Action(kind="wait", duration=0.5),
                    *gyro_turn(90, speed=25),
                    Action(kind="wait", duration=0.5),
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=90, unit="degrees", speed=40),
                    Action(kind="wait", duration=0.3),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=90, unit="degrees", speed=40),
                    Action(kind="beep", note=72, duration=0.3),
                    Action(kind="set_light", color="green"),
                ],
            )
        ],
    )
    programs.append(("00_calibration_gyro", prog_00))

    # -----------------------------------------------------------------------
    # Run 1 (Left Home): M03 Flip the Rock + M05 Reaching Roots + M01 Drone Survey (100% Passive)
    # -----------------------------------------------------------------------
    prog_01 = RobotProgram(
        name="01_BIOGLOW_Run1_M03_M05_M01",
        description="Left Launch (100% Passive, Closed-Loop Gyro): M03 Flip the Rock, M05 Reaching Roots, M01 Drone Survey.",
        hub="spike_prime",
        slot_index=1,
        hardware=ZACH_HARDWARE,
        variables={
            "dist_to_m03_cm": 34,
            "dist_to_m05_cm": 24,
            "dist_to_m01_cm": 48,
            "m01_push_cm": 22,
        },
        scripts=[
            Script(
                name="Run 1 - Left Quick Wins (Gyro + Passive)",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="display_text", text="R1"),
                    Action(kind="set_light", color="green"),
                    *gyro_straight("dist_to_m03_cm", speed=45),
                    Action(kind="wait", duration=0.2),
                    *gyro_straight(12, speed=45, backward=True),
                    *gyro_turn(42, speed=25),
                    *gyro_straight("dist_to_m05_cm", speed=65),
                    *gyro_turn(-35, speed=25),
                    *gyro_straight(18, speed=45, backward=True),
                    *gyro_turn(-7, speed=22),
                    *gyro_straight("dist_to_m01_cm", speed=40),
                    *gyro_straight("m01_push_cm", speed=30),
                    Action(kind="wait", duration=0.2),
                    *gyro_straight(75, speed=60, backward=True),
                    Action(kind="beep", note=72, duration=0.25),
                ],
            )
        ],
    )
    programs.append(("01_run1_left_M03_M05_M01", prog_01))

    # -----------------------------------------------------------------------
    # Run 2 (Left Home): M02 Exploding Seeds + M08 Tangled + M09 Research Platform
    # -----------------------------------------------------------------------
    prog_02 = RobotProgram(
        name="02_BIOGLOW_Run2_M02_M08_M09",
        description="Left Launch (Closed-Loop Gyro + Port C Lift Fork): M02, M08, M09 (collects 4 Seeds).",
        hub="spike_prime",
        slot_index=2,
        hardware=ZACH_HARDWARE,
        variables={
            "dist_to_m02_cm": 52,
            "dist_to_m08_cm": 38,
            "lift_arm_deg": 140,
        },
        scripts=[
            Script(
                name="Run 2 - Seeds + Canopy (Gyro)",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="display_text", text="R2"),
                    Action(kind="set_light", color="yellow"),
                    *gyro_straight("dist_to_m02_cm", speed=45),
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=75, unit="degrees", speed=40),
                    *gyro_straight(10, speed=35, backward=True),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=75, unit="degrees", speed=40),
                    *gyro_turn(50, speed=25),
                    *gyro_straight("dist_to_m08_cm", speed=45),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=60, unit="degrees", speed=45),
                    *gyro_turn(25, speed=25),
                    *gyro_straight(12, speed=35, backward=True),
                    *gyro_turn(-25, speed=25),
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=60, unit="degrees", speed=40),
                    *gyro_straight(15, speed=30),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=Expr(kind="var", name="lift_arm_deg"), unit="degrees", speed=35),
                    Action(kind="wait", duration=0.4),
                    *gyro_straight(20, speed=35, backward=True),
                    *gyro_turn(-50, speed=25),
                    *gyro_straight(65, speed=60, backward=True),
                    Action(kind="beep", note=74, duration=0.25),
                ],
            )
        ],
    )
    programs.append(("02_run2_left_M02_M08_M09", prog_02))

    # -----------------------------------------------------------------------
    # Run 3 (Left Home): M04 Lucky Leaves + M06 Leafcutter Frenzy + M07 Humongous Fungus
    # -----------------------------------------------------------------------
    prog_03 = RobotProgram(
        name="03_BIOGLOW_Run3_M04_M06_M07",
        description="Left Launch (Closed-Loop Gyro, 100% Passive): M04 Lucky Leaves, M06 Leafcutter Frenzy, M07 Humongous Fungus.",
        hub="spike_prime",
        slot_index=3,
        hardware=ZACH_HARDWARE,
        variables={
            "dist_to_m04_cm": 32,
            "dist_to_m06_cm": 58,
            "ant_push_cm": 16,
        },
        scripts=[
            Script(
                name="Run 3 - Leaves, Ants, Fungus (Gyro)",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="display_text", text="R3"),
                    Action(kind="set_light", color="orange"),
                    *gyro_straight("dist_to_m04_cm", speed=35),
                    Action(kind="wait", duration=0.2),
                    *gyro_straight(28, speed=35, backward=True),
                    *gyro_turn(55, speed=25),
                    *gyro_straight("dist_to_m06_cm", speed=45),
                    *gyro_straight("ant_push_cm", speed=20),
                    Action(kind="wait", duration=0.3),
                    *gyro_straight(10, speed=35, backward=True),
                    *gyro_turn(30, speed=25),
                    *gyro_straight(14, speed=35),
                    *gyro_straight(22, speed=35, backward=True),
                    *gyro_turn(-85, speed=25),
                    *gyro_straight(60, speed=60, backward=True),
                    Action(kind="beep", note=76, duration=0.25),
                ],
            )
        ],
    )
    programs.append(("03_run3_left_M04_M06_M07", prog_03))

    # -----------------------------------------------------------------------
    # Run 4 (Right Home): M12 Forest Elder + M11 Window to the Past + M13 Keystone Species (Farm Dock)
    # -----------------------------------------------------------------------
    prog_04 = RobotProgram(
        name="04_BIOGLOW_Run4_M12_M11_M13",
        description="Right Launch (Closed-Loop Gyro): M12 Forest Elder, M11 Window to the Past, M13 Keystone Species @ Farm Dock.",
        hub="spike_prime",
        slot_index=4,
        hardware=ZACH_HARDWARE,
        variables={
            "dist_to_m12_cm": 30,
            "dist_to_m11_cm": 42,
            "dist_to_farm_dock_cm": 36,
        },
        scripts=[
            Script(
                name="Run 4 - Elder, Window, Keystone (Gyro)",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="display_text", text="R4"),
                    Action(kind="set_light", color="blue"),
                    *gyro_straight("dist_to_m12_cm", speed=40),
                    Action(kind="wait", duration=0.25),
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=65, unit="degrees", speed=35),
                    *gyro_straight(14, speed=35, backward=True),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=65, unit="degrees", speed=35),
                    *gyro_turn(-45, speed=25),
                    *gyro_straight("dist_to_m11_cm", speed=40),
                    Action(kind="wait", duration=0.2),
                    *gyro_straight(22, speed=30, backward=True),
                    *gyro_turn(40, speed=25),
                    *gyro_straight("dist_to_farm_dock_cm", speed=35),
                    Action(kind="wait", duration=0.35),
                    *gyro_straight(45, speed=45, backward=True),
                    Action(kind="beep", note=77, duration=0.25),
                ],
            )
        ],
    )
    programs.append(("04_run4_right_M12_M11_M13", prog_04))

    # -----------------------------------------------------------------------
    # Run 5 (Right Home): M15 Biocentric Architecture (Mine Dock) + M14 Seeds of Renewal (City Dock)
    # -----------------------------------------------------------------------
    prog_05 = RobotProgram(
        name="05_BIOGLOW_Run5_M15_M14",
        description="Right Launch (Closed-Loop Gyro, 100% Passive): M15 @ Mine Dock + M14 @ City Dock.",
        hub="spike_prime",
        slot_index=5,
        hardware=ZACH_HARDWARE,
        variables={
            "dist_to_mine_dock_cm": 34,
            "dist_to_city_dock_cm": 46,
        },
        scripts=[
            Script(
                name="Run 5 - Mine Dock M15 + City Dock M14 (Gyro)",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="display_text", text="R5"),
                    Action(kind="set_light", color="magenta"),
                    *gyro_straight("dist_to_mine_dock_cm", speed=35),
                    Action(kind="wait", duration=0.3),
                    *gyro_straight(24, speed=28, backward=True),
                    *gyro_turn(-55, speed=25),
                    *gyro_straight("dist_to_city_dock_cm", speed=40),
                    Action(
                        kind="repeat",
                        times=3,
                        body=[
                            Action(kind="drive_for", direction="backward", value=3, unit="cm"),
                            Action(kind="drive_for", direction="forward", value=3, unit="cm"),
                        ],
                    ),
                    Action(kind="wait", duration=0.3),
                    *gyro_straight(30, speed=45, backward=True),
                    Action(kind="beep", note=84, duration=0.4),
                    Action(kind="set_light", color="green"),
                ],
            )
        ],
    )
    programs.append(("05_run5_right_M15_M14", prog_05))

    return programs


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    IR_DIR.mkdir(parents=True, exist_ok=True)

    summary = []
    for slug, prog in build_all_programs():
        ir_path = IR_DIR / f"{slug}.json"
        llsp3_path = OUT_DIR / f"{slug}.llsp3"
        py_path = OUT_DIR / f"{slug}_spike.py"

        ir_path.write_text(prog.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")
        res_wb = compile_program(prog, target="llsp3", output_path=llsp3_path)
        res_py = compile_program(prog, target="spike_python", output_path=py_path)
        info = inspect_project(llsp3_path)

        assert res_wb["validation"]["valid"], f"Invalid .llsp3 for {slug}: {res_wb['validation']}"
        assert res_py["validation"]["valid"], f"Invalid .py for {slug}: {res_py['validation']}"

        summary.append(
            {
                "slug": slug,
                "slot": prog.slot_index,
                "llsp3": str(llsp3_path.name),
                "size_bytes": res_wb["size_bytes"],
                "blocks": info["stats"]["total_blocks"],
                "valid": info["valid"],
            }
        )
        print(f"OK [Slot {prog.slot_index}] {llsp3_path.name} ({res_wb['size_bytes']} B, {info['stats']['total_blocks']} blocks)")

    (OUT_DIR / "manifest_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
