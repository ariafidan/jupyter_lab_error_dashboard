#  It parses juxl_logs/raw_statements.jsonl, extracts all cell executions and Python errors, 
# tracks resolved vs. recurring errors per cell, and attaches pedagogical explanations and fix tips
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any

LOG_FILE = Path("juxl_logs") / "raw_statements.jsonl"
ANSI_ESCAPE_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
CELL_LINE_RE = re.compile(r"Cell In\[\d+\],\s*line\s*(\d+)")

EXT_ERROR_MSG = (
    "https://xapi.elearn.rwth-aachen.de/definitions/projectJupyter/"
    "extensions/result/errorMessage"
)
EXT_CELL_OUTPUT = (
    "https://xapi.elearn.rwth-aachen.de/definitions/projectJupyter/"
    "extensions/result/cellOutput"
)
EXT_CELL_CONTENT = (
    "https://xapi.elearn.rwth-aachen.de/definitions/projectJupyter/"
    "extensions/activity/content"
)
EXT_FILEPATH = (
    "https://xapi.elearn.rwth-aachen.de/definitions/generic/"
    "extensions/activity/filepath"
)

DEFAULT_CATEGORY_MAP: dict[str, str] = {
    "SyntaxError": "critical",
    "IndentationError": "critical",
    "ImportError": "critical",
    "ModuleNotFoundError": "critical",
    "NameError": "warning",
    "TypeError": "warning",
    "ValueError": "warning",
    "KeyError": "warning",
    "IndexError": "warning",
    "AttributeError": "warning",
    "ZeroDivisionError": "warning",
    "FileNotFoundError": "warning",
    "UnboundLocalError": "hint",
}

IDLE_THRESHOLD_SECONDS = 120


def _strip_ansi(text: str) -> str:
    return ANSI_ESCAPE_RE.sub("", text)


def _parse_iso_timestamp(ts: str) -> datetime:
    cleaned = ts.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return datetime.now(timezone.utc)


def _format_iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_juxl_error_payload(raw_payload: Any) -> tuple[str, str, list[str]]:
    parsed = raw_payload
    if isinstance(raw_payload, str) and raw_payload.strip():
        try:
            parsed = json.loads(raw_payload)
        except json.JSONDecodeError:
            lines = [_strip_ansi(line) for line in raw_payload.strip().splitlines()]
            return "PythonError", lines[-1] if lines else "", lines

    if isinstance(parsed, list):
        for item in parsed:
            if isinstance(item, dict) and (
                item.get("output_type") == "error" or "ename" in item
            ):
                ename = str(item.get("ename") or "PythonError")
                evalue = _strip_ansi(str(item.get("evalue") or ""))
                raw_tb = item.get("traceback") or []
                tb_lines = [
                    _strip_ansi(str(line))
                    for line in (
                        raw_tb if isinstance(raw_tb, list) else str(raw_tb).splitlines()
                    )
                ]
                return ename, evalue, tb_lines

    return "PythonError", "", []


def _extract_pointer_from_traceback(
    tb_lines: list[str], source_lines: list[str]
) -> tuple[int | None, int | None, str | None]:
    """Extract errorLine, PEP 657 columnOffset, and faultyToken from Python 3.11 traceback."""
    error_line: int | None = None
    column_offset: int | None = None
    faulty_token: str | None = None

    for idx, line in enumerate(tb_lines):
        match = CELL_LINE_RE.search(line)
        if match:
            error_line = int(match.group(1))

        stripped = line.strip()
        if stripped and set(stripped) <= {"~", "^", " "} and "^" in stripped:
            caret_pos = line.find("^")
            if caret_pos >= 0:
                column_offset = caret_pos
                if idx > 0:
                    prev_line = tb_lines[idx - 1]
                    start = line.find("~") if "~" in line else caret_pos
                    end = max(line.rfind("~"), line.rfind("^")) + 1
                    if 0 <= start < end <= len(prev_line):
                        faulty_token = prev_line[start:end].strip() or None

    if error_line is None and source_lines:
        error_line = 1

    return error_line, column_offset, faulty_token


def _compute_active_seconds(
    start_dt: datetime, end_dt: datetime, all_timestamps: list[datetime]
) -> tuple[int, int]:
    """Compute active time between two events, excluding idle gaps > 120s."""
    total = max(0, int((end_dt - start_dt).total_seconds()))
    if total == 0:
        return 0, 0

    in_range = [t for t in all_timestamps if start_dt <= t <= end_dt]
    if len(in_range) < 2:
        if total > IDLE_THRESHOLD_SECONDS:
            return IDLE_THRESHOLD_SECONDS, total - IDLE_THRESHOLD_SECONDS
        return total, 0

    idle_excluded = 0
    for prev_t, curr_t in zip(in_range, in_range[1:]):
        gap = int((curr_t - prev_t).total_seconds())
        if gap > IDLE_THRESHOLD_SECONDS:
            idle_excluded += gap - IDLE_THRESHOLD_SECONDS

    active = max(0, total - idle_excluded)
    return active, idle_excluded


