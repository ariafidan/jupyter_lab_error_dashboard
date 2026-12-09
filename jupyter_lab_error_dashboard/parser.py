#  It parses juxl_logs/raw_statements.jsonl, extracts all cell executions and Python errors, 
# tracks resolved vs. recurring errors per cell, and attaches pedagogical explanations and fix tips

from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from typing import Any

LOG_FILE = Path("juxl_logs") / "raw_statements.jsonl"

PEDAGOGICAL_GUIDES: dict[str, dict[str, str]] = {
    "SyntaxError": {
        "title": "Syntax Error (Grammar Rule Violation)",
        "explanation": "Python could not parse your code because a symbol, colon, bracket, or keyword is missing or misplaced.",
        "tip": "Check the line indicated by the caret (^) and the line right above it for missing colons (:), unclosed parentheses (), or mismatched quotes.",
    },
    "IndentationError": {
        "title": "Indentation Error (Block Alignment)",
        "explanation": "Python uses whitespace to define code blocks, and the spacing on this line does not match the surrounding block.",
        "tip": "Use a consistent 4 spaces per indentation level and avoid mixing tabs and spaces.",
    },
    "NameError": {
        "title": "Name Error (Undefined Variable or Function)",
        "explanation": "You tried to use a variable, function, or module name that has not been defined yet in the current kernel session.",
        "tip": "Check for typos in the variable name and make sure the cell where it is defined has already been executed.",
    },
    "TypeError": {
        "title": "Type Error (Incompatible Data Types)",
        "explanation": "An operation or function was applied to an object of an inappropriate data type (for example, adding a string to an integer).",
        "tip": "Inspect the types of your variables using type(...) and convert them explicitly (e.g., int(), str(), float()) if needed.",
    },
    "ValueError": {
        "title": "Value Error (Invalid Value for Type)",
        "explanation": "The data type is right, but the actual value is outside what the function accepts (for example, int('abc')).",
        "tip": "Print or validate the input value right before the failing line to ensure it matches the expected format or range.",
    },
    "IndexError": {
        "title": "Index Error (Sequence Out of Range)",
        "explanation": "You tried to access a position in a list, tuple, or string that does not exist.",
        "tip": "Remember Python uses 0-based indexing: a list of length N has valid indices from 0 to N - 1.",
    },
    "KeyError": {
        "title": "Key Error (Missing Dictionary Key)",
        "explanation": "You tried to look up a key in a dictionary or DataFrame column that is not present.",
        "tip": "Check available keys with .keys() or use dict.get(key, default) to safely handle missing keys.",
    },
    "AttributeError": {
        "title": "Attribute Error (Missing Method or Property)",
        "explanation": "The object you are working with does not have the method or attribute you tried to call.",
        "tip": "Check if the variable is None or a different type than expected, and verify the method spelling.",
    },
    "ZeroDivisionError": {
        "title": "Zero Division Error",
        "explanation": "Your calculation attempted to divide a number by zero.",
        "tip": "Add a condition (if denominator != 0:) before dividing to guard against zero values.",
    },
    "ModuleNotFoundError": {
        "title": "Module Not Found Error",
        "explanation": "Python cannot find the library you tried to import in the active kernel environment.",
        "tip": "Verify the package spelling or install it in your active environment.",
    },
}

DEFAULT_GUIDE: dict[str, str] = {
    "title": "Python Runtime Exception",
    "explanation": "An exception occurred while executing this notebook cell.",
    "tip": "Read the bottom line of the traceback first—it shows the exact error type and reason—then inspect the highlighted line number.",
}


def _find_extension_value(extensions: dict[str, Any], keywords: tuple[str, ...]) -> Any:
    """Find the first extension value whose URI key contains any of the keywords."""
    for key, val in extensions.items():
        lower_key = key.lower()
        if any(kw in lower_key for kw in keywords):
            return val
    return None


