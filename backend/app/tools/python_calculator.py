"""Restricted, AST-validated Python mathematical calculation tool (no unrestricted eval/exec)."""

import ast
import math
import operator
import statistics
from typing import Any, Dict, Union

from app.tools.base import BaseTool, ToolContext, ToolResult

Number = Union[int, float]

ALLOWED_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

ALLOWED_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

SAFE_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "pow": pow,
    "mean": statistics.mean,
    "median": statistics.median,
    "stdev": statistics.stdev,
}

SAFE_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}

MAX_AST_NODES = 250
MAX_EXPONENT = 100


class SafeMathError(ValueError):
    """Raised when an expression violates calculator sandbox rules."""


def _safe_eval_node(node: ast.AST, env: Dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise SafeMathError(f"Disallowed constant type: {type(node.value).__name__}")

    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        if node.id in SAFE_CONSTANTS:
            return SAFE_CONSTANTS[node.id]
        raise SafeMathError(f"Undefined variable: '{node.id}'")

    if isinstance(node, ast.List):
        return [_safe_eval_node(el, env) for el in node.elts]

    if isinstance(node, ast.Tuple):
        return tuple(_safe_eval_node(el, env) for el in node.elts)

    if isinstance(node, ast.UnaryOp):
        op_fn = ALLOWED_UNARY_OPS.get(type(node.op))
        if not op_fn:
            raise SafeMathError(f"Unsupported unary operator: {type(node.op).__name__}")
        return op_fn(_safe_eval_node(node.operand, env))

    if isinstance(node, ast.BinOp):
        op_fn = ALLOWED_BIN_OPS.get(type(node.op))
        if not op_fn:
            raise SafeMathError(f"Unsupported binary operator: {type(node.op).__name__}")
        left = _safe_eval_node(node.left, env)
        right = _safe_eval_node(node.right, env)
        if isinstance(node.op, ast.Pow) and isinstance(right, (int, float)) and abs(right) > MAX_EXPONENT:
            raise SafeMathError(f"Exponent {right} exceeds maximum allowed magnitude ({MAX_EXPONENT}).")
        return op_fn(left, right)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise SafeMathError("Attribute or nested function calls are not permitted.")
        fn_name = node.func.id
        if fn_name not in SAFE_FUNCTIONS:
            raise SafeMathError(f"Function '{fn_name}' is not allowed in the calculator sandbox.")
        if node.keywords:
            raise SafeMathError("Keyword arguments are not supported in calculator calls.")
        args = [_safe_eval_node(arg, env) for arg in node.args]
        return SAFE_FUNCTIONS[fn_name](*args)

    raise SafeMathError(f"Disallowed Python syntax node: {type(node).__name__}")


def evaluate_math_script(
    expression: str,
    variables: Dict[str, Number] | None = None,
) -> Dict[str, Any]:
    """Safely evaluate one or more arithmetic lines/assignments without eval() or exec()."""
    if not expression or not expression.strip():
        raise SafeMathError("Expression must not be empty.")

    try:
        tree = ast.parse(expression.strip(), mode="exec")
    except SyntaxError as exc:
        raise SafeMathError(f"Syntax error in mathematical expression: {exc}") from exc

    node_count = sum(1 for _ in ast.walk(tree))
    if node_count > MAX_AST_NODES:
        raise SafeMathError(f"Expression is too complex ({node_count} AST nodes > {MAX_AST_NODES}).")

    env: Dict[str, Any] = {}
    if variables:
        for k, v in variables.items():
            if not isinstance(v, (int, float)):
                raise SafeMathError(f"Variable '{k}' must be numeric.")
            env[k] = v

    computed: Dict[str, Any] = {}
    last_value: Any = None

    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
                raise SafeMathError("Only simple single-variable assignments are allowed.")
            var_name = stmt.targets[0].id
            if var_name.startswith("_"):
                raise SafeMathError("Variable names starting with '_' are forbidden.")
            val = _safe_eval_node(stmt.value, env)
            env[var_name] = val
            computed[var_name] = round(val, 6) if isinstance(val, float) else val
            last_value = computed[var_name]
        elif isinstance(stmt, ast.Expr):
            val = _safe_eval_node(stmt.value, env)
            last_value = round(val, 6) if isinstance(val, float) else val
        else:
            raise SafeMathError(
                f"Statement type '{type(stmt).__name__}' is forbidden in the restricted calculator."
            )

    return {
        "result": last_value,
        "variables": computed,
    }


class PythonCalculatorTool(BaseTool):
    name = "python_calculator"
    description = (
        "Execute safe mathematical expressions and financial ratio formulas in a restricted Python "
        "sandbox (supports +, -, *, /, **, assignments, round, abs, sqrt, min, max, sum, mean, median). "
        "No imports, file access, or arbitrary code execution."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": (
                    "One or more arithmetic expressions or variable assignments separated by newlines, "
                    "e.g. 'current_ratio = 860 / 400\\nnet_profit_margin = 263.2 / 1245.6'."
                ),
            },
            "variables": {
                "type": "object",
                "description": "Optional dictionary of numeric input variables.",
            },
        },
        "required": ["expression"],
    }

    async def execute(self, arguments: Dict[str, Any], context: ToolContext) -> ToolResult:
        expression = arguments.get("expression")
        if not isinstance(expression, str):
            return ToolResult(success=False, error="Argument 'expression' must be a string.")
        variables = arguments.get("variables")
        if variables is not None and not isinstance(variables, dict):
            return ToolResult(success=False, error="Argument 'variables' must be an object of numbers.")

        try:
            output = evaluate_math_script(expression, variables=variables)
            return ToolResult(success=True, data=output)
        except ZeroDivisionError:
            return ToolResult(success=False, error="Division by zero in calculation.")
        except (SafeMathError, ValueError, TypeError, OverflowError) as exc:
            return ToolResult(success=False, error=str(exc))
