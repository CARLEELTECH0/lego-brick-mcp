"""Unified inspector, validator, decompiler, differ, and stack merger for all LEGO project files.

Supports `.lmsp` (EV3 Classroom), `.llsp3`/`.llsp` (SPIKE / Robot Inventor Word Blocks & Python),
`.sb3` (MIT Scratch 3.0), `.py` (Pybricks / ev3dev / SPIKE Python), and `.json` (RobotProgram IR).
"""

from __future__ import annotations

import ast
import copy
import difflib
import io
import json
import zipfile
from pathlib import Path
from typing import Any

from .catalog import (
    BLOCKS_BY_OPCODE,
    EV3_CODE_TO_COMPARATOR,
    EV3_OUTPUT_CODE_TO_PORT,
)
from .ir import RobotProgram
from .sb3_core import validate_sb3_bytes


def _load_archive_components(path: Path) -> dict[str, Any]:
    """Read a LEGO ZIP project (.lmsp, .llsp3, .llsp, .sb3) into structured components."""
    raw = path.read_bytes()
    ext = path.suffix.lower()

    if ext == ".sb3":
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            pj = json.loads(zf.read("project.json").decode("utf-8"))
        return {
            "format": "sb3",
            "manifest": None,
            "sb3_bytes": raw,
            "project_json": pj,
            "python_code": None,
        }

    if ext in (".lmsp", ".llsp3", ".llsp"):
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            names = set(zf.namelist())
            manifest = json.loads(zf.read("manifest.json").decode("utf-8")) if "manifest.json" in names else {}
            if manifest.get("type") == "python" or "projectbody.json" in names:
                body = json.loads(zf.read("projectbody.json").decode("utf-8"))
                return {
                    "format": f"{ext.lstrip('.')}_python",
                    "manifest": manifest,
                    "sb3_bytes": None,
                    "project_json": None,
                    "python_code": body.get("main", ""),
                }
            sb3_bytes = zf.read("scratch.sb3")
            with zipfile.ZipFile(io.BytesIO(sb3_bytes), "r") as sf:
                pj = json.loads(sf.read("project.json").decode("utf-8"))
            return {
                "format": ext.lstrip("."),
                "manifest": manifest,
                "sb3_bytes": sb3_bytes,
                "project_json": pj,
                "python_code": None,
            }

    raise ValueError(f"Unsupported LEGO archive extension '{ext}' for {path}")


def _resolve_field_value(opcode: str, field_name: str, raw_val: Any) -> str:
    val = str(raw_val[0] if isinstance(raw_val, list) and raw_val else raw_val)
    if opcode.startswith("ev3") and field_name in ("outputPort", "LEFT_PORT", "RIGHT_PORT"):
        return EV3_OUTPUT_CODE_TO_PORT.get(val, val)
    if opcode.startswith("ev3") and field_name == "COMPARATOR":
        return EV3_CODE_TO_COMPARATOR.get(val, val)
    return val


def _format_input(blocks: dict[str, Any], inp: Any, parent_opcode: str) -> str:
    if not isinstance(inp, list) or len(inp) < 2:
        return str(inp)
    val = inp[1]
    if isinstance(val, str) and val in blocks:
        return _format_expr_block(blocks, val)
    if isinstance(val, list) and len(val) >= 2:
        # [4, "10"], [10, "hello"], [12, "varName", "varId"], [11, "msg", "id"]
        return str(val[1])
    return str(val)


