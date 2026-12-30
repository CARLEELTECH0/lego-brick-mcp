# `lego-brick-mcp` — Unified MCP Server & CLI for All LEGO Robotics Programming

A single Python package providing both a **Model Context Protocol (MCP) server** (`lego-brick-mcp`) and a **CLI** (`lego-brick`) covering every major LEGO robotics programming ecosystem:

| Target ID | Format | Ecosystems / Hubs | How It Runs |
|---|---|---|---|
| `lmsp` | `.lmsp` | LEGO MINDSTORMS EV3 Classroom (Word Blocks) | Open in EV3 Classroom & download to EV3 Brick |
| `llsp3` | `.llsp3` | LEGO Education SPIKE Prime, SPIKE Essential, MINDSTORMS Robot Inventor (Word Blocks) | Open in SPIKE App 3 & download to Hub |
| `llsp3_python` | `.llsp3` | SPIKE Prime / Essential / Robot Inventor (Python Project) | Open in SPIKE App 3 (Python mode) & run on Hub |
| `spike_python` | `.py` | SPIKE App 3 async `runloop` MicroPython | Paste in SPIKE App 3 or pack via `pack-spike-py` |
| `sb3_ev3` | `.sb3` | MIT Scratch 3.0 + LEGO MINDSTORMS EV3 extension | Open in Scratch 3.0 / TurboWarp + Scratch Link |
| `sb3_boost` | `.sb3` | MIT Scratch 3.0 + LEGO BOOST extension | Open in Scratch 3.0 / TurboWarp + Scratch Link |
| `sb3_wedo2` | `.sb3` | MIT Scratch 3.0 + LEGO WeDo 2.0 extension | Open in Scratch 3.0 / TurboWarp + Scratch Link |
| `pybricks` | `.py` | EV3, SPIKE Prime/Essential, Robot Inventor, Technic Hub, City Hub, BOOST Move Hub | Flash/run directly over BLE/USB via `pybricksdev` |
| `ev3dev` | `.py` | LEGO MINDSTORMS EV3 running ev3dev Linux (`ev3dev2`) | Deploy & execute via SCP/SSH |

## Features

- **Unified Robot IR (`RobotProgram`)**: Write a robot program once in JSON (motors, DriveBase, sensors, loops, conditionals, variables, lists, My Blocks) and compile it to **any** of the 9 LEGO targets.
- **Cross-Ecosystem Transpiler**: Convert existing `.lmsp` (EV3 Classroom) projects directly into `.llsp3` (SPIKE Prime), `pybricks` MicroPython, `ev3dev2` Python, or Scratch 3.0 `.sb3`.
- **Inspect, Decompile, Diff & Merge**: Decompile `.lmsp`, `.llsp3`, and `.sb3` archives to readable pseudocode, run structural validation, diff two LEGO projects, and merge block stacks / My Blocks / variables across projects.
- **Hardware Deploy Helpers**: Auto-generate (and optionally run) `pybricksdev` BLE/USB commands or `ev3dev` SCP/SSH commands.
- **Full MCP Server (FastMCP)**: 13 tools, 4 resources (`lego://hubs`, `lego://targets`, `lego://blocks/{ecosystem}`, `lego://schema/robot-program`), and a guided prompt template.

## Installation

```bash
git clone https://github.com/CARLEELTECH0/lego-brick-mcp.git
cd lego-brick-mcp
uv sync --extra dev
# Optional: enable direct Pybricks BLE/USB flashing via pybricksdev
# uv sync --extra pybricks
```

## CLI Usage (`lego-brick`)

```bash
# Discover hubs, targets, and verified LEGO block opcodes
uv run lego-brick hubs
uv run lego-brick targets
uv run lego-brick blocks --ecosystem ev3_classroom --query ultrasonic

# Build a ready-to-run preset
uv run lego-brick preset obstacle_avoider --hub ev3 --target lmsp -o out/avoider.lmsp
uv run lego-brick preset square_drive --hub spike_prime --target llsp3 -o out/square.llsp3
uv run lego-brick preset line_follower --hub technic --target pybricks -o out/line.py

# Build from a RobotProgram IR JSON file
uv run lego-brick build examples/obstacle_avoider.json --target lmsp -o out/avoider.lmsp
uv run lego-brick build examples/spike_square_drive.json --target llsp3 -o out/spike_square.llsp3

# Inspect, validate, diff, and merge LEGO projects
uv run lego-brick inspect out/avoider.lmsp
uv run lego-brick validate out/avoider.lmsp
uv run lego-brick diff out/avoider.lmsp out/spike_square.llsp3
uv run lego-brick merge out/avoider.lmsp out/spike_square.llsp3 -o out/merged.llsp3

# Convert across ecosystems (e.g. EV3 Classroom .lmsp -> Pybricks .py or SPIKE .llsp3)
uv run lego-brick convert out/avoider.lmsp --target pybricks --hub ev3 -o out/avoider_pybricks.py
uv run lego-brick convert out/avoider.lmsp --target llsp3 --hub spike_prime -o out/avoider_spike.llsp3

# Deploy plan (or --execute with a hub connected)
uv run lego-brick deploy out/avoider_pybricks.py
```

## MCP Client Configuration

Add `lego-brick-mcp` to Claude Desktop, Cursor, VS Code, or Antigravity MCP config:

```json
{
  "mcpServers": {
    "lego-brick": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/lego-brick-mcp", "lego-brick-mcp"]
    }
  }
}
```

Or launch via the CLI:

```bash
uv run lego-brick mcp
```

## Running Tests

```bash
uv run pytest
```
