"""Core Scratch 3.0 (.sb3) project graph builder, serializer, and validator.

Shared by:
- EV3 Classroom (.lmsp -> scratch.sb3)
- SPIKE Prime / Essential / Robot Inventor (.llsp3 -> scratch.sb3)
- MIT Scratch 3.0 with LEGO ev3 / boost / wedo2 extensions (.sb3)
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any


STAGE_BACKDROP_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" viewBox="0 0 480 360">'
    '<rect width="480" height="360" fill="#ffffff"/>'
    "</svg>"
)

ROBOT_COSTUME_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96">'
    '<rect x="16" y="12" width="64" height="72" rx="10" fill="#e53935" stroke="#222" stroke-width="4"/>'
    '<rect x="26" y="22" width="44" height="24" rx="4" fill="#cfd8dc" stroke="#222" stroke-width="3"/>'
    '<circle cx="48" cy="64" r="9" fill="#43a047" stroke="#222" stroke-width="3"/>'
    "</svg>"
)

LEGO_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">'
    '<rect x="12" y="34" width="104" height="76" rx="12" fill="#f9a825" stroke="#222" stroke-width="5"/>'
    '<rect x="26" y="18" width="24" height="18" rx="4" fill="#f9a825" stroke="#222" stroke-width="4"/>'
    '<rect x="78" y="18" width="24" height="18" rx="4" fill="#f9a825" stroke="#222" stroke-width="4"/>'
    '<circle cx="48" cy="72" r="9" fill="#222"/><circle cx="80" cy="72" r="9" fill="#222"/>'
    "</svg>"
)


def md5_hex(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


class BlockGraph:
    """Mutable Scratch 3.0 block graph for a single target (Stage or Sprite)."""

    def __init__(self, id_prefix: str = "blk") -> None:
        self._counter = 0
        self._prefix = id_prefix
        self.blocks: dict[str, dict[str, Any]] = {}
        self.variables: dict[str, list[Any]] = {}
        self.lists: dict[str, list[Any]] = {}
        self.broadcasts: dict[str, str] = {}
        self._var_name_to_id: dict[str, str] = {}
        self._list_name_to_id: dict[str, str] = {}
        self._broadcast_name_to_id: dict[str, str] = {}

    def next_id(self, suffix: str = "") -> str:
        self._counter += 1
        return f"{self._prefix}_{self._counter}{('_' + suffix) if suffix else ''}"

    def ensure_variable(self, name: str, initial: Any = 0) -> str:
        if name in self._var_name_to_id:
            return self._var_name_to_id[name]
        vid = f"var_{len(self.variables) + 1}_{name}"
        self.variables[vid] = [name, initial]
        self._var_name_to_id[name] = vid
        return vid

    def ensure_list(self, name: str, initial: list[Any] | None = None) -> str:
        if name in self._list_name_to_id:
            return self._list_name_to_id[name]
        lid = f"list_{len(self.lists) + 1}_{name}"
        self.lists[lid] = [name, list(initial) if initial else []]
        self._list_name_to_id[name] = lid
        return lid

    def ensure_broadcast(self, name: str) -> str:
        if name in self._broadcast_name_to_id:
            return self._broadcast_name_to_id[name]
        bid = f"bcast_{len(self.broadcasts) + 1}_{name}"
        self.broadcasts[bid] = name
        self._broadcast_name_to_id[name] = bid
        return bid

    def add_block(
        self,
        opcode: str,
        *,
        parent: str | None = None,
        next_id: str | None = None,
        inputs: dict[str, Any] | None = None,
        fields: dict[str, Any] | None = None,
        shadow: bool = False,
        top_level: bool = False,
        x: int | None = None,
        y: int | None = None,
        mutation: dict[str, Any] | None = None,
    ) -> str:
        bid = self.next_id()
        node: dict[str, Any] = {
            "opcode": opcode,
            "next": next_id,
            "parent": parent,
            "inputs": inputs or {},
            "fields": fields or {},
            "shadow": shadow,
            "topLevel": top_level,
        }
        if top_level:
            node["x"] = x if x is not None else 40
            node["y"] = y if y is not None else 40
        if mutation is not None:
            node["mutation"] = mutation
        self.blocks[bid] = node
        return bid

    def link_sequence(self, block_ids: list[str], parent_id: str | None = None) -> str | None:
        """Link a list of block IDs sequentially (`parent` / `next`) and return the head ID."""
        clean = [b for b in block_ids if b]
        if not clean:
            return None
        for idx, bid in enumerate(clean):
            prev_id = parent_id if idx == 0 else clean[idx - 1]
            nxt_id = clean[idx + 1] if idx + 1 < len(clean) else None
            self.blocks[bid]["parent"] = prev_id
            self.blocks[bid]["next"] = nxt_id
            if idx == 0 and parent_id is not None:
                # Only overwrite parent's next if caller wants sequential chaining (not SUBSTACK)
                pass
        return clean[0]

    def attach_next(self, parent_id: str, child_id: str) -> None:
        self.blocks[parent_id]["next"] = child_id
        self.blocks[child_id]["parent"] = parent_id

    def add_shadow_menu(self, opcode: str, field_name: str, field_value: str, parent_id: str) -> list[Any]:
        """Create a shadow menu block and return the Scratch input array `[1, shadow_id]`."""
        mid = self.add_block(
            opcode,
            parent=parent_id,
            fields={field_name: [str(field_value), None]},
            shadow=True,
            top_level=False,
        )
        return [1, mid]

    def set_input_block(self, parent_id: str, input_name: str, child_id: str, shadow_fallback: list[Any] | None = None) -> None:
        """Attach a reporter/boolean/substack block as an input to `parent_id`."""
        self.blocks[child_id]["parent"] = parent_id
        if shadow_fallback is not None:
            self.blocks[parent_id]["inputs"][input_name] = [3, child_id, shadow_fallback]
        else:
            self.blocks[parent_id]["inputs"][input_name] = [2, child_id]

    @staticmethod
    def num_input(val: int | float | str) -> list[Any]:
        return [1, [4, str(val)]]

    @staticmethod
    def pos_num_input(val: int | float | str) -> list[Any]:
        return [1, [5, str(val)]]

    @staticmethod
    def int_input(val: int | str) -> list[Any]:
        return [1, [7, str(val)]]

    @staticmethod
    def str_input(val: Any) -> list[Any]:
        return [1, [10, str(val)]]

    def var_input(self, name: str) -> list[Any]:
        vid = self.ensure_variable(name)
        return [3, [12, name, vid], [10, ""]]

    def broadcast_input(self, name: str) -> list[Any]:
        bid = self.ensure_broadcast(name)
        return [1, [11, name, bid]]


def build_sb3_project_dict(
    sprite_name: str,
    sprite_graph: BlockGraph,
    extensions: list[str],
    *,
    stage_graph: BlockGraph | None = None,
    extension_urls: dict[str, str] | None = None,
    vm_version: str = "2.3.0",
    agent: str = "lego-brick-mcp",
    vars_on_sprite: bool = False,
) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Construct a complete Scratch 3.0 `project.json` dict plus its MD5 asset byte map."""
    backdrop_bytes = STAGE_BACKDROP_SVG.encode("utf-8")
    backdrop_md5 = md5_hex(backdrop_bytes)
    costume_bytes = ROBOT_COSTUME_SVG.encode("utf-8")
    costume_md5 = md5_hex(costume_bytes)

    assets = {
        f"{backdrop_md5}.svg": backdrop_bytes,
        f"{costume_md5}.svg": costume_bytes,
    }

    sg = stage_graph or BlockGraph("stage")

    merged_vars = {**sg.variables, **sprite_graph.variables}
    merged_lists = {**sg.lists, **sprite_graph.lists}
    merged_broadcasts = {**sg.broadcasts, **sprite_graph.broadcasts}

    stage_target: dict[str, Any] = {
        "isStage": True,
        "name": "Stage",
        "variables": {} if vars_on_sprite else merged_vars,
        "lists": {} if vars_on_sprite else merged_lists,
        "broadcasts": merged_broadcasts,
        "blocks": sg.blocks,
        "comments": {},
        "currentCostume": 0,
        "costumes": [
            {
                "name": "backdrop1",
                "bitmapResolution": 1,
                "dataFormat": "svg",
                "assetId": backdrop_md5,
                "md5ext": f"{backdrop_md5}.svg",
                "rotationCenterX": 240,
                "rotationCenterY": 180,
            }
        ],
        "sounds": [],
        "volume": 100,
        "layerOrder": 0,
        "tempo": 60,
        "videoTransparency": 50,
        "videoState": "on",
        "textToSpeechLanguage": None,
    }

    sprite_target: dict[str, Any] = {
        "isStage": False,
        "name": sprite_name,
        "variables": merged_vars if vars_on_sprite else {},
        "lists": merged_lists if vars_on_sprite else {},
        "broadcasts": {},
        "blocks": sprite_graph.blocks,
        "comments": {},
        "currentCostume": 0,
        "costumes": [
            {
                "name": "robot",
                "bitmapResolution": 1,
                "dataFormat": "svg",
                "assetId": costume_md5,
                "md5ext": f"{costume_md5}.svg",
                "rotationCenterX": 48,
                "rotationCenterY": 48,
            }
        ],
        "sounds": [],
        "volume": 100,
        "layerOrder": 1,
        "visible": True,
        "x": 0,
        "y": 0,
        "size": 100,
        "direction": 90,
        "draggable": False,
        "rotationStyle": "all around",
    }

    project: dict[str, Any] = {
        "targets": [stage_target, sprite_target],
        "monitors": [],
        "extensions": list(dict.fromkeys(extensions)),
        "meta": {
            "semver": "3.0.0",
            "vm": vm_version,
            "agent": agent,
        },
    }
    if extension_urls:
        project["extensionURLs"] = extension_urls
    return project, assets


