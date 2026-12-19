"""Explain selected Python errors using their recorded diagnostics and source."""

import ast
from collections.abc import Callable
import re


_DIAGNOSTIC_LOCATION = r"(?: \([^\r\n]+, line [1-9][0-9]*\))?"
_EXPECTED_COLON = re.compile(r"expected ':'" + _DIAGNOSTIC_LOCATION)
_EXPECTED_BLOCK = re.compile(
    r"expected an indented block(?: after [^()\r\n]+ on line (?P<header_line>[1-9][0-9]{0,8}))?"
    + _DIAGNOSTIC_LOCATION
)
_STATEMENT_HEADER = re.compile(
    r"(async[ \t]+(?:def|for|with)|if|elif|else|for|while|def|class|try|except|finally|with|match|case)\b"
)
_UNDEFINED_NAME = re.compile(r"name '([^']+)' is not defined")
_LOCAL_SCOPES = (
    ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp,
)


def _missing_colon_hint(
    message: str | None, source_lines: list[str], error_line: int | None
) -> str | None:
    if _EXPECTED_COLON.fullmatch(message or "") is None:
        return None
    if error_line is None or not 1 <= error_line <= len(source_lines):
        return "Python expected a colon (:)."

    header = _STATEMENT_HEADER.match(source_lines[error_line - 1].lstrip())
    if header is None:
        return f"Python expected a colon (:) at the end of the header on line {error_line}."
    keyword = " ".join(header[1].split())
    return f"The '{keyword}' header on line {error_line} needs a colon (:) at the end."


def _expected_block_hint(
    message: str | None, source_lines: list[str], error_line: int | None
) -> str | None:
    diagnostic = _EXPECTED_BLOCK.fullmatch(message or "")
    if diagnostic is None:
        return None

    # Python can report the first unindented statement several lines after its header.
    header_line = int(diagnostic["header_line"] or 0)
    if 1 <= header_line <= len(source_lines) and (error_line is None or header_line <= error_line):
        header = _STATEMENT_HEADER.match(source_lines[header_line - 1].lstrip())
        if header is not None:
            keyword = " ".join(header[1].split())
            return f"Start the block one indentation level deeper than the '{keyword}' header on line {header_line}."

    return "Python expected an indented block. Start the block one indentation level deeper than its header."


def name_typo_hint(
    message: str | None, source_lines: list[str], error_line: int | None
) -> str | None:
    """Suggest one nearby, previously assigned spelling when the source supports it."""
    match = _UNDEFINED_NAME.fullmatch(message or "")
    if match is None or error_line is None or not 1 <= error_line <= len(source_lines):
        return None

    missing = match[1]
    if len(missing) < 4 or not missing.isidentifier():
        return None

    try:
        tree = ast.parse("\n".join(source_lines))
    except (SyntaxError, ValueError, RecursionError):
        return None

    earlier_names = set()
    for stmt in tree.body:
        if stmt.end_lineno >= error_line:
            # Restrict the hint to a reference in a simple module-level statement.
            if not isinstance(stmt, (ast.Expr, ast.Assign, ast.AnnAssign)):
                return None
            nodes = list(ast.walk(stmt))
            if any(isinstance(node, _LOCAL_SCOPES) for node in nodes):
                return None
            if not any(
                isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
                and node.id == missing and node.lineno == error_line
                for node in nodes
            ):
                return None
            break

        if isinstance(stmt, ast.Assign):
            earlier_names.update(target.id for target in stmt.targets if isinstance(target, ast.Name))
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None and isinstance(stmt.target, ast.Name):
            earlier_names.add(stmt.target.id)
        elif isinstance(stmt, ast.Delete):
            earlier_names.difference_update(target.id for target in stmt.targets if isinstance(target, ast.Name))
    else:
        return None

    if missing in earlier_names:
        return None
    matches = [name for name in earlier_names if _one_spelling_edit(missing, name)]
    if len(matches) != 1:
        return None
    return f"Python couldn't find '{missing}'. Did you mean '{matches[0]}', assigned earlier in this cell?"


