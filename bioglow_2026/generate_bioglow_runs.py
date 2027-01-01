"""Generate all 6 ready-to-open LEGO SPIKE App 3 Scratch Word Blocks (.llsp3) programs
for the 2026-2027 FLL BIOGLOW (Founders Edition) Robot Game, tuned for the
Zachary Trautwein SPIKE Prime FLL Robot (56mm small wheels, 2 drive motors A+B,
2 large attachment motors C & D, 2 color sensors E & F, built-in 6-axis Gyro/IMU).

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
    Procedure,
    RobotProgram,
    Script,
    SensorConfig,
    Trigger,
)
from lego_brick_mcp.transpiler import compile_program


OUT_DIR = Path(__file__).resolve().parent / "programs"
IR_DIR = Path(__file__).resolve().parent / "ir"

# Zachary Trautwein SPIKE Prime FLL Robot standard hardware layout:
# - Drive Motors: A (Left), B (Right), 56 mm small SPIKE wheels (~17.6 cm / rotation), ~112 mm axle track
# - Attachment Motors: C (Front Large Motor), D (Back Large Motor)
# - Color Sensors: E (Left), F (Right)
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


def gyro_turn_proc(name: str = "gyro_turn_right", direction: str = "right") -> Procedure:
    """Reusable Scratch My Block: turn in place using the SPIKE Prime Hub's built-in Yaw Gyro."""
    steer = 100 if direction == "right" else -100
    op = ">" if direction == "right" else "<"
    return Procedure(
        name=name,
        params=["target_angle"],
        actions=[
            Action(kind="reset_gyro"),
            Action(kind="start_driving", steering=steer),
            Action(
                kind="wait_until",
                condition=Expr(
                    kind="binary",
                    op=op,
                    left=Expr(kind="sensor", sensor_type="gyro", metric="angle"),
                    right=Expr(kind="var", name="turn_deg"),
                ),
            ),
            Action(kind="stop_driving"),
        ],
    )


