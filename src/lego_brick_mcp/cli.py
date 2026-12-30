"""Unified Typer + Rich CLI for all LEGO robotics programming ecosystems (`lego-brick`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table

from .builders import build_spike_llsp3_python
from .catalog import HUBS, TARGETS, list_blocks
from .deploy import check_toolchain, run_deploy
from .inspector import (
    diff_projects,
    inspect_project,
    merge_lego_stacks,
    validate_project,
)
from .ir import HubId, RobotProgram, preset_program
from .transpiler import TargetId, compile_program, convert_project


app = typer.Typer(
    name="lego-brick",
    help="Unified CLI + MCP toolkit for all LEGO robotics programming (EV3 Classroom, SPIKE, Robot Inventor, Scratch 3.0, Pybricks, ev3dev).",
    no_args_is_help=True,
)
console = Console()


@app.command("hubs")
def cmd_hubs(as_json: bool = typer.Option(False, "--json", help="Output raw JSON.")) -> None:
    """List all supported LEGO hubs, ports, and compatible targets."""
    if as_json:
        typer.echo(json.dumps({k: v.to_dict() for k, v in HUBS.items()}, indent=2))
        return
    table = Table(title="Supported LEGO Robotics Hubs")
    table.add_column("Hub ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Motor Ports")
    table.add_column("Sensor Ports")
    table.add_column("Targets", style="green")
    for h in HUBS.values():
        table.add_row(
            h.id,
            h.name,
            ",".join(h.motor_ports),
            ",".join(h.sensor_ports),
            ", ".join(h.supported_targets),
        )
    console.print(table)


@app.command("targets")
def cmd_targets(as_json: bool = typer.Option(False, "--json", help="Output raw JSON.")) -> None:
    """List all supported output targets and file formats."""
    if as_json:
        typer.echo(json.dumps(TARGETS, indent=2))
        return
    table = Table(title="Supported LEGO Output Targets")
    table.add_column("Target", style="cyan", no_wrap=True)
    table.add_column("Ext")
    table.add_column("Hubs")
    table.add_column("Format")
    for tid, info in TARGETS.items():
        table.add_row(tid, info["extension"], info["hubs"], info["format"])
    console.print(table)


@app.command("blocks")
def cmd_blocks(
    ecosystem: Optional[str] = typer.Option(None, "--ecosystem", "-e", help="Filter ecosystem (ev3_classroom, spike_word_blocks, scratch3_ev3, scratch3_boost, scratch3_wedo2, scratch3_core)."),
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Filter category (events, motors, movement, sensors, display, light, sound, control)."),
    query: Optional[str] = typer.Option(None, "--query", "-q", help="Search substring in opcode or template."),
    as_json: bool = typer.Option(False, "--json", help="Output raw JSON."),
) -> None:
    """Search verified LEGO Scratch & Word Block opcodes."""
    results = list_blocks(ecosystem=ecosystem, category=category, query=query)
    if as_json:
        typer.echo(json.dumps(results, indent=2))
        return
    table = Table(title=f"LEGO Block Opcodes ({len(results)})")
    table.add_column("Ecosystem", style="magenta")
    table.add_column("Opcode", style="cyan")
    table.add_column("Type")
    table.add_column("Block Template")
    for b in results:
        table.add_row(b["ecosystem"], b["opcode"], b["block_type"], b["template"])
    console.print(table)


@app.command("schema")
def cmd_schema() -> None:
    """Print the JSON Schema for the unified `RobotProgram` IR."""
    typer.echo(json.dumps(RobotProgram.model_json_schema(), indent=2))


@app.command("preset")
def cmd_preset(
    preset: str = typer.Argument(..., help="Preset name: square_drive, obstacle_avoider, line_follower."),
    target: str = typer.Option("lmsp", "--target", "-t", help="Output target (lmsp, llsp3, llsp3_python, spike_python, sb3_ev3, sb3_boost, sb3_wedo2, pybricks, ev3dev)."),
    hub: str = typer.Option("ev3", "--hub", help="Target hub ID."),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file path. If omitted for text targets, prints to stdout."),
    save_ir: Optional[Path] = typer.Option(None, "--save-ir", help="Also write the intermediate RobotProgram IR JSON."),
) -> None:
    """Generate a ready-to-run LEGO robotics preset project."""
    prog = preset_program(preset, hub=hub)  # type: ignore[arg-type]
    if save_ir:
        save_ir.parent.mkdir(parents=True, exist_ok=True)
        save_ir.write_text(prog.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")

    ext = TARGETS[target]["extension"]
    out_path = output
    if out_path is None and ext != ".py":
        out_path = Path(f"{prog.name}{ext}")

    res = compile_program(prog, target=target, output_path=out_path)  # type: ignore[arg-type]
    if res["output_path"]:
        console.print(f"[green]Built[/green] {res['output_path']} ({res['size_bytes']} bytes, target={target}, hub={hub})")
    elif res["code"]:
        typer.echo(res["code"])


@app.command("build")
def cmd_build(
    ir_file: Path = typer.Argument(..., exists=True, readable=True, help="Path to RobotProgram IR JSON file."),
    target: str = typer.Option("lmsp", "--target", "-t", help="Target format."),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Destination output file path."),
    hub: Optional[str] = typer.Option(None, "--hub", help="Override hub ID in IR."),
) -> None:
    """Compile a RobotProgram IR JSON file into any LEGO target."""
    data = json.loads(ir_file.read_text(encoding="utf-8"))
    if hub:
        data["hub"] = hub
    prog = RobotProgram.model_validate(data)
    res = compile_program(prog, target=target, output_path=output)  # type: ignore[arg-type]
    if res["output_path"]:
        val = res["validation"] or {}
        status = "[green]VALID[/green]" if val.get("valid", True) else "[red]INVALID[/red]"
        console.print(f"{status} {res['output_path']} ({res['size_bytes']} bytes, target={target})")
    elif res["code"]:
        typer.echo(res["code"])


@app.command("pack-spike-py")
def cmd_pack_spike_py(
    python_file: Path = typer.Argument(..., exists=True, readable=True, help="Path to SPIKE App 3 Python (.py) file."),
    output: Path = typer.Option(..., "--output", "-o", help="Destination .llsp3 file path."),
    name: Optional[str] = typer.Option(None, "--name", help="Project display name."),
    hub: str = typer.Option("spike_prime", "--hub", help="Hub ID (spike_prime, spike_essential, robot_inventor)."),
    slot: int = typer.Option(0, "--slot", min=0, max=19, help="Hub slot index (0-19)."),
) -> None:
    """Package a SPIKE App 3 Python file into an official `.llsp3` project archive."""
    code = python_file.read_text(encoding="utf-8")
    prog = RobotProgram(name=name or python_file.stem, hub=hub, slot_index=slot)  # type: ignore[arg-type]
    data = build_spike_llsp3_python(prog, python_code=code)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    console.print(f"[green]Packaged[/green] {output} ({len(data)} bytes)")


@app.command("inspect")
def cmd_inspect(
    file: Path = typer.Argument(..., exists=True, readable=True, help="LEGO project file (.lmsp, .llsp3, .llsp, .sb3, .py, .json)."),
    as_json: bool = typer.Option(False, "--json", help="Output raw JSON."),
) -> None:
    """Inspect, validate, and decompile any LEGO project file."""
    info = inspect_project(file)
    if as_json:
        typer.echo(json.dumps(info, indent=2))
        return
    status = "[green]VALID[/green]" if info.get("valid") else "[red]INVALID[/red]"
    console.print(f"[bold]{info['path']}[/bold]  format=[cyan]{info['format']}[/cyan]  status={status}")
    if info.get("extensions"):
        console.print(f"Extensions: {', '.join(info['extensions'])}")
    if info.get("variables"):
        console.print(f"Variables: {', '.join(info['variables'])}")
    if info.get("stats"):
        console.print(f"Stats: {info['stats']}")
    if info.get("errors"):
        console.print(f"[red]Errors:[/red] {info['errors']}")
    code_or_pseudo = info.get("pseudocode") or info.get("python_code")
    if code_or_pseudo:
        lang = "python" if "python" in info["format"] else "text"
        console.print(Syntax(code_or_pseudo, lang, theme="monokai", line_numbers=True))


@app.command("validate")
def cmd_validate(
    file: Path = typer.Argument(..., exists=True, readable=True, help="LEGO project file to validate."),
    as_json: bool = typer.Option(False, "--json", help="Output raw JSON."),
) -> None:
    """Validate structural integrity of any LEGO project file."""
    res = validate_project(file)
    if as_json:
        typer.echo(json.dumps(res, indent=2))
    else:
        status = "[green]VALID[/green]" if res["valid"] else "[red]INVALID[/red]"
        console.print(f"{status} {res['path']} ({res['format']}) stats={res.get('stats')}")
        for err in res["errors"]:
            console.print(f"  [red]ERROR:[/red] {err}")
        for warn in res["warnings"]:
            console.print(f"  [yellow]WARN:[/yellow] {warn}")
    if not res["valid"]:
        raise typer.Exit(code=1)


@app.command("convert")
def cmd_convert(
    input_file: Path = typer.Argument(..., exists=True, readable=True, help="Input project (.lmsp, .llsp3, .sb3, .json)."),
    target: str = typer.Option(..., "--target", "-t", help="Destination target format."),
    output: Path = typer.Option(..., "--output", "-o", help="Output file path."),
    hub: Optional[str] = typer.Option(None, "--hub", help="Optional target hub override."),
) -> None:
    """Convert a LEGO project across ecosystems (e.g. EV3 .lmsp -> SPIKE .llsp3 or Pybricks .py)."""
    res = convert_project(input_file, target=target, output_path=output, hub=hub)  # type: ignore[arg-type]
    console.print(
        f"[green]Converted[/green] {input_file} -> {res['output_path']} "
        f"(target={target}, hub={res['hub']}, {res['size_bytes']} bytes)"
    )


@app.command("diff")
def cmd_diff(
    file_a: Path = typer.Argument(..., exists=True, readable=True),
    file_b: Path = typer.Argument(..., exists=True, readable=True),
) -> None:
    """Show a unified diff of decompiled blocks/code between two LEGO projects."""
    d = diff_projects(file_a, file_b)
    if not d:
        console.print("[green]No differences found.[/green]")
    else:
        typer.echo(d)


@app.command("merge")
def cmd_merge(
    source: Path = typer.Argument(..., exists=True, readable=True, help="Source .lmsp / .llsp3 / .sb3 project."),
    target: Path = typer.Argument(..., exists=True, readable=True, help="Target .lmsp / .llsp3 / .sb3 project."),
    output: Path = typer.Option(..., "--output", "-o", help="Output merged file path."),
    stacks: Optional[str] = typer.Option(None, "--stacks", "-s", help="Comma-separated 1-indexed stack numbers to copy (default: all)."),
) -> None:
    """Merge block stacks, My Blocks, variables, and lists from one LEGO project into another."""
    indices = [int(x.strip()) for x in stacks.split(",") if x.strip()] if stacks else None
    res = merge_lego_stacks(source, target, output, stack_indices=indices)
    console.print(
        f"[green]Merged[/green] {res['merged_stacks']} stack(s) ({res['copied_blocks']} blocks) -> {res['output_path']}"
    )


@app.command("deploy")
def cmd_deploy(
    file: Path = typer.Argument(..., exists=True, readable=True, help="LEGO project or script to deploy."),
    method: str = typer.Option("auto", "--method", "-m", help="auto, pybricks, ev3dev, ev3_classroom, spike_app, scratch_link."),
    host: str = typer.Option("robot@ev3dev.local", "--host", help="SSH host for ev3dev deployment."),
    connection: str = typer.Option("ble", "--connection", help="Pybricks connection type: ble or usb."),
    hub_name: Optional[str] = typer.Option(None, "--hub-name", help="Optional BLE hub name for pybricksdev."),
    execute: bool = typer.Option(False, "--execute", help="Execute the deploy command immediately (requires hardware attached)."),
    as_json: bool = typer.Option(False, "--json", help="Output raw JSON."),
) -> None:
    """Show deployment plan/commands for a LEGO project, or execute Pybricks/ev3dev upload."""
    plan = run_deploy(
        file,
        method=method,
        host=host,
        connection=connection,
        hub_name=hub_name,
        execute=execute,
    )
    plan["toolchain"] = check_toolchain()
    if as_json:
        typer.echo(json.dumps(plan, indent=2))
        return
    console.print(f"[bold]Method:[/bold] [cyan]{plan['method']}[/cyan]")
    if plan.get("shell_preview"):
        console.print(f"[bold]Command:[/bold] {plan['shell_preview']}")
    if plan.get("notes"):
        console.print(f"[bold]Notes:[/bold] {plan['notes']}")
    if plan.get("install_hint") and not plan.get("installed"):
        console.print(f"[yellow]Install:[/yellow] {plan['install_hint']}")
    if plan.get("error"):
        console.print(f"[red]Error:[/red] {plan['error']}")
        raise typer.Exit(code=1)


@app.command("mcp")
def cmd_mcp() -> None:
    """Start the `lego-brick-mcp` FastMCP server over stdio."""
    from .server import main as run_mcp

    run_mcp()


if __name__ == "__main__":
    app()