def _extract_error_details(stmt: dict[str, Any]) -> dict[str, Any] | None:
    """Extract structured error info if an xAPI statement represents a failed cell execution."""
    verb_id = stmt.get("verb", {}).get("id", "").lower()
    result = stmt.get("result", {})
    context = stmt.get("context", {})
    obj = stmt.get("object", {})

    res_ext = result.get("extensions", {}) if isinstance(result, dict) else {}
    ctx_ext = context.get("extensions", {}) if isinstance(context, dict) else {}
    obj_ext = (
        obj.get("definition", {}).get("extensions", {})
        if isinstance(obj, dict)
        else {}
    )
    all_ext = {**obj_ext, **ctx_ext, **res_ext}

    success = result.get("success") if isinstance(result, dict) else None
    raw_error = _find_extension_value(
        all_ext, ("error", "exception", "traceback", "ename", "evalue")
    )
    response_text = result.get("response", "") if isinstance(result, dict) else ""

    is_error = (
        success is False
        or "error" in verb_id
        or "fail" in verb_id
        or raw_error is not None
    )

    if not is_error:
        return None

    ename = "PythonError"
    evalue = ""
    traceback_lines: list[str] = []

    if isinstance(raw_error, dict):
        ename = str(raw_error.get("ename") or raw_error.get("type") or raw_error.get("name") or ename)
        evalue = str(raw_error.get("evalue") or raw_error.get("message") or raw_error.get("value") or "")
        tb = raw_error.get("traceback")
        if isinstance(tb, list):
            traceback_lines = [str(line) for line in tb]
        elif isinstance(tb, str):
            traceback_lines = tb.splitlines()
    elif isinstance(raw_error, str) and raw_error.strip():
        lines = raw_error.strip().splitlines()
        traceback_lines = lines
        last_line = lines[-1]
        if ":" in last_line:
            ename, evalue = [part.strip() for part in last_line.split(":", 1)]
        else:
            ename = last_line.strip()

    if not evalue and isinstance(response_text, str) and response_text.strip():
        lines = response_text.strip().splitlines()
        if not traceback_lines:
            traceback_lines = lines
        last_line = lines[-1]
        if ":" in last_line and ename == "PythonError":
            ename, evalue = [part.strip() for part in last_line.split(":", 1)]
        elif not evalue:
            evalue = last_line

    cell_code = _find_extension_value(all_ext, ("code", "input", "source", "cellcontent"))
    if isinstance(cell_code, dict):
        cell_code = cell_code.get("code") or cell_code.get("input") or json.dumps(cell_code)

    cell_id = obj.get("id", "unknown-cell")
    notebook_name = (
        obj.get("definition", {}).get("name", {}).get("en")
        or obj.get("definition", {}).get("name", {}).get("de")
        or "Notebook"
    )
    timestamp = stmt.get("timestamp") or datetime.now().isoformat()

    guide = PEDAGOGICAL_GUIDES.get(ename, DEFAULT_GUIDE)

    return {
        "id": stmt.get("id", f"{cell_id}-{timestamp}"),
        "timestamp": timestamp,
        "cell_id": cell_id,
        "notebook": notebook_name,
        "ename": ename,
        "evalue": evalue or "No error message provided.",
        "traceback": traceback_lines,
        "code": str(cell_code) if cell_code is not None else "",
        "guide": guide,
    }


def parse_dashboard_analytics(log_file: Path = LOG_FILE) -> dict[str, Any]:
    """Read raw xAPI JSONL logs and aggregate metrics for the pedagogical error dashboard."""
    total_statements = 0
    total_executions = 0
    errors: list[dict[str, Any]] = []
    cell_last_failed: dict[str, bool] = {}
    resolved_count = 0

    if log_file.exists():
        with log_file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    stmt = json.loads(line)
                except json.JSONDecodeError:
                    continue

                total_statements += 1
                verb_id = stmt.get("verb", {}).get("id", "").lower()
                cell_id = stmt.get("object", {}).get("id", "unknown-cell")
                is_exec = any(k in verb_id for k in ("execut", "ran", "run", "evaluat"))

                err = _extract_error_details(stmt)
                if err is not None:
                    total_executions += 1
                    errors.append(err)
                    cell_last_failed[cell_id] = True
                elif is_exec:
                    total_executions += 1
                    if cell_last_failed.get(cell_id):
                        resolved_count += 1
                        cell_last_failed[cell_id] = False

    type_counts = Counter(err["ename"] for err in errors)
    breakdown = [
        {
            "ename": ename,
            "count": count,
            "guide": PEDAGOGICAL_GUIDES.get(ename, DEFAULT_GUIDE),
        }
        for ename, count in type_counts.most_common()
    ]

    most_common_error = breakdown[0]["ename"] if breakdown else "None"
    error_rate = (
        round((len(errors) / total_executions) * 100, 1)
        if total_executions > 0
        else 0.0
    )

    return {
        "summary": {
            "total_statements": total_statements,
            "total_executions": total_executions,
            "total_errors": len(errors),
            "resolved_errors": resolved_count,
            "error_rate": error_rate,
            "most_common_error": most_common_error,
        },
        "breakdown": breakdown,
        "recent_errors": list(reversed(errors[-50:])),
    }
