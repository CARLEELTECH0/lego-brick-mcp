"""Shared Scratch 3.0 core statement/expression compiler base for LEGO block targets."""

from __future__ import annotations

import json
import secrets
import string
from datetime import datetime, timezone
from typing import Any

from ..ir import Action, Expr, Procedure, RobotProgram, Script
from ..sb3_core import BlockGraph


def lego_project_id(length: int = 12) -> str:
    alphabet = string.ascii_letters + string.digits + "_-"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def iso_utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class ScratchBaseCompiler:
    """Base compiler converting `RobotProgram` IR into a Scratch 3.0 `BlockGraph`."""

    def __init__(self, program: RobotProgram, id_prefix: str = "blk") -> None:
        self.program = program
        self.graph = BlockGraph(id_prefix=id_prefix)
        self.extensions: list[str] = []
        self._proc_proccode: dict[str, tuple[str, list[str]]] = {}

        # Pre-register declared variables and lists
        for vname, vval in program.variables.items():
            self.graph.ensure_variable(vname, vval)
        for lname, lval in program.lists.items():
            self.graph.ensure_list(lname, lval)

    def use_extension(self, ext: str) -> None:
        if ext not in self.extensions:
            self.extensions.append(ext)

    def compile_all(self) -> BlockGraph:
        x_cursor = 40
        for proc in self.program.procedures:
            self._compile_procedure(proc, x=x_cursor, y=40)
            x_cursor += 380

        for script in self.program.scripts:
            self._compile_script(script, x=x_cursor, y=40)
            x_cursor += 380

        return self.graph

    def _compile_procedure(self, proc: Procedure, x: int, y: int) -> str:
        arg_ids = [f"arg_{i}_{p}" for i, p in enumerate(proc.params)]
        placeholders = " ".join(["%s"] * len(proc.params))
        proccode = f"{proc.name} {placeholders}".strip()
        self._proc_proccode[proc.name] = (proccode, arg_ids)

        def_id = self.graph.add_block(
            "procedures_definition",
            top_level=True,
            x=x,
            y=y,
        )
        proto_inputs: dict[str, Any] = {}
        proto_id = self.graph.add_block(
            "procedures_prototype",
            parent=def_id,
            shadow=True,
            mutation={
                "tagName": "mutation",
                "children": [],
                "proccode": proccode,
                "argumentids": json.dumps(arg_ids),
                "argumentnames": json.dumps(proc.params),
                "argumentdefaults": json.dumps([""] * len(proc.params)),
                "warp": "false",
            },
        )
        for aid, pname in zip(arg_ids, proc.params):
            rep_id = self.graph.add_block(
                "argument_reporter_string_number",
                parent=proto_id,
                fields={"VALUE": [pname, None]},
                shadow=True,
            )
            proto_inputs[aid] = [1, rep_id]
        self.graph.blocks[proto_id]["inputs"] = proto_inputs
        self.graph.blocks[def_id]["inputs"]["custom_block"] = [1, proto_id]

        body_head = self.compile_action_list(proc.actions, parent_id=def_id)
        if body_head:
            self.graph.attach_next(def_id, body_head)
        return def_id

    def _compile_script(self, script: Script, x: int, y: int) -> str:
        hat_id = self.compile_trigger(script, x=x, y=y)
        body_head = self.compile_action_list(script.actions, parent_id=hat_id)
        if body_head:
            self.graph.attach_next(hat_id, body_head)
        return hat_id

    def compile_action_list(self, actions: list[Action], parent_id: str | None = None) -> str | None:
        ids: list[str] = []
        for action in actions:
            bid = self.compile_action(action)
            if bid:
                ids.append(bid)
        return self.graph.link_sequence(ids, parent_id=parent_id)

    def compile_trigger(self, script: Script, x: int, y: int) -> str:
        raise NotImplementedError

    def compile_action(self, action: Action) -> str | None:
        # Handle universal Scratch 3.0 core control/data/event/procedure blocks first
        k = action.kind
        if k == "wait":
            bid = self.graph.add_block("control_wait")
            self.graph.blocks[bid]["inputs"]["DURATION"] = self.compile_value_input(
                action.duration if action.duration is not None else (action.value if action.value is not None else 1),
                parent_id=bid,
                numeric=True,
            )
            return bid

        if k == "repeat":
            bid = self.graph.add_block("control_repeat")
            self.graph.blocks[bid]["inputs"]["TIMES"] = self.compile_value_input(
                action.times if action.times is not None else 4,
                parent_id=bid,
                numeric=True,
            )
            sub_head = self.compile_action_list(action.body, parent_id=bid)
            if sub_head:
                self.graph.set_input_block(bid, "SUBSTACK", sub_head)
            return bid

        if k == "forever":
            bid = self.graph.add_block("control_forever")
            sub_head = self.compile_action_list(action.body, parent_id=bid)
            if sub_head:
                self.graph.set_input_block(bid, "SUBSTACK", sub_head)
            return bid

        if k == "if_else":
            opcode = "control_if_else" if action.else_body else "control_if"
            bid = self.graph.add_block(opcode)
            if action.condition is not None:
                cond_id = self.compile_expr(action.condition, parent_id=bid)
                if cond_id:
                    self.graph.set_input_block(bid, "CONDITION", cond_id)
            sub1 = self.compile_action_list(action.body, parent_id=bid)
            if sub1:
                self.graph.set_input_block(bid, "SUBSTACK", sub1)
            if action.else_body:
                sub2 = self.compile_action_list(action.else_body, parent_id=bid)
                if sub2:
                    self.graph.set_input_block(bid, "SUBSTACK2", sub2)
            return bid

        if k == "wait_until":
            bid = self.graph.add_block("control_wait_until")
            if action.condition is not None:
                cond_id = self.compile_expr(action.condition, parent_id=bid)
                if cond_id:
                    self.graph.set_input_block(bid, "CONDITION", cond_id)
            return bid

        if k == "repeat_until":
            bid = self.graph.add_block("control_repeat_until")
            if action.condition is not None:
                cond_id = self.compile_expr(action.condition, parent_id=bid)
                if cond_id:
                    self.graph.set_input_block(bid, "CONDITION", cond_id)
            sub_head = self.compile_action_list(action.body, parent_id=bid)
            if sub_head:
                self.graph.set_input_block(bid, "SUBSTACK", sub_head)
            return bid

        if k == "stop_all":
            return self.graph.add_block("control_stop", fields={"STOP_OPTION": ["all", None]})

        if k == "broadcast":
            msg = action.message or action.name or "message1"
            opcode = "event_broadcastandwait" if action.wait_done else "event_broadcast"
            return self.graph.add_block(opcode, inputs={"BROADCAST_INPUT": self.graph.broadcast_input(msg)})

        if k == "set_var":
            vname = action.name or "x"
            vid = self.graph.ensure_variable(vname)
            bid = self.graph.add_block("data_setvariableto", fields={"VARIABLE": [vname, vid]})
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(
                action.value if action.value is not None else 0,
                parent_id=bid,
                numeric=False,
            )
            return bid

        if k == "change_var":
            vname = action.name or "x"
            vid = self.graph.ensure_variable(vname)
            bid = self.graph.add_block("data_changevariableby", fields={"VARIABLE": [vname, vid]})
            self.graph.blocks[bid]["inputs"]["VALUE"] = self.compile_value_input(
                action.value if action.value is not None else 1,
                parent_id=bid,
                numeric=True,
            )
            return bid

        if k == "list_add":
            lname = action.name or "items"
            lid = self.graph.ensure_list(lname)
            bid = self.graph.add_block("data_addtolist", fields={"LIST": [lname, lid]})
            self.graph.blocks[bid]["inputs"]["ITEM"] = self.compile_value_input(
                action.value if action.value is not None else "",
                parent_id=bid,
                numeric=False,
            )
            return bid

        if k == "list_clear":
            lname = action.name or "items"
            lid = self.graph.ensure_list(lname)
            return self.graph.add_block("data_deletealloflist", fields={"LIST": [lname, lid]})

        if k == "call_procedure":
            pname = action.name or "custom"
            proccode, arg_ids = self._proc_proccode.get(pname, (pname, []))
            bid = self.graph.add_block(
                "procedures_call",
                mutation={
                    "tagName": "mutation",
                    "children": [],
                    "proccode": proccode,
                    "argumentids": json.dumps(arg_ids),
                    "warp": "false",
                },
            )
            for aid, val in zip(arg_ids, action.args):
                self.graph.blocks[bid]["inputs"][aid] = self.compile_value_input(val, parent_id=bid, numeric=False)
            return bid

        if k == "comment":
            return None

        return self.compile_lego_action(action)

    def compile_lego_action(self, action: Action) -> str | None:
        raise NotImplementedError

    def compile_sensor_expr(self, expr: Expr, parent_id: str) -> str | None:
        raise NotImplementedError

    def compile_value_input(self, val: Any, parent_id: str, numeric: bool = True) -> list[Any]:
        if isinstance(val, Expr):
            if val.kind == "literal":
                return self.graph.num_input(val.value) if numeric else self.graph.str_input(val.value)
            if val.kind == "var" and val.name:
                return self.graph.var_input(val.name)
            rep_id = self.compile_expr(val, parent_id=parent_id)
            if rep_id:
                fallback = [4, "0"] if numeric else [10, ""]
                return [3, rep_id, fallback]
        if isinstance(val, (int, float)) or numeric:
            return self.graph.num_input(0 if val is None else val)
        return self.graph.str_input("" if val is None else val)

    def compile_expr(self, expr: Expr, parent_id: str) -> str | None:
        if expr.kind == "binary" and expr.op:
            op_map = {
                "+": ("operator_add", "NUM1", "NUM2", True),
                "-": ("operator_subtract", "NUM1", "NUM2", True),
                "*": ("operator_multiply", "NUM1", "NUM2", True),
                "/": ("operator_divide", "NUM1", "NUM2", True),
                "mod": ("operator_mod", "NUM1", "NUM2", True),
                "<": ("operator_lt", "OPERAND1", "OPERAND2", False),
                ">": ("operator_gt", "OPERAND1", "OPERAND2", False),
                "==": ("operator_equals", "OPERAND1", "OPERAND2", False),
                "and": ("operator_and", "OPERAND1", "OPERAND2", False),
                "or": ("operator_or", "OPERAND1", "OPERAND2", False),
            }
            if expr.op == "!=":
                not_id = self.graph.add_block("operator_not", parent=parent_id)
                eq_expr = Expr(kind="binary", op="==", left=expr.left, right=expr.right)
                eq_id = self.compile_expr(eq_expr, parent_id=not_id)
                if eq_id:
                    self.graph.set_input_block(not_id, "OPERAND", eq_id)
                return not_id
            if expr.op == "<=":
                not_id = self.graph.add_block("operator_not", parent=parent_id)
                gt_expr = Expr(kind="binary", op=">", left=expr.left, right=expr.right)
                gt_id = self.compile_expr(gt_expr, parent_id=not_id)
                if gt_id:
                    self.graph.set_input_block(not_id, "OPERAND", gt_id)
                return not_id
            if expr.op == ">=":
                not_id = self.graph.add_block("operator_not", parent=parent_id)
                lt_expr = Expr(kind="binary", op="<", left=expr.left, right=expr.right)
                lt_id = self.compile_expr(lt_expr, parent_id=not_id)
                if lt_id:
                    self.graph.set_input_block(not_id, "OPERAND", lt_id)
                return not_id

            if expr.op in op_map:
                opcode, k1, k2, is_num = op_map[expr.op]
                bid = self.graph.add_block(opcode, parent=parent_id)
                if expr.op in ("and", "or"):
                    if expr.left:
                        l_id = self.compile_expr(expr.left, parent_id=bid)
                        if l_id:
                            self.graph.set_input_block(bid, k1, l_id)
                    if expr.right:
                        r_id = self.compile_expr(expr.right, parent_id=bid)
                        if r_id:
                            self.graph.set_input_block(bid, k2, r_id)
                else:
                    self.graph.blocks[bid]["inputs"][k1] = self.compile_value_input(expr.left, parent_id=bid, numeric=is_num)
                    self.graph.blocks[bid]["inputs"][k2] = self.compile_value_input(expr.right, parent_id=bid, numeric=is_num)
                return bid

        if expr.kind == "not" and expr.operand:
            bid = self.graph.add_block("operator_not", parent=parent_id)
            inner = self.compile_expr(expr.operand, parent_id=bid)
            if inner:
                self.graph.set_input_block(bid, "OPERAND", inner)
            return bid

        if expr.kind == "abs" and expr.operand:
            bid = self.graph.add_block("operator_mathop", parent=parent_id, fields={"OPERATOR": ["abs", None]})
            self.graph.blocks[bid]["inputs"]["NUM"] = self.compile_value_input(expr.operand, parent_id=bid, numeric=True)
            return bid

        return self.compile_sensor_expr(expr, parent_id=parent_id)
