"""Validation and SQL compilation for the bounded analytics expression grammar."""

import ast
import math
from dataclasses import dataclass
from datetime import date

from .models import Kind

NUMERIC = {"number", "integer"}
AGGREGATES = {"sum", "avg", "min", "max", "count", "distinct_count", "count_rows"}
SCALAR_FUNCTIONS = {
    "abs": ("number", "number"), "lower": ("text", "text"), "upper": ("text", "text"),
    "trim": ("text", "text"), "length": ("text", "integer"),
    "year": ("date", "integer"), "month": ("date", "integer"), "day": ("date", "integer"),
}
WINDOW_FUNCTIONS = {"moving_avg", "moving_sum", "running_sum", "lag"}
FUNCTIONS = sorted(WINDOW_FUNCTIONS | AGGREGATES | SCALAR_FUNCTIONS.keys() |
                   {"if_else", "coalesce", "is_null", "concat", "date_value", "days_between"})
BINOPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}
COMPARISONS = {ast.Eq: "=", ast.NotEq: "<>", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}


class ExpressionError(ValueError):
    def __init__(self, message, node=None):
        super().__init__(message)
        self.line = getattr(node, "lineno", 1) or 1
        self.column = (getattr(node, "col_offset", 0) or 0) + 1


@dataclass(frozen=True)
class Fragment:
    sql: str
    kind: Kind | None
    parameters: tuple = ()


def same_kind(left, right, node):
    if left == right or right is None:
        return left
    if left is None:
        return right
    if left in NUMERIC and right in NUMERIC:
        return "number"
    raise ExpressionError("Expression operands have incompatible types", node)


def require(fragment, kind, node):
    if fragment.kind is None or fragment.kind == kind or kind == "number" and fragment.kind in NUMERIC:
        return
    raise ExpressionError(f"Expected a {kind} argument", node)


def call_sql(sql, items, kind):
    return Fragment(sql, kind, tuple(value for item in items for value in item.parameters))