def _format_expr_block(blocks: dict[str, Any], bid: str) -> str:
    blk = blocks.get(bid)
    if not isinstance(blk, dict):
        return "?"
    opcode = blk.get("opcode", "unknown")
    fields = blk.get("fields") or {}
    inputs = blk.get("inputs") or {}

    # Shadow menu block -> return its single field value cleanly
    if blk.get("shadow") and len(fields) == 1 and not inputs:
        fname, fval = next(iter(fields.items()))
        return _resolve_field_value(opcode, fname, fval)

    spec = BLOCKS_BY_OPCODE.get(opcode)
    if spec:
        rendered = spec.template
        for fname, fval in fields.items():
            rendered = rendered.replace("{" + fname + "}", _resolve_field_value(opcode, fname, fval))
            rendered = rendered.replace("[" + fname + "]", _resolve_field_value(opcode, fname, fval))
        for iname, ival in inputs.items():
            if iname in ("SUBSTACK", "SUBSTACK2"):
                continue
            resolved = _format_input(blocks, ival, opcode)
            rendered = rendered.replace("{" + iname + "}", resolved)
            rendered = rendered.replace("[" + iname + "]", resolved)
        return rendered

    # Fallback generic representation
    parts = [opcode]
    for fname, fval in fields.items():
        parts.append(f"{fname}={_resolve_field_value(opcode, fname, fval)}")
    for iname, ival in inputs.items():
        if iname in ("SUBSTACK", "SUBSTACK2"):
            continue
        parts.append(f"{iname}={_format_input(blocks, ival, opcode)}")
    return "(" + " ".join(parts) + ")"


def _format_chain(blocks: dict[str, Any], start_id: str | None, indent: int = 0) -> list[str]:
    lines: list[str] = []
    visited: set[str] = set()
    cur = start_id
    pad = "  " * indent
    while cur and cur not in visited and cur in blocks:
        visited.add(cur)
        blk = blocks[cur]
        opcode = blk.get("opcode", "unknown")
        inputs = blk.get("inputs") or {}

        if opcode == "procedures_definition":
            proto_ref = inputs.get("custom_block")
            proto_id = proto_ref[1] if isinstance(proto_ref, list) and len(proto_ref) >= 2 else None
            proccode = blocks.get(proto_id, {}).get("mutation", {}).get("proccode", "custom") if proto_id else "custom"
            lines.append(f"{pad}define {proccode}:")
        elif opcode == "procedures_call":
            proccode = (blk.get("mutation") or {}).get("proccode", "custom")
            args = [_format_input(blocks, v, opcode) for v in inputs.values()]
            arg_str = f" ({', '.join(args)})" if args else ""
            lines.append(f"{pad}call {proccode}{arg_str}")
        elif opcode == "control_if_else":
            cond = _format_input(blocks, inputs.get("CONDITION"), opcode) if "CONDITION" in inputs else "?"
            lines.append(f"{pad}if {cond} then:")
            sub1 = inputs.get("SUBSTACK")
            if isinstance(sub1, list) and len(sub1) >= 2 and isinstance(sub1[1], str):
                lines.extend(_format_chain(blocks, sub1[1], indent + 1))
            lines.append(f"{pad}else:")
            sub2 = inputs.get("SUBSTACK2")
            if isinstance(sub2, list) and len(sub2) >= 2 and isinstance(sub2[1], str):
                lines.extend(_format_chain(blocks, sub2[1], indent + 1))
        elif opcode in ("control_if", "control_repeat", "control_forever", "control_repeat_until"):
            header = _format_expr_block(blocks, cur)
            lines.append(f"{pad}{header}:")
            sub = inputs.get("SUBSTACK")
            if isinstance(sub, list) and len(sub) >= 2 and isinstance(sub[1], str):
                lines.extend(_format_chain(blocks, sub[1], indent + 1))
        else:
            lines.append(f"{pad}{_format_expr_block(blocks, cur)}")

        cur = blk.get("next")
    return lines


def decompile_project_json(project_json: dict[str, Any]) -> str:
    """Decompile a Scratch 3.0 / EV3 Classroom / SPIKE `project.json` into readable pseudocode."""
    sections: list[str] = []
    for target in project_json.get("targets", []):
        blocks = target.get("blocks") or {}
        top_ids = [
            bid
            for bid, blk in blocks.items()
            if isinstance(blk, dict) and blk.get("topLevel") and not blk.get("shadow")
        ]
        if not top_ids:
            continue
        sections.append(f"# Target: {target.get('name', 'Sprite')}")
        for idx, tid in enumerate(top_ids, start=1):
            sections.append(f"## Stack {idx}")
            sections.extend(_format_chain(blocks, tid, indent=0))
            sections.append("")
    return "\n".join(sections).strip() + ("\n" if sections else "")