def build_all_programs() -> list[tuple[str, RobotProgram]]:
    programs: list[tuple[str, RobotProgram]] = []

    # -----------------------------------------------------------------------
    # 00: Calibration & Gyro Test (Slot 0)
    # -----------------------------------------------------------------------
    prog_00 = RobotProgram(
        name="00_BIOGLOW_Calibration",
        description="Verify wheel ports A+B, 56mm wheel distance (30cm test), 90-deg gyro turn, and Port C attachment motor.",
        hub="spike_prime",
        slot_index=0,
        hardware=ZACH_HARDWARE,
        variables={"test_cm": 30, "turn_deg": 88},
        scripts=[
            Script(
                name="Calibrate Straight + Turn + Attachment",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="set_drive_speed", speed=40),
                    Action(kind="display_text", text="CAL"),
                    Action(kind="set_light", color="cyan"),
                    Action(kind="reset_gyro"),
                    # 1. Drive exactly 30 cm — measure with ruler on mat!
                    Action(kind="drive_for", direction="forward", value=30, unit="cm"),
                    Action(kind="wait", duration=0.5),
                    Action(kind="beep", note=60, duration=0.2),
                    # 2. 90-degree right turn test (adjust axle_track or angle if slightly over/under)
                    Action(kind="turn_degrees", direction="right", angle=90),
                    Action(kind="wait", duration=0.5),
                    # 3. Test Front Large Attachment Motor (Port C) up/down 90 deg
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=90, unit="degrees", speed=40),
                    Action(kind="wait", duration=0.3),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=90, unit="degrees", speed=40),
                    Action(kind="beep", note=72, duration=0.3),
                    Action(kind="set_light", color="green"),
                    Action(kind="stop_driving"),
                ],
            )
        ],
    )
    programs.append(("00_calibration_gyro", prog_00))

    # -----------------------------------------------------------------------
    # Run 1 (Left/Red Launch): M03 Flip the Rock + M05 Reaching Roots + M01 Drone Survey
    # 100% PASSIVE attachment! (70-80 pts, ~18s)
    # -----------------------------------------------------------------------
    prog_01 = RobotProgram(
        name="01_BIOGLOW_Run1_M03_M05_M01",
        description="Left Launch (100% Passive Front Pusher + Protruding Axle + Side Flick): M03 Flip the Rock, M05 Reaching Roots, M01 Drone Survey.",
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
                name="Run 1 - Left Quick Wins (Passive)",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="set_drive_speed", speed=45),
                    Action(kind="display_text", text="R1"),
                    Action(kind="set_light", color="green"),
                    Action(kind="reset_gyro"),
                    # --- M03: Flip the Rock (protruding axle pushes research flag down) ---
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m03_cm"), unit="cm"),
                    Action(kind="wait", duration=0.2),
                    Action(kind="drive_for", direction="backward", value=12, unit="cm"),
                    # --- M05: Reaching Roots (fast rotational flick extends plant root fully) ---
                    Action(kind="turn_degrees", direction="right", angle=42),
                    Action(kind="set_drive_speed", speed=65),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m05_cm"), unit="cm"),
                    Action(kind="turn_degrees", direction="left", angle=35),
                    Action(kind="drive_for", direction="backward", value=18, unit="cm"),
                    # --- M01: Drone Survey (square/align along left wall, push red Scan Marker under LiDAR) ---
                    Action(kind="set_drive_speed", speed=40),
                    Action(kind="turn_degrees", direction="left", angle=7),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m01_cm"), unit="cm"),
                    Action(kind="set_drive_speed", speed=30),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="m01_push_cm"), unit="cm"),
                    Action(kind="wait", duration=0.2),
                    # Return cleanly to Left Home (clear of M01 No-Equipment Constraint!)
                    Action(kind="set_drive_speed", speed=60),
                    Action(kind="drive_for", direction="backward", value=75, unit="cm"),
                    Action(kind="beep", note=72, duration=0.25),
                    Action(kind="stop_driving"),
                ],
            )
        ],
    )
    programs.append(("01_run1_left_M03_M05_M01", prog_01))

    # -----------------------------------------------------------------------
    # Run 2 (Left/Red Launch): M02 Exploding Seeds + M08 Tangled + M09 Research Platform
    # Passive Seed Basket + Front Large Motor (Port C) Dual-Beam Lift Arm (90 pts + 4 Seeds!)
    # -----------------------------------------------------------------------
    prog_02 = RobotProgram(
        name="02_BIOGLOW_Run2_M02_M08_M09",
        description="Left Launch (Seed Basket + Port C Lift Fork): M02 Exploding Seeds, M08 Tangled, M09 Research Platform (collects 4 Seeds).",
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
                name="Run 2 - Seeds + Canopy",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="set_drive_speed", speed=45),
                    Action(kind="display_text", text="R2"),
                    Action(kind="set_light", color="yellow"),
                    Action(kind="reset_gyro"),
                    # --- M02: Exploding Seeds (approach stalk, lower fork to release 3 seeds into basket) ---
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m02_cm"), unit="cm"),
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=75, unit="degrees", speed=40),
                    Action(kind="drive_for", direction="backward", value=10, unit="cm"),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=75, unit="degrees", speed=40),
                    # --- M08: Tangled (lift vine off hook and sweep slightly toward Blue Home so it won't block M09) ---
                    Action(kind="turn_degrees", direction="right", angle=50),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m08_cm"), unit="cm"),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=60, unit="degrees", speed=45),
                    Action(kind="turn_degrees", direction="right", angle=25),
                    Action(kind="drive_for", direction="backward", value=12, unit="cm"),
                    # --- M09: Research Platform (dual-beam fork lifts platform fully to deploy Camera Trap + drop Seed) ---
                    Action(kind="turn_degrees", direction="left", angle=25),
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=60, unit="degrees", speed=40),
                    Action(kind="set_drive_speed", speed=30),
                    Action(kind="drive_for", direction="forward", value=15, unit="cm"),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=Expr(kind="var", name="lift_arm_deg"), unit="degrees", speed=35),
                    Action(kind="wait", duration=0.4),
                    # Back away smoothly so equipment is clear (No-Equipment Constraint) & carry Seeds Home!
                    Action(kind="drive_for", direction="backward", value=20, unit="cm"),
                    Action(kind="turn_degrees", direction="left", angle=50),
                    Action(kind="set_drive_speed", speed=60),
                    Action(kind="drive_for", direction="backward", value=65, unit="cm"),
                    Action(kind="beep", note=74, duration=0.25),
                    Action(kind="stop_driving"),
                ],
            )
        ],
    )
    programs.append(("02_run2_left_M02_M08_M09", prog_02))

    # -----------------------------------------------------------------------
    # Run 3 (Left/Red Launch): M04 Lucky Leaves + M06 Leafcutter Frenzy + M07 Humongous Fungus
    # 100% PASSIVE adjustable 2-prong fork + slow-push ant hood + side hook (90-100 pts)
    # -----------------------------------------------------------------------
    prog_03 = RobotProgram(
        name="03_BIOGLOW_Run3_M04_M06_M07",
        description="Left Launch (100% Passive Adjustable Fork + Ant Roof Hood + Fungus Hook): M04 Lucky Leaves, M06 Leafcutter Frenzy, M07 Humongous Fungus.",
        hub="spike_prime",
        slot_index=3,
        hardware=ZACH_HARDWARE,
        variables={
            "dist_to_m04_cm": 32,
            "dist_to_m06_cm": 58,
            "ant_push_cm": 16,
            "ant_speed_pct": 20,
        },
        scripts=[
            Script(
                name="Run 3 - Leaves, Ants, Fungus (Passive)",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="set_drive_speed", speed=35),
                    Action(kind="display_text", text="R3"),
                    Action(kind="set_light", color="orange"),
                    Action(kind="reset_gyro"),
                    # --- M04: Lucky Leaves (snap 2 axle prongs to skip katydid slot before launch!) ---
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m04_cm"), unit="cm"),
                    Action(kind="wait", duration=0.2),
                    # Gentle reverse carries both leaves out of nest while leaving katydid untouched!
                    Action(kind="drive_for", direction="backward", value=28, unit="cm"),
                    # --- M06: Leafcutter Frenzy (VERY SLOW push with passive roof hood keeps all 4 leaves in nest) ---
                    Action(kind="turn_degrees", direction="right", angle=55),
                    Action(kind="set_drive_speed", speed=45),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m06_cm"), unit="cm"),
                    Action(kind="set_drive_speed", speed=Expr(kind="var", name="ant_speed_pct")),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="ant_push_cm"), unit="cm"),
                    Action(kind="wait", duration=0.3),
                    # --- M07: Humongous Fungus (side-hook pull extends mycelium completely) ---
                    Action(kind="set_drive_speed", speed=35),
                    Action(kind="drive_for", direction="backward", value=10, unit="cm"),
                    Action(kind="turn_degrees", direction="right", angle=30),
                    Action(kind="drive_for", direction="forward", value=14, unit="cm"),
                    Action(kind="drive_for", direction="backward", value=22, unit="cm"),
                    # Cross to Right/Blue Home or back to Left Home
                    Action(kind="set_drive_speed", speed=60),
                    Action(kind="turn_degrees", direction="left", angle=85),
                    Action(kind="drive_for", direction="backward", value=60, unit="cm"),
                    Action(kind="beep", note=76, duration=0.25),
                    Action(kind="stop_driving"),
                ],
            )
        ],
    )
    programs.append(("03_run3_left_M04_M06_M07", prog_03))

    # -----------------------------------------------------------------------
    # Run 4 (Right/Blue Launch): M12 Forest Elder + M11 Window to the Past + M13 Keystone Species (Farm Dock)
    # Passive Wedge Ramp + Root-Cover Pull Latch + Bottom-Drop Keystone Box (80 pts, avoids M10!)
    # -----------------------------------------------------------------------
    prog_04 = RobotProgram(
        name="04_BIOGLOW_Run4_M12_M11_M13",
        description="Right Launch (Passive Wedge Ramp + Pull Latch + Keystone Dropper): M12 Forest Elder, M11 Window to the Past, M13 Keystone Species (Farm Dock).",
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
                name="Run 4 - Elder, Window, Keystone",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="set_drive_speed", speed=40),
                    Action(kind="display_text", text="R4"),
                    Action(kind="set_light", color="blue"),
                    Action(kind="reset_gyro"),
                    # --- M12: Forest Elder (wall-aligned passive wedge slides under Cane & lifts against tree) ---
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m12_cm"), unit="cm"),
                    Action(kind="wait", duration=0.25),
                    # Optional Port C hook places Support Tie around post
                    Action(kind="motor_run_for", port="C", direction="clockwise", value=65, unit="degrees", speed=35),
                    Action(kind="drive_for", direction="backward", value=14, unit="cm"),
                    Action(kind="motor_run_for", port="C", direction="counterclockwise", value=65, unit="degrees", speed=35),
                    # --- M11: Window to the Past (approach from right, passive latch hooks Root Cover, reverse pulls it down!) ---
                    Action(kind="turn_degrees", direction="left", angle=45),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_m11_cm"), unit="cm"),
                    Action(kind="wait", duration=0.2),
                    Action(kind="set_drive_speed", speed=30),
                    Action(kind="drive_for", direction="backward", value=22, unit="cm"),
                    # --- M13: Keystone Species placed at Farm Dock (bump opens bottom trapdoor, drops Bag-20 block cleanly!) ---
                    Action(kind="set_drive_speed", speed=35),
                    Action(kind="turn_degrees", direction="right", angle=40),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_farm_dock_cm"), unit="cm"),
                    Action(kind="wait", duration=0.35),
                    # Back out cleanly — stay wide of M10 Spider/Snail Habitats (+20 free pts!)
                    Action(kind="drive_for", direction="backward", value=45, unit="cm"),
                    Action(kind="beep", note=77, duration=0.25),
                    Action(kind="stop_driving"),
                ],
            )
        ],
    )
    programs.append(("04_run4_right_M12_M11_M13", prog_04))

    # -----------------------------------------------------------------------
    # Run 5 (Right/Blue Launch): M15 Biocentric Architecture (Mine Dock) + M14 Seeds of Renewal (City Dock)
    # 100% PASSIVE Inclined Canopy Ramp + Hatch Tooth + Skylight Hook + Seed Dropper Basket (80 pts!)
    # -----------------------------------------------------------------------
    prog_05 = RobotProgram(
        name="05_BIOGLOW_Run5_M15_M14",
        description="Right Launch (100% Passive Canopy Ramp + Hatch Pusher + Skylight Hook + Seed Basket): M15 at Mine Dock (40 pts) & M14 at City Dock (40 pts).",
        hub="spike_prime",
        slot_index=5,
        hardware=ZACH_HARDWARE,
        variables={
            "dist_to_mine_dock_cm": 34,
            "dist_to_city_dock_cm": 46,
        },
        scripts=[
            Script(
                name="Run 5 - Mine Dock M15 + City Dock M14",
                trigger=Trigger(kind="program_start"),
                actions=[
                    Action(kind="set_drive_motors", left_port="A", right_port="B"),
                    Action(kind="set_drive_speed", speed=35),
                    Action(kind="display_text", text="R5"),
                    Action(kind="set_light", color="magenta"),
                    Action(kind="reset_gyro"),
                    # --- M15: Biocentric Architecture at Mine Dock ---
                    # Forward push: inclined ramp raises Nesting Canopy (+10 +10 Mine Bonus) + front tooth opens Compost Hatch (+10)
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_mine_dock_cm"), unit="cm"),
                    Action(kind="wait", duration=0.3),
                    # Reverse pulls Garden Skylight completely in (+10) via passive hook, and clears model (No-Equipment Constraint!)
                    Action(kind="set_drive_speed", speed=28),
                    Action(kind="drive_for", direction="backward", value=24, unit="cm"),
                    # --- M14: Seeds of Renewal at City Dock ---
                    # Drive into City Dock to trigger tall bottom-opening Seed Basket
                    Action(kind="set_drive_speed", speed=40),
                    Action(kind="turn_degrees", direction="left", angle=55),
                    Action(kind="drive_for", direction="forward", value=Expr(kind="var", name="dist_to_city_dock_cm"), unit="cm"),
                    # Gentle wiggle settles all 4 seeds down onto the mat (4 x 10 = 40 pts!)
                    Action(
                        kind="repeat",
                        times=3,
                        body=[
                            Action(kind="drive_for", direction="backward", value=3, unit="cm"),
                            Action(kind="drive_for", direction="forward", value=3, unit="cm"),
                        ],
                    ),
                    Action(kind="wait", duration=0.3),
                    Action(kind="drive_for", direction="backward", value=30, unit="cm"),
                    Action(kind="beep", note=84, duration=0.4),
                    Action(kind="set_light", color="green"),
                    Action(kind="stop_driving"),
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