class Compiler:
    def __init__(self, columns, quote, dialect="impala"):
        self.columns = columns
        self.quote = quote
        self.dialect = dialect

    def compile(self, expression, *, grouped=False):
        try:
            node = ast.parse(expression, mode="eval").body
        except (SyntaxError, ValueError) as error:
            position = ast.Constant(None)
            position.lineno = getattr(error, "lineno", 1) or 1
            position.col_offset = (getattr(error, "offset", 1) or 1) - 1
            raise ExpressionError("Invalid expression syntax", position) from None
        if sum(1 for _ in ast.walk(node)) > 128:
            raise ExpressionError("Expression exceeds the complexity limit", node)
        window = None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in WINDOW_FUNCTIONS:
            name = node.func.id
            expected = 1 if name == "running_sum" else 2
            if not grouped or len(node.args) != expected or node.keywords:
                raise ExpressionError("Window function needs an aggregate and a valid window size", node)
            periods = 0
            if expected == 2:
                size = node.args[1]
                if not isinstance(size, ast.Constant) or type(size.value) is not int or not 1 <= size.value <= 100:
                    raise ExpressionError("Window size must be an integer from 1 to 100", size)
                periods = size.value
            node, window = node.args[0], (name, periods)
        output = self.visit(node, grouped)
        if output.kind is None:
            raise ExpressionError("Expression needs a known result type", node)
        if window is not None and window[0] != "lag":
            require(output, "number", node)
            if window[0] == "moving_avg":
                output = Fragment(output.sql, "number", output.parameters)
        return output, window

    def visit(self, node, grouped):
        if isinstance(node, ast.Constant):
            value = node.value
            if value is None:
                return Fragment("NULL", None)
            if type(value) is bool:
                return Fragment("?", "boolean", (value,))
            if type(value) is int and abs(value) <= 2**63 - 1:
                return Fragment("?", "integer", (value,))
            if type(value) is float and math.isfinite(value):
                return Fragment("?", "number", (value,))
            if isinstance(value, str) and len(value) <= 512 and "\x00" not in value:
                return Fragment("?", "text", (value,))
            raise ExpressionError("Unsupported literal", node)
        if isinstance(node, ast.Name):
            if node.id not in self.columns:
                raise ExpressionError("Unknown column", node)
            if grouped:
                raise ExpressionError("Wrap columns in an aggregate function", node)
            return Fragment(self.quote(node.id), self.columns[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in (*BINOPS, ast.Div):
            a, b = self.visit(node.left, grouped), self.visit(node.right, grouped)
            require(a, "number", node.left)
            require(b, "number", node.right)
            if isinstance(node.op, ast.Div):
                return call_sql(f"(CAST({a.sql} AS DOUBLE) / NULLIF(CAST({b.sql} AS DOUBLE), 0))", (a, b), "number")
            return call_sql(f"({a.sql} {BINOPS[type(node.op)]} {b.sql})", (a, b),
                            same_kind(a.kind, b.kind, node) or "number")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd, ast.Not)):
            child = self.visit(node.operand, grouped)
            operator = "-" if isinstance(node.op, ast.USub) else "+" if isinstance(node.op, ast.UAdd) else "NOT "
            require(child, "boolean" if isinstance(node.op, ast.Not) else "number", node)
            return call_sql(f"({operator}{child.sql})", (child,), child.kind)
        if isinstance(node, ast.BoolOp):
            items = [self.visit(item, grouped) for item in node.values]
            for item in items:
                require(item, "boolean", node)
            operator = " AND " if isinstance(node.op, ast.And) else " OR "
            return call_sql("(" + operator.join(item.sql for item in items) + ")", items, "boolean")
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in COMPARISONS:
            a, b = self.visit(node.left, grouped), self.visit(node.comparators[0], grouped)
            same_kind(a.kind, b.kind, node)
            if a.kind is None or b.kind is None:
                raise ExpressionError("Use is_null to test for Null", node)
            return call_sql(f"({a.sql} {COMPARISONS[type(node.ops[0])]} {b.sql})", (a, b), "boolean")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            return self.function(node, grouped)
        raise ExpressionError("Unsupported expression operation", node)

    def function(self, node, grouped):
        name = node.func.id
        if name in AGGREGATES:
            if not grouped:
                raise ExpressionError("Aggregate functions are available in measures", node)
            if name == "count_rows" and not node.args:
                return Fragment("COUNT(*)", "integer")
            if name == "count_rows" or len(node.args) != 1:
                raise ExpressionError("Invalid aggregate argument count", node)
            item = self.visit(node.args[0], False)
            if name in {"sum", "avg"}:
                require(item, "number", node)
                if item.kind is None:
                    raise ExpressionError("Aggregate requires a typed numeric value", node)
            if name in {"count", "distinct_count"} and item.kind is None:
                return Fragment("COUNT(CAST(NULL AS INT))", "integer")
            kind = "integer" if name in {"count", "distinct_count"} else "number" if name == "avg" else item.kind
            sql = f"COUNT(DISTINCT {item.sql})" if name == "distinct_count" else f"{name.upper()}({item.sql})"
            return call_sql(sql, (item,), kind)
        if name not in FUNCTIONS or name in WINDOW_FUNCTIONS:
            raise ExpressionError("Function is outside the allowed expression syntax", node)
        if name == "date_value" and len(node.args) == 1:
            argument = node.args[0]
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                try:
                    if date.fromisoformat(argument.value).isoformat() == argument.value:
                        return Fragment("CAST(? AS DATE)", "date", (argument.value,))
                except ValueError:
                    pass
            raise ExpressionError("Use an ISO date literal YYYY-MM-DD", argument)
        items = [self.visit(item, grouped) for item in node.args]
        if name == "days_between" and len(items) == 2:
            start, end = items
            require(start, "date", node)
            require(end, "date", node)
            if self.dialect == "duckdb":
                return call_sql(f"DATE_DIFF('day', {start.sql}, {end.sql})", items, "integer")
            return call_sql(f"DATEDIFF({end.sql}, {start.sql})", [end, start], "integer")
        if name in SCALAR_FUNCTIONS and len(items) == 1:
            expected, output = SCALAR_FUNCTIONS[name]
            require(items[0], expected, node)
            return call_sql(f"{name.upper()}({items[0].sql})", items, output)
        if name == "is_null" and len(items) == 1:
            return call_sql(f"({items[0].sql} IS NULL)", items, "boolean")
        if name == "if_else" and len(items) == 3:
            condition, yes, no = items
            require(condition, "boolean", node)
            kind = same_kind(yes.kind, no.kind, node)
            return call_sql(f"(CASE WHEN {condition.sql} THEN {yes.sql} ELSE {no.sql} END)", items, kind)
        if name in {"coalesce", "concat"} and 2 <= len(items) <= 8:
            kind = None if name == "coalesce" else "text"
            for item in items:
                kind = same_kind(kind, item.kind, node)
            arguments = ', '.join(item.sql for item in items)
            if name == "concat":
                missing = " OR ".join(f"{item.sql} IS NULL" for item in items)
                return call_sql(f"CASE WHEN {missing} THEN NULL ELSE CONCAT({arguments}) END", items + items, kind)
            return call_sql(f"COALESCE({arguments})", items, kind)
        raise ExpressionError("Invalid function argument count", node)