def pack_sb3_bytes(project_json: dict[str, Any], assets: dict[str, bytes]) -> bytes:
    """Serialize `project.json` and MD5 assets into an in-memory `.sb3` ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("project.json", json.dumps(project_json, separators=(",", ":")))
        for filename, data in assets.items():
            zf.writestr(filename, data)
    return buf.getvalue()


def validate_sb3_bytes(data: bytes) -> dict[str, Any]:
    """Validate an `.sb3` ZIP archive for structural integrity, pointers, and assets."""
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, Any] = {}

    try:
        zf = zipfile.ZipFile(io.BytesIO(data), "r")
    except zipfile.BadZipFile as exc:
        return {"valid": False, "errors": [f"Invalid ZIP archive: {exc}"], "warnings": [], "stats": {}}

    with zf:
        names = set(zf.namelist())
        if "project.json" not in names:
            return {"valid": False, "errors": ["Missing project.json in .sb3 archive"], "warnings": [], "stats": {}}
        try:
            project = json.loads(zf.read("project.json").decode("utf-8"))
        except Exception as exc:
            return {"valid": False, "errors": [f"Malformed project.json: {exc}"], "warnings": [], "stats": {}}

        targets = project.get("targets")
        if not isinstance(targets, list) or not targets:
            errors.append("project.json has no targets")
            targets = []

        if targets and not any(t.get("isStage") for t in targets):
            errors.append("project.json is missing a Stage target (isStage=true)")

        total_blocks = 0
        top_level_stacks = 0
        opcodes_used: set[str] = set()

        for t in targets:
            t_name = t.get("name", "<unnamed>")
            blocks = t.get("blocks", {})
            if not isinstance(blocks, dict):
                errors.append(f"Target '{t_name}' blocks field is not a dict")
                continue

            for costume in t.get("costumes", []):
                md5ext = costume.get("md5ext")
                if md5ext and md5ext not in names:
                    warnings.append(f"Target '{t_name}' references missing costume asset '{md5ext}'")

            for bid, blk in blocks.items():
                if not isinstance(blk, dict):
                    continue
                total_blocks += 1
                opcode = blk.get("opcode")
                if not opcode:
                    errors.append(f"Block '{bid}' in '{t_name}' has no opcode")
                else:
                    opcodes_used.add(opcode)

                if blk.get("topLevel") and not blk.get("shadow"):
                    top_level_stacks += 1

                nxt = blk.get("next")
                if nxt is not None and nxt not in blocks:
                    errors.append(f"Block '{bid}' next pointer '{nxt}' does not exist in '{t_name}'")
                parent = blk.get("parent")
                if parent is not None and parent not in blocks:
                    errors.append(f"Block '{bid}' parent pointer '{parent}' does not exist in '{t_name}'")

                for inp_name, inp_val in (blk.get("inputs") or {}).items():
                    if isinstance(inp_val, list) and len(inp_val) >= 2:
                        ref = inp_val[1]
                        if isinstance(ref, str) and ref not in blocks:
                            errors.append(
                                f"Block '{bid}' input '{inp_name}' references missing block '{ref}' in '{t_name}'"
                            )

        stats = {
            "targets": len(targets),
            "total_blocks": total_blocks,
            "top_level_stacks": top_level_stacks,
            "extensions": project.get("extensions", []),
            "unique_opcodes": len(opcodes_used),
        }

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": stats,
    }
