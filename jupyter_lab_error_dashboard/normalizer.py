"""Normalize Juxl execution statements and reconstruct observed reruns."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any
import unicodedata

LOG_FILE = Path("juxl_logs") / "raw_statements.jsonl"

JUPYTER = "https://xapi.elearn.rwth-aachen.de/definitions/projectJupyter"
GENERIC = "https://xapi.elearn.rwth-aachen.de/definitions/generic"
RUN_VERBS = {
    JUPYTER + "/verbs/run",
    JUPYTER + "/verbs/executed",
    "http://adlnet.gov/expapi/verbs/executed",
}
CELL_TYPE = JUPYTER + "/activities/codeCell"
NOTEBOOK_TYPE = JUPYTER + "/activities/jupyterNotebook"
DELETED = GENERIC + "/verbs/deleted"
NOTEBOOK_BOUNDARIES = {GENERIC + "/verbs/opened", GENERIC + "/verbs/closed"}
PLATFORM_TYPE = JUPYTER + "/activities/jupyterlab"
RELEVANT_VERBS = RUN_VERBS | {DELETED} | NOTEBOOK_BOUNDARIES
EXT_ERROR_MSG = JUPYTER + "/extensions/result/errorMessage"
EXT_CELL_OUTPUT = JUPYTER + "/extensions/result/cellOutput"
EXT_CELL_CONTENT = JUPYTER + "/extensions/activity/content"
EXT_FILEPATH = GENERIC + "/extensions/activity/filepath"

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
CELL_FRAME_RE = re.compile(r"^\s*(?:Cell|Input) In\[(\d+)\],\s*line\s+(\d{1,12})(?:,.*)?$")
IPYTHON_FRAME_RE = re.compile(r'^\s*File "<ipython-input-(\d+)(?:-[^"]+)?>", line (\d{1,12})')
FRAME_RE = re.compile(r"^\s*(?:Cell In\[|File\s+|Input In\[)")
ARROW_RE = re.compile(r"^\s*-+>\s+(\d+) (.*)$")
POINTER_RE = re.compile(r"^ *([~^]+) *$")
SUMMARY_RE = re.compile(r"^([\w.]+)(?:: ?(.*))?$")
CHAIN_BOUNDARIES = {
    "During handling of the above exception, another exception occurred:",
    "The above exception was the direct cause of the following exception:",
}

DEFAULT_CATEGORY_MAP = {
    "SyntaxError": "critical",
    "IndentationError": "critical",
    "TabError": "critical",
    "ImportError": "critical",
    "ModuleNotFoundError": "critical",
    "UnboundLocalError": "hint",
}
IDLE_THRESHOLD_SECONDS = 120
MICROSECOND = timedelta(microseconds=1)
MICROSECONDS_PER_SECOND = timedelta(seconds=1) // MICROSECOND
MIN_TIMESTAMP = datetime.min.replace(tzinfo=timezone.utc)

NotebookScope = tuple[tuple[str, ...], str, str, str]
TimeMark = tuple[int, int, int]


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _positive_int(value: Any) -> int | None:
    return value if type(value) is int and value > 0 else None


def _parse_iso_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        return dt.astimezone(timezone.utc) if dt.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def format_utc_timestamp(value: datetime) -> str:
    precision = "seconds"
    if value.microsecond:
        precision = "microseconds" if value.microsecond % 1000 else "milliseconds"
    return value.astimezone(timezone.utc).isoformat(timespec=precision).replace("+00:00", "Z")


def _hash(value: str) -> str:
    return sha256(value.encode("utf-8", errors="surrogatepass")).hexdigest()


def _output_items(payload: Any) -> list[dict]:
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except (ValueError, RecursionError):
            return []
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return []


def _traceback_lines(value: Any) -> list[str]:
    parts = value if isinstance(value, list) else [value]
    return [
        line
        for part in parts if isinstance(part, str)
        for line in ANSI_ESCAPE_RE.sub("", part).splitlines()
    ]


def _exception_summary(lines: list[str], expected: str | None = None) -> tuple[str | None, str | None]:
    for position in range(len(lines) - 1, -1, -1):
        match = SUMMARY_RE.fullmatch(lines[position].rstrip())
        if not match:
            continue
        name, message = match.groups()
        if name == expected or (
            not expected and (name.endswith(("Error", "Exception", "Interrupt", "Exit"))
                              or (message is not None and name.rsplit(".", 1)[-1][:1].isupper()))
        ):
            details = [message or "", *lines[position + 1:]]
            return name, "\n".join(details).strip() or None
    return None, None


@dataclass
class ExceptionInfo:
    name: str | None
    message: str | None
    traceback: list[str]
    line: int | None = None
    column: int | None = None


def _extract_exception(raw_error: Any, outputs: list[dict]) -> ExceptionInfo | None:
    fallback = None
    for items in (_output_items(raw_error), outputs):
        for item in reversed(items):
            name = _text(item.get("ename"))
            output_type = item.get("output_type")
            if output_type != "error" and not (output_type is None and name):
                continue
            lines = _traceback_lines(item.get("traceback"))
            inferred_name, inferred_message = _exception_summary(lines, name)
            message = item.get("evalue")
            column = item.get("columnOffset")
            info = ExceptionInfo(
                name or inferred_name,
                ANSI_ESCAPE_RE.sub("", message) if isinstance(message, str) else inferred_message,
                lines,
                _positive_int(item.get("line")),
                column if type(column) is int and column >= 0 else None,
            )
            if info.name or info.message is not None or info.traceback:
                return info
            fallback = info
    if isinstance(raw_error, str):
        # Plain tracebacks are supported only in the dedicated exception field.
        lines = _traceback_lines(raw_error)
        name, message = _exception_summary(lines)
        if name:
            return ExceptionInfo(name, message, lines)
    return fallback


def _source_code(activity: dict) -> str | None:
    raw = _mapping(_mapping(activity.get("definition")).get("extensions")).get(EXT_CELL_CONTENT)
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list) and all(isinstance(part, str) for part in raw):
        return "".join(raw)
    return None


def _frame_location(frame: list[str], number: int, source_lines: list[str]) -> tuple | None:
    if not 1 <= number <= len(source_lines):
        return None
    source = source_lines[number - 1]
    displayed = None
    for index, line in enumerate(frame):
        arrow = ARROW_RE.fullmatch(line)
        if arrow and arrow.group(1) == str(number):
            displayed = arrow.group(2)
            prefix_width = arrow.start(2)
        elif index == 0 and line.startswith("    ") and not re.match(r"^\s+\d+\s", line):
            # Compact syntax traceback (and legacy Python File frames).
            displayed = line[4:]
            prefix_width = 4
        else:
            continue
        # Some formatters strip the indentation of the original source.
        if displayed.rstrip() == source.rstrip():
            source_indent = 0
        elif displayed.rstrip() == source.strip():
            source_indent = len(source) - len(source.lstrip())
        else:
            return None
        pointer = POINTER_RE.fullmatch(frame[index + 1]) if index + 1 < len(frame) else None
        if not pointer or "^" not in pointer.group(1):
            break
        if any(c == "\t" or unicodedata.combining(c) or unicodedata.east_asian_width(c) in "WF"
               for c in source):
            break
        offset = prefix_width - source_indent
        start = pointer.start(1) - offset
        end = pointer.end(1) - offset
        column = frame[index + 1].index("^") - offset
        if 0 <= start <= column <= len(source) and end <= len(source) + 1:
            return number, column, source[start:end] or None
        break
    return (number, None, None) if displayed is not None else None


def _error_location(info: ExceptionInfo | None, source_lines: list[str]) -> tuple:
    if info is None or not source_lines:
        return None, None, None
    if info.line is not None and info.line <= len(source_lines):
        column = info.column
        return info.line, column if column is not None and column <= len(source_lines[info.line - 1]) else None, None

    # A chained exception may have an earlier traceback with an unrelated location.
    frames = []
    cursor = None
    for line in info.traceback:
        if line.strip() in CHAIN_BOUNDARIES:
            frames.clear()
            cursor = None
        elif FRAME_RE.match(line):
            header = CELL_FRAME_RE.match(line) or IPYTHON_FRAME_RE.match(line)
            cursor = []
            frames.append((header.groups() if header else None, cursor))
        elif cursor is not None:
            cursor.append(line)

    current_count = None
    location = None
    for header, body in frames:
        if header is None:
            # After leaving this cell, deeper frames describe library/callee code.
            if current_count is not None:
                break
            continue
        count, number = header
        if current_count is not None and count != current_count:
            break
        current_count = count
        matched = _frame_location(body, int(number), source_lines)
        if matched is not None:
            location = matched
    return location or (None, None, None)


def _definition(activity: dict) -> dict:
    return _mapping(activity.get("definition"))


def _notebook(statement: dict, activity: dict) -> str | None:
    if _definition(activity).get("type") == NOTEBOOK_TYPE:
        parents = [activity]
    else:
        context = _mapping(statement.get("context"))
        parents = _mapping(context.get("contextActivities")).get("parent")
        parents = [parents] if isinstance(parents, dict) else parents
    paths = set()
    for item in parents if isinstance(parents, list) else []:
        parent = _mapping(item)
        definition = _definition(parent)
        uri = _text(parent.get("id")) or ""
        if definition.get("type") == NOTEBOOK_TYPE or uri.startswith("http://notebooks/"):
            path = _text(_mapping(definition.get("extensions")).get(EXT_FILEPATH))
            if path:
                paths.add(path)
    return paths.pop() if len(paths) == 1 else None


def _platform(context: dict) -> str:
    category = _mapping(context.get("contextActivities")).get("category")
    if isinstance(category, list):
        for item in category:
            activity = _mapping(item)
            platform_id = _text(activity.get("id"))
            if platform_id and _definition(activity).get("type") == PLATFORM_TYPE:
                return platform_id
    return _text(context.get("platform")) or ""


def _identity(statement: dict, notebook: str | None, platform: str) -> NotebookScope | None:
    actor = _mapping(statement.get("actor"))
    account = _mapping(actor.get("account"))
    home = _text(account.get("homePage"))
    name = _text(account.get("name"))
    if home and name:
        actor_id = ("account", home, name)
    else:
        actor_id = next(
            ((field, value) for field in ("mbox", "mbox_sha1sum", "openid")
             if (value := _text(actor.get(field)))),
            None,
        )
    if actor_id is None or notebook is None:
        return None
    context = _mapping(statement.get("context"))
    return actor_id, _text(context.get("registration")) or "", platform, notebook


def _execution_count(result: dict, outputs: list[dict]) -> int | None:
    counts = {
        count for value in [result.get("execution_count"), result.get("executionCount"),
                            *(o.get("execution_count") for o in outputs
                              if o.get("output_type") == "execute_result")]
        if (count := _positive_int(value)) is not None
    }
    return counts.pop() if len(counts) == 1 else None


@dataclass
class Record:
    position: int
    event_id: str
    statement: dict
    time: datetime | None
    clock: str | None


def _read_records(log_file: Path, namespace: str) -> tuple[list[Record], int]:
    records = []
    seen = set()
    invalid = 0
    try:
        stream = log_file.open("rb")
    except FileNotFoundError:
        return records, invalid
    with stream:
        for index, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                line = raw.decode("utf-8").strip()
                item = json.loads(line)
            except (ValueError, RecursionError):
                invalid += 1
                continue
            received = None
            receiver_id = None
            if isinstance(item, dict) and "receivedAt" in item and "statement" in item:
                received = _parse_iso_timestamp(item["receivedAt"])
                receiver_id = _text(item.get("statementId"))
                item = item["statement"]
            verb = _text(_mapping(_mapping(item).get("verb")).get("id"))
            if verb is None:
                invalid += 1
                continue
            if verb not in RELEVANT_VERBS:
                continue
            statement_id = receiver_id or _text(item.get("id"))
            if statement_id:
                if statement_id in seen:
                    continue
                seen.add(statement_id)
            source_time = _parse_iso_timestamp(item.get("timestamp"))
            effective = source_time or received
            clock = "source" if source_time else "receiver" if received else None
            # A position is only part of the fallback ID when the source has no ID.
            identity = ("statement:" + statement_id if statement_id else
                        f"record:{namespace}:{index}:{line}")
            records.append(Record(index, "evt-" + _hash(identity), item, effective, clock))
    records.sort(key=lambda r: (r.time is None, r.time or MIN_TIMESTAMP))
    return records, invalid


def _undated_barriers(records: list[Record]) -> dict[tuple[NotebookScope, str | None], list[int]]:
    """Index lifecycle records whose only known position is in the JSONL stream."""
    barriers = defaultdict(list)
    for record in records:
        if record.time is not None:
            continue
        statement = record.statement
        verb = statement["verb"]["id"]
        activity = _mapping(statement.get("object"))
        activity_type = _definition(activity).get("type")
        if verb == DELETED and activity_type == CELL_TYPE:
            cell = _text(activity.get("id"))
            if cell is None:
                continue
        elif verb in NOTEBOOK_BOUNDARIES and activity_type == NOTEBOOK_TYPE:
            cell = None
        else:
            continue
        context = _mapping(statement.get("context"))
        scope = _identity(statement, _notebook(statement, activity), _platform(context))
        if scope is not None:
            barriers[scope, cell].append(record.position)
    # Undated records arrive here in JSONL order.
    return barriers


def _between(positions: list[int], start: int, end: int) -> bool:
    lower, upper = sorted((start, end))
    index = bisect_right(positions, lower)
    return index < len(positions) and positions[index] < upper


@dataclass
class ObservationClock:
    """Cumulative active/idle estimates in the current contiguous clock segment."""

    previous: datetime | None = None
    basis: str | None = None
    segment: int = 0
    active: int = 0
    idle: int = 0

    def observe(self, record: Record) -> TimeMark:
        if record.clock != self.basis:
            self.segment += 1
            self.basis = record.clock
            self.active = self.idle = 0
        elif record.time is not None and self.previous is not None:
            gap = (record.time - self.previous) // MICROSECOND
            active = min(gap, IDLE_THRESHOLD_SECONDS * MICROSECONDS_PER_SECOND)
            self.active += active
            self.idle += gap - active
        self.previous = record.time
        return self.segment, self.active, self.idle


def _fix_link(error: dict, success: dict, before: str | None, after: str | None,
              start: TimeMark, end: TimeMark) -> dict:
    active = idle = None
    shared_receipt = (error["timestampSource"] == "receiver"
                      and error["timestamp"] == success["timestamp"])
    if start[0] == end[0] and success["timestamp"] is not None and not shared_receipt:
        active = (end[1] - start[1]) // MICROSECONDS_PER_SECOND
        total = (end[1] - start[1] + end[2] - start[2]) // MICROSECONDS_PER_SECOND
        idle = total - active
    return {
        "status": "resolved",
        "fixEventId": success["eventId"],
        "resolvedTimestamp": success["timestamp"],
        "activeTimeToFixSeconds": active,
        "idleSecondsExcluded": idle,
        "brokenCode": before,
        "fixedCode": after,
        "codeChanged": before != after if before is not None and after is not None else None,
    }


def normalize_juxl_logs(log_file: Path = LOG_FILE) -> dict[str, Any]:
    """Convert raw or receipt-wrapped JSONL statements to the dashboard session."""
    namespace = _hash(str(log_file.resolve()))
    records, invalid = _read_records(log_file, namespace)
    undated_barriers = _undated_barriers(records)
    events = []
    clocks = defaultdict(ObservationClock)
    pending: dict[NotebookScope, dict[str, list[tuple[dict, str | None, TimeMark, int]]]] = {}
    unknown_outcomes = 0

    for record in records:
        statement = record.statement
        verb = statement["verb"]["id"]
        activity = _mapping(statement.get("object"))
        activity_type = _definition(activity).get("type")
        raw_cell_id = _text(activity.get("id"))
        cell_id = (raw_cell_id.rstrip("/").rsplit("/", 1)[-1] or None) if raw_cell_id else None
        notebook = _notebook(statement, activity)
        platform = _platform(_mapping(statement.get("context")))
        scope = _identity(statement, notebook, platform)
        if verb in NOTEBOOK_BOUNDARIES:
            if scope is not None and activity_type == NOTEBOOK_TYPE:
                pending.pop(scope, None)
                clocks.pop(scope, None)
            continue
        if verb == DELETED:
            if scope is not None and raw_cell_id and activity_type == CELL_TYPE:
                pending.get(scope, {}).pop(raw_cell_id, None)
            continue
        if activity_type is not None and activity_type != CELL_TYPE:
            continue

        result = _mapping(statement.get("result"))
        extensions = _mapping(result.get("extensions"))
        outputs = _output_items(extensions.get(EXT_CELL_OUTPUT))
        success = result.get("success")
        error = None if success is True else _extract_exception(extensions.get(EXT_ERROR_MSG), outputs)
        if success is not False and success is not True and error is None:
            unknown_outcomes += 1
            continue
        is_error = success is False or error is not None
        name = error.name if error else None
        raw_source = _source_code(activity)
        lines = re.split(r"\r\n|\n|\r", raw_source) if raw_source else []
        if lines and lines[-1] == "" and raw_source.endswith(("\r", "\n")):
            lines.pop()
        line, column, token = _error_location(error, lines)
        event = {
            "eventId": record.event_id,
            "timestamp": format_utc_timestamp(record.time) if record.time is not None else None,
            "timestampSource": record.clock,
            "notebookId": _hash(json.dumps([platform, notebook])) if notebook else None,
            "cellId": cell_id,
            "executionCount": _execution_count(result, outputs),
            "outcome": "error" if is_error else "success",
            "category": DEFAULT_CATEGORY_MAP.get(name, "warning") if is_error else None,
            "errorType": name,
            "errorSubPattern": None,
            "rawMessage": error.message if error else None,
            "plainExplanation": None,
            "codeContext": {
                "sourceLines": lines, "errorLine": line, "columnOffset": column, "faultyToken": token,
            } if raw_source is not None else None,
            "variableSnapshot": None,
            "fixLink": None,
        }
        events.append(event)

        if scope is None:
            continue
        mark = clocks[scope].observe(record)
        if raw_cell_id is None or cell_id is None:
            continue
        by_cell = pending.setdefault(scope, {})
        if is_error:
            by_cell.setdefault(raw_cell_id, []).append((event, raw_source, mark, record.position))
        else:
            for failure, broken, started, position in by_cell.pop(raw_cell_id, []):
                # There is no common chronology for dated and undated runs.
                if (failure["timestamp"] is None) != (event["timestamp"] is None):
                    continue
                if record.time is not None and (
                    _between(undated_barriers.get((scope, None), []), position, record.position)
                    or _between(undated_barriers.get((scope, raw_cell_id), []), position, record.position)
                ):
                    continue
                failure["fixLink"] = _fix_link(failure, event, broken, raw_source, started, mark)

    dated = [event["timestamp"] for event in events if event["timestamp"] is not None]
    return {
        "schemaVersion": "1.1",
        "sourceType": "juxl_import",
        "sessionId": "session-" + namespace,
        "sessionStartTime": dated[0] if dated else None,
        "sessionEndTime": dated[-1] if dated else None,
        "privacyMode": "pseudonymous",
        "events": events,
        "normalizationWarnings": {
            "invalidRecords": invalid,
            "unknownOutcomes": unknown_outcomes,
        },
    }