def _one_spelling_edit(original: str, candidate: str) -> bool:
    """Match one insertion, deletion, substitution, or adjacent swap."""
    if len(original) == len(candidate):
        changes = [i for i, (a, b) in enumerate(zip(original, candidate)) if a != b]
        return len(changes) == 1 or (
            len(changes) == 2 and changes[1] == changes[0] + 1
            and original[changes[0]:changes[1] + 1] == candidate[changes[0]:changes[1] + 1][::-1]
        )

    shorter, longer = sorted((original, candidate), key=len)
    if len(longer) != len(shorter) + 1:
        return False
    first_difference = next(
        (i for i, (a, b) in enumerate(zip(shorter, longer)) if a != b), len(shorter)
    )
    return shorter[first_difference:] == longer[first_difference + 1:]


def _expression_on_error_line(
    source_lines: list[str], error_line: int | None,
    select: Callable[[ast.expr], ast.expr | None],
) -> str | None:
    """Return a short source expression when exactly one candidate matches."""
    if error_line is None or not 1 <= error_line <= len(source_lines):
        return None

    source = "\n".join(source_lines)
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return None

    matches = [
        expression
        for node in ast.walk(tree)
        if isinstance(node, ast.expr) and node.lineno <= error_line <= node.end_lineno
        if (expression := select(node)) is not None
    ]
    if len(matches) != 1:
        return None
    segment = ast.get_source_segment(source, matches[0])
    if segment is None or len(segment) > 80 or not segment.isprintable():
        return None
    return segment


_SEQUENCE_INDEX_MESSAGES = {
    "list index out of range",
    "list assignment index out of range",
    "tuple index out of range",
    "string index out of range",
}


def _index_hint(
    message: str | None, source_lines: list[str], error_line: int | None
) -> str | None:
    if message not in _SEQUENCE_INDEX_MESSAGES:
        return None

    lookup = _expression_on_error_line(
        source_lines, error_line,
        lambda node: node if isinstance(node, ast.Subscript) and not isinstance(node.slice, ast.Slice) else None,
    )
    if lookup is None:
        return None
    return f"Check '{lookup}'. That position does not exist. Check the sequence length before using the index."


def _key_hint(
    message: str | None, source_lines: list[str], error_line: int | None
) -> str | None:
    if not message or not message.startswith(("'", '"')):
        return None

    def matching_lookup(node: ast.expr) -> ast.expr | None:
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
            key = node.slice
            if isinstance(key, ast.Constant) and isinstance(key.value, str) and repr(key.value) == message:
                return node
        return None

    lookup = _expression_on_error_line(source_lines, error_line, matching_lookup)
    if lookup is None:
        return None
    return f"The key {message} was missing. Check the keys available before using '{lookup}'."


_ZERO_DIVISION_OPERATORS = {
    "division by zero": (ast.Div,),
    "integer division or modulo by zero": (ast.FloorDiv, ast.Mod),
    "float division by zero": (ast.Div,),
    "float floor division by zero": (ast.FloorDiv,),
    "float modulo": (ast.Mod,),
    "modulo by zero": (ast.Mod,),
    "complex division by zero": (ast.Div,),
}


def _zero_division_hint(
    message: str | None, source_lines: list[str], error_line: int | None
) -> str | None:
    operators = _ZERO_DIVISION_OPERATORS.get(message)
    if operators is None:
        return None

    divisor = _expression_on_error_line(
        source_lines, error_line,
        lambda node: node.right
        if isinstance(node, ast.BinOp) and isinstance(node.op, operators)
        else None,
    )
    if divisor is None:
        return None
    return f"'{divisor}' evaluated to zero. Check it before performing the calculation."


_ERROR_HINTS = {
    "NameError": ("name_typo", name_typo_hint),
    "SyntaxError": ("missing_colon", _missing_colon_hint),
    "IndentationError": ("expected_indented_block", _expected_block_hint),
    "IndexError": ("sequence_index_out_of_range", _index_hint),
    "KeyError": ("dict_key_not_found", _key_hint),
    "ZeroDivisionError": ("zero_divisor", _zero_division_hint),
}


def explain_error(
    error_type: str | None, message: str | None, source_lines: list[str], error_line: int | None
) -> tuple[str, str] | None:
    """Return a sub-pattern and explanation when a supported rule applies."""
    rule = _ERROR_HINTS.get(error_type)
    if rule is None:
        return None

    sub_pattern, explain = rule
    hint = explain(message, source_lines, error_line)
    return (sub_pattern, hint) if hint is not None else None