def inspect_project(path: str | Path) -> dict[str, Any]:
    """Inspect any LEGO project file (`.lmsp`, `.llsp3`, `.llsp`, `.sb3`, `.py`, `.json`)."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Project file not found: {p}")

    ext = p.suffix.lower()
    if ext == ".py":
        code = p.read_text(encoding="utf-8")
        validation = validate_python_lego_script(code)
        return {
            "path": str(p),
            "format": "python",
            "ecosystem": validation["ecosystem"],
            "valid": validation["valid"],
            "errors": validation["errors"],
            "warnings": validation["warnings"],
            "lines": len(code.splitlines()),
            "pseudocode": code,
        }

    if ext == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        prog = RobotProgram.model_validate(data)
        return {
            "path": str(p),
            "format": "robot_ir_json",
            "name": prog.name,
            "hub": prog.hub,
            "valid": True,
            "scripts": len(prog.scripts),
            "procedures": len(prog.procedures),
            "variables": list(prog.variables.keys()),
            "sensors": [s.model_dump() for s in prog.hardware.sensors],
        }

    comp = _load_archive_components(p)
    if comp["python_code"] is not None:
        validation = validate_python_lego_script(comp["python_code"])
        return {
            "path": str(p),
            "format": comp["format"],
            "manifest": comp["manifest"],
            "valid": validation["valid"],
            "errors": validation["errors"],
            "warnings": validation["warnings"],
            "python_code": comp["python_code"],
        }

    pj = comp["project_json"]
    sb3_check = validate_sb3_bytes(comp["sb3_bytes"])
    variables: list[str] = []
    lists: list[str] = []
    procedures: list[str] = []
    stacks: list[dict[str, Any]] = []

    for target in pj.get("targets", []):
        for v in (target.get("variables") or {}).values():
            if isinstance(v, list) and v:
                variables.append(str(v[0]))
        for lst in (target.get("lists") or {}).values():
            if isinstance(lst, list) and lst:
                lists.append(str(lst[0]))
        blocks = target.get("blocks") or {}
        for bid, blk in blocks.items():
            if isinstance(blk, dict) and blk.get("topLevel") and not blk.get("shadow"):
                opcode = blk.get("opcode", "")
                label = opcode
                if opcode == "procedures_definition":
                    proto_ref = (blk.get("inputs") or {}).get("custom_block")
                    if isinstance(proto_ref, list) and len(proto_ref) >= 2:
                        proccode = blocks.get(proto_ref[1], {}).get("mutation", {}).get("proccode", "custom")
                        procedures.append(proccode)
                        label = f"define {proccode}"
                stacks.append({"id": bid, "target": target.get("name"), "opcode": opcode, "label": label})

    return {
        "path": str(p),
        "format": comp["format"],
        "manifest": comp["manifest"],
        "valid": sb3_check["valid"],
        "errors": sb3_check["errors"],
        "warnings": sb3_check["warnings"],
        "stats": sb3_check["stats"],
        "extensions": pj.get("extensions", []),
        "variables": sorted(set(variables)),
        "lists": sorted(set(lists)),
        "procedures": procedures,
        "stacks": stacks,
        "pseudocode": decompile_project_json(pj),
    }


def validate_python_lego_script(code: str) -> dict[str, Any]:
    """Validate a LEGO Python script (Pybricks, ev3dev2, or SPIKE App 3) using AST."""
    errors: list[str] = []
    warnings: list[str] = []
    ecosystem = "unknown_python"

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return {
            "valid": False,
            "ecosystem": ecosystem,
            "errors": [f"Python SyntaxError at line {exc.lineno}: {exc.msg}"],
            "warnings": [],
        }

    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])

    if "pybricks" in imports:
        ecosystem = "pybricks"
    elif "ev3dev2" in imports or "ev3dev" in imports:
        ecosystem = "ev3dev"
    elif {"hub", "runloop", "motor_pair"} & imports:
        ecosystem = "spike_python"
    else:
        warnings.append("No recognized LEGO Python library imported (expected pybricks, ev3dev2, or SPIKE hub/runloop).")

    return {
        "valid": len(errors) == 0,
        "ecosystem": ecosystem,
        "imports": sorted(imports),
        "errors": errors,
        "warnings": warnings,
    }


def validate_project(path: str | Path) -> dict[str, Any]:
    """Validate any LEGO project file and return structured diagnostics."""
    info = inspect_project(path)
    return {
        "path": info["path"],
        "format": info["format"],
        "valid": info["valid"],
        "errors": info.get("errors", []),
        "warnings": info.get("warnings", []),
        "stats": info.get("stats", {}),
    }


def diff_projects(path_a: str | Path, path_b: str | Path) -> str:
    """Return a unified diff of the decompiled code/pseudocode of two LEGO project files."""
    a = inspect_project(path_a)
    b = inspect_project(path_b)
    text_a = (a.get("pseudocode") or a.get("python_code") or "").splitlines(keepends=True)
    text_b = (b.get("pseudocode") or b.get("python_code") or "").splitlines(keepends=True)
    diff = difflib.unified_diff(text_a, text_b, fromfile=str(path_a), tofile=str(path_b))
    return "".join(diff)


def _collect_block_subtree(blocks: dict[str, Any], root_id: str) -> set[str]:
    """Collect all block IDs reachable from `root_id` via `next` and `inputs`."""
    found: set[str] = set()
    stack = [root_id]
    while stack:
        bid = stack.pop()
        if not bid or bid in found or bid not in blocks:
            continue
        found.add(bid)
        blk = blocks[bid]
        if blk.get("next"):
            stack.append(blk["next"])
        for inp in (blk.get("inputs") or {}).values():
            if isinstance(inp, list):
                for item in inp[1:]:
                    if isinstance(item, str) and item in blocks:
                        stack.append(item)
    return found


def merge_lego_stacks(
    source_path: str | Path,
    target_path: str | Path,
    output_path: str | Path,
    stack_indices: list[int] | None = None,
) -> dict[str, Any]:
    """Copy selected stacks (1-indexed) and their variables/lists/broadcasts from source into target.

    Works on `.lmsp`, `.llsp3`, `.llsp`, and `.sb3` archives!
    """
    src = _load_archive_components(Path(source_path))
    tgt = _load_archive_components(Path(target_path))
    if src["project_json"] is None or tgt["project_json"] is None:
        raise ValueError("Both source and target must be Scratch/Word-Blocks archives (.lmsp, .llsp3, .sb3).")

    src_pj = src["project_json"]
    tgt_pj = copy.deepcopy(tgt["project_json"])

    src_sprite = next((t for t in src_pj["targets"] if not t.get("isStage")), src_pj["targets"][0])
    tgt_sprite = next((t for t in tgt_pj["targets"] if not t.get("isStage")), tgt_pj["targets"][0])
    src_stage = next((t for t in src_pj["targets"] if t.get("isStage")), src_pj["targets"][0])
    tgt_stage = next((t for t in tgt_pj["targets"] if t.get("isStage")), tgt_pj["targets"][0])

    src_blocks = src_sprite.get("blocks") or {}
    top_ids = [
        bid
        for bid, blk in src_blocks.items()
        if isinstance(blk, dict) and blk.get("topLevel") and not blk.get("shadow")
    ]

    if stack_indices is None:
        selected = top_ids
    else:
        selected = []
        for idx in stack_indices:
            if 1 <= idx <= len(top_ids):
                selected.append(top_ids[idx - 1])
            else:
                raise ValueError(f"Stack index {idx} out of range (source has {len(top_ids)} top-level stacks).")

    # Merge variables, lists, broadcasts, and extensions
    tgt_stage.setdefault("variables", {}).update(src_stage.get("variables", {}))
    tgt_stage.setdefault("lists", {}).update(src_stage.get("lists", {}))
    tgt_stage.setdefault("broadcasts", {}).update(src_stage.get("broadcasts", {}))
    tgt_pj["extensions"] = list(dict.fromkeys(tgt_pj.get("extensions", []) + src_pj.get("extensions", [])))

    copied_blocks = 0
    existing_ids = set(tgt_sprite.get("blocks", {}).keys())
    x_offset = 40 + 380 * sum(
        1 for b in tgt_sprite.get("blocks", {}).values() if isinstance(b, dict) and b.get("topLevel") and not b.get("shadow")
    )

    for s_idx, root_id in enumerate(selected):
        subtree_ids = _collect_block_subtree(src_blocks, root_id)
        id_map: dict[str, str] = {}
        for old_id in subtree_ids:
            new_id = old_id
            suffix = 1
            while new_id in existing_ids or new_id in id_map.values():
                new_id = f"{old_id}_m{suffix}"
                suffix += 1
            id_map[old_id] = new_id
            existing_ids.add(new_id)

        for old_id, new_id in id_map.items():
            blk_copy = copy.deepcopy(src_blocks[old_id])
            if blk_copy.get("parent") in id_map:
                blk_copy["parent"] = id_map[blk_copy["parent"]]
            if blk_copy.get("next") in id_map:
                blk_copy["next"] = id_map[blk_copy["next"]]
            for iname, ival in (blk_copy.get("inputs") or {}).items():
                if isinstance(ival, list):
                    blk_copy["inputs"][iname] = [
                        id_map[x] if (isinstance(x, str) and x in id_map) else x for x in ival
                    ]
            if old_id == root_id:
                blk_copy["x"] = x_offset + s_idx * 380
                blk_copy["y"] = 40
            tgt_sprite.setdefault("blocks", {})[new_id] = blk_copy
            copied_blocks += 1

    # Write merged output preserving target archive wrapper format
    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    target_raw = Path(target_path).read_bytes()

    if tgt["format"] == "sb3":
        buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(target_raw), "r") as zin, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename == "project.json":
                    zout.writestr("project.json", json.dumps(tgt_pj, separators=(",", ":")))
                else:
                    zout.writestr(item, zin.read(item.filename))
        out_p.write_bytes(buf.getvalue())
    else:
        # Re-pack inner scratch.sb3 inside outer .lmsp / .llsp3
        inner_buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(tgt["sb3_bytes"]), "r") as sin, zipfile.ZipFile(inner_buf, "w", zipfile.ZIP_DEFLATED) as sout:
            for item in sin.infolist():
                if item.filename == "project.json":
                    sout.writestr("project.json", json.dumps(tgt_pj, separators=(",", ":")))
                else:
                    sout.writestr(item, sin.read(item.filename))
        new_sb3 = inner_buf.getvalue()

        outer_buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(target_raw), "r") as zin, zipfile.ZipFile(outer_buf, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename == "scratch.sb3":
                    zout.writestr("scratch.sb3", new_sb3)
                elif item.filename == "manifest.json":
                    m = json.loads(zin.read(item.filename).decode("utf-8"))
                    m["size"] = len(new_sb3)
                    zout.writestr("manifest.json", json.dumps(m, indent=2))
                else:
                    zout.writestr(item, zin.read(item.filename))
        out_p.write_bytes(outer_buf.getvalue())

    return {
        "output_path": str(out_p),
        "merged_stacks": len(selected),
        "copied_blocks": copied_blocks,
        "validation": validate_project(out_p),
    }
