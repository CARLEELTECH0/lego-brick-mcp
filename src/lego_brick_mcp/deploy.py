"""Deployment and hardware-connection helpers for LEGO hubs.

Covers:
- Pybricks BLE/USB flashing & running via `pybricksdev`
- ev3dev SSH/SCP deployment to EV3 Linux
- LEGO EV3 Classroom / SPIKE App 3 / MIT Scratch 3.0 + Scratch Link guides
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


def check_toolchain() -> dict[str, Any]:
    """Check which optional LEGO hardware deployment CLI tools are installed locally."""
    return {
        "pybricksdev": shutil.which("pybricksdev"),
        "ssh": shutil.which("ssh"),
        "scp": shutil.which("scp"),
        "python3": shutil.which("python3"),
    }


def build_deploy_plan(
    file_path: str | Path,
    method: str = "auto",
    *,
    host: str = "robot@ev3dev.local",
    connection: str = "ble",
    hub_name: str | None = None,
) -> dict[str, Any]:
    """Build exact, ready-to-run deployment commands or instructions for a LEGO project file."""
    p = Path(file_path)
    ext = p.suffix.lower()

    if method == "auto":
        if ext == ".lmsp":
            method = "ev3_classroom"
        elif ext in (".llsp3", ".llsp"):
            method = "spike_app"
        elif ext == ".sb3":
            method = "scratch_link"
        elif ext == ".py":
            from .inspector import validate_python_lego_script

            text = p.read_text(encoding="utf-8") if p.exists() else ""
            eco = validate_python_lego_script(text).get("ecosystem")
            if eco == "pybricks":
                method = "pybricks"
            elif eco == "ev3dev":
                method = "ev3dev"
            else:
                method = "spike_app"

    if method == "pybricks":
        cmd = ["pybricksdev", "run", connection]
        if hub_name:
            cmd.extend(["--name", hub_name])
        cmd.append(str(p))
        return {
            "method": "pybricks",
            "automated": True,
            "installed": shutil.which("pybricksdev") is not None,
            "commands": [cmd],
            "shell_preview": " ".join(cmd),
            "install_hint": "pip install 'lego-brick-mcp[pybricks]'  # installs pybricksdev",
            "notes": "Put your Pybricks hub in Bluetooth/USB ready mode (blinking blue light), then run the command.",
        }

    if method == "ev3dev":
        remote_file = f"~/{p.name}"
        scp_cmd = ["scp", str(p), f"{host}:{remote_file}"]
        ssh_cmd = ["ssh", host, f"chmod +x {remote_file} && python3 {remote_file}"]
        return {
            "method": "ev3dev",
            "automated": True,
            "installed": shutil.which("scp") is not None and shutil.which("ssh") is not None,
            "commands": [scp_cmd, ssh_cmd],
            "shell_preview": f"{' '.join(scp_cmd)} && {' '.join(ssh_cmd)}",
            "notes": "Default ev3dev credentials: user 'robot', password 'maker' over USB/Wi-Fi/Bluetooth.",
        }

    if method == "ev3_classroom":
        return {
            "method": "ev3_classroom",
            "automated": False,
            "commands": [],
            "notes": f"Open '{p}' in the LEGO MINDSTORMS Education EV3 Classroom app, connect your EV3 brick via USB/Bluetooth, and click Download & Run.",
        }

    if method == "spike_app":
        return {
            "method": "spike_app",
            "automated": False,
            "commands": [],
            "notes": f"Open '{p}' in the LEGO Education SPIKE App 3 (or Robot Inventor app), connect your hub via USB/Bluetooth, choose a slot (0-19), and press Play.",
        }

    if method == "scratch_link":
        return {
            "method": "scratch_link",
            "automated": False,
            "commands": [],
            "notes": f"Start Scratch Link on your computer, open '{p}' in MIT Scratch 3.0 or TurboWarp, pair your EV3/BOOST/WeDo 2.0 hub over Bluetooth, and click the Green Flag.",
        }

    raise ValueError(f"Unknown deploy method '{method}'. Valid: auto, pybricks, ev3dev, ev3_classroom, spike_app, scratch_link")


def run_deploy(
    file_path: str | Path,
    method: str = "auto",
    *,
    host: str = "robot@ev3dev.local",
    connection: str = "ble",
    hub_name: str | None = None,
    execute: bool = False,
) -> dict[str, Any]:
    """Return a deployment plan, and optionally execute the CLI commands if `execute=True`."""
    plan = build_deploy_plan(file_path, method=method, host=host, connection=connection, hub_name=hub_name)
    if not execute:
        plan["executed"] = False
        return plan

    if not plan.get("automated"):
        plan["executed"] = False
        return plan

    if not plan.get("installed"):
        plan["executed"] = False
        plan["error"] = f"Required CLI tool for '{plan['method']}' is not installed on PATH."
        return plan

    outputs = []
    for cmd in plan["commands"]:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        outputs.append({"cmd": cmd, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr})
        if proc.returncode != 0:
            plan["executed"] = True
            plan["success"] = False
            plan["outputs"] = outputs
            return plan

    plan["executed"] = True
    plan["success"] = True
    plan["outputs"] = outputs
    return plan
