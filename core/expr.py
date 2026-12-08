"""Conditions used by skip_if, when, check and verify.

Example:  input.online and input.platform in ['ps5', 'xbox']

Only names, values, comparisons, and/or/not, `in` and lists are allowed.
There are no function calls, so a data file can never run code.
"""
import ast
import operator


class ExprError(Exception):
    pass


WORDS = {"true": True, "false": False, "null": None,
         "True": True, "False": False, "None": None}

COMPARE = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne,
    ast.Lt: operator.lt, ast.LtE: operator.le,
    ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def parse(text):
    try:
        return ast.parse(str(text).strip(), mode="eval").body
    except SyntaxError as err:
        raise ExprError(f"cannot read condition '{text}': {err.msg}")


def names(text):
    """The dotted names a condition uses, e.g. ['input.online', 'probe.have_label']."""
    found = []
    _collect(parse(text), found)
    return found


def _collect(node, found):
    path = _dotted(node)
    if path:
        if path[0] not in WORDS:
            found.append(".".join(path))
        return
    if not isinstance(node, _ALLOWED):
        raise ExprError(f"not allowed in a condition: {type(node).__name__}")
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, (ast.boolop, ast.cmpop, ast.unaryop, ast.expr_context)):
            _collect(child, found)


_ALLOWED = (ast.BoolOp, ast.UnaryOp, ast.Compare, ast.Constant, ast.List, ast.Tuple)


def _dotted(node):
    """['input', 'branch'] for the node `input.branch`, else None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return list(reversed(parts))
    return None


def evaluate(text, scope):
    """Work out a condition. `scope.lookup(['input', 'branch'])` gives the values."""
    return _eval(parse(text), scope)


def _eval(node, scope):
    path = _dotted(node)
    if path:
        if len(path) == 1 and path[0] in WORDS:
            return WORDS[path[0]]
        return scope.lookup(path)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval(item, scope) for item in node.elts]
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            return all(_eval(value, scope) for value in node.values)
        return any(_eval(value, scope) for value in node.values)
    if isinstance(node, ast.UnaryOp):
        value = _eval(node.operand, scope)
        if isinstance(node.op, ast.Not):
            return not value
        if isinstance(node.op, ast.USub):
            return -value
    if isinstance(node, ast.Compare):
        left = _eval(node.left, scope)
        for op, right_node in zip(node.ops, node.comparators):
            right = _eval(right_node, scope)
            if type(op) not in COMPARE:
                raise ExprError(f"not allowed in a condition: {type(op).__name__}")
            try:
                if not COMPARE[type(op)](left, right):
                    return False
            except TypeError:
                raise ExprError(f"cannot compare {left!r} with {right!r}")
            left = right
        return True
    raise ExprError(f"not allowed in a condition: {type(node).__name__}")