def normalize_juxl_logs(log_file: Path = LOG_FILE) -> dict[str, Any]:
    """Convert raw juxl JSONL statements into Shared Data Contract v1.1."""
    raw_records: list[tuple[datetime, dict[str, Any]]] = []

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

                verb_id = stmt.get("verb", {}).get("id", "").lower()
                result = stmt.get("result") if isinstance(stmt.get("result"), dict) else {}
                res_ext = (
                    result.get("extensions", {})
                    if isinstance(result.get("extensions"), dict)
                    else {}
                )
                raw_err = res_ext.get(EXT_ERROR_MSG) or res_ext.get(EXT_CELL_OUTPUT)
                is_run = verb_id.endswith("/run") or verb_id.endswith("/executed")

                if is_run or result.get("success") is False or raw_err:
                    ts_str = str(stmt.get("timestamp") or datetime.now(timezone.utc).isoformat())
                    raw_records.append((_parse_iso_timestamp(ts_str), stmt))

    raw_records.sort(key=lambda item: item[0])
    all_timestamps = [dt for dt, _ in raw_records]

    events: list[dict[str, Any]] = []
    open_errors_by_cell: dict[str, list[dict[str, Any]]] = {}

    for idx, (dt, stmt) in enumerate(raw_records, start=1):
        event_id = f"evt-{idx:03d}"
        iso_ts = _format_iso_z(dt)

        obj = stmt.get("object", {}) if isinstance(stmt.get("object"), dict) else {}
        raw_cell_id = str(obj.get("id") or f"cell-{idx}")
        cell_id = raw_cell_id.split("/")[-1]

        obj_ext = obj.get("definition", {}).get("extensions", {})
        raw_code = str(obj_ext.get(EXT_CELL_CONTENT) or "")
        source_lines = raw_code.splitlines() if raw_code else []

        result = stmt.get("result") if isinstance(stmt.get("result"), dict) else {}
        res_ext = (
            result.get("extensions", {})
            if isinstance(result.get("extensions"), dict)
            else {}
        )
        raw_err = res_ext.get(EXT_ERROR_MSG) or res_ext.get(EXT_CELL_OUTPUT)

        ename, evalue, tb_lines = _parse_juxl_error_payload(raw_err)
        is_error = result.get("success") is False or (
            bool(raw_err) and (ename != "PythonError" or bool(evalue))
        )

        if is_error:
            err_line, col_offset, faulty_token = _extract_pointer_from_traceback(
                tb_lines, source_lines
            )
            category = DEFAULT_CATEGORY_MAP.get(ename, "warning")
            event_obj: dict[str, Any] = {
                "eventId": event_id,
                "timestamp": iso_ts,
                "cellId": cell_id,
                "executionCount": idx,
                "outcome": "error",
                "category": category,
                "errorType": ename,
                "errorSubPattern": None,
                "rawMessage": evalue or "Execution failed.",
                "plainExplanation": None,
                "codeContext": (
                    {
                        "sourceLines": source_lines,
                        "errorLine": err_line,
                        "columnOffset": col_offset,
                        "faultyToken": faulty_token,
                    }
                    if source_lines
                    else None
                ),
                "variableSnapshot": None,
                "fixLink": None,
                "_dt": dt,
            }
            events.append(event_obj)
            open_errors_by_cell.setdefault(cell_id, []).append(event_obj)
        else:
            success_event: dict[str, Any] = {
                "eventId": event_id,
                "timestamp": iso_ts,
                "cellId": cell_id,
                "executionCount": idx,
                "outcome": "success",
                "category": None,
                "errorType": None,
                "errorSubPattern": None,
                "rawMessage": None,
                "plainExplanation": None,
                "codeContext": (
                    {
                        "sourceLines": source_lines,
                        "errorLine": None,
                        "columnOffset": None,
                        "faultyToken": None,
                    }
                    if source_lines
                    else None
                ),
                "variableSnapshot": None,
                "fixLink": None,
            }
            events.append(success_event)

            pending = open_errors_by_cell.pop(cell_id, [])
            for err_evt in pending:
                active_sec, idle_sec = _compute_active_seconds(
                    err_evt["_dt"], dt, all_timestamps
                )
                broken_lines = (
                    err_evt["codeContext"]["sourceLines"]
                    if err_evt.get("codeContext")
                    else []
                )
                err_evt["fixLink"] = {
                    "status": "resolved",
                    "fixEventId": event_id,
                    "resolvedTimestamp": iso_ts,
                    "activeTimeToFixSeconds": active_sec,
                    "idleSecondsExcluded": idle_sec,
                    "brokenCode": "\n".join(broken_lines),
                    "fixedCode": "\n".join(source_lines),
                }

    for evt in events:
        evt.pop("_dt", None)

    start_time = (
        events[0]["timestamp"]
        if events
        else _format_iso_z(datetime.now(timezone.utc))
    )
    end_time = events[-1]["timestamp"] if events else start_time

    return {
        "schemaVersion": "1.1",
        "sourceType": "juxl_import",
        "sessionId": f"session-{start_time[:10]}",
        "sessionStartTime": start_time,
        "sessionEndTime": end_time,
        "privacyMode": "pseudonymous",
        "events": events,
    }
