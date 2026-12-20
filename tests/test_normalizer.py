import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from jupyter_lab_error_dashboard.normalizer import normalize_juxl_logs


JUPYTER = "https://xapi.elearn.rwth-aachen.de/definitions/projectJupyter"
GENERIC = "https://xapi.elearn.rwth-aachen.de/definitions/generic"
CONTENT = JUPYTER + "/extensions/activity/content"
FILEPATH = GENERIC + "/extensions/activity/filepath"
ERROR = JUPYTER + "/extensions/result/errorMessage"
OUTPUT = JUPYTER + "/extensions/result/cellOutput"
FIXTURE = Path(__file__).parent / "fixtures" / "juxl-notebook-probe.jsonl"
MISSING = object()


def statement(
    *, name="a.ipynb", cell="x", actor="alice", registration=None, source="x = 1",
    success=True, timestamp=None, verb=None, extensions=None, count=None
):
    record = {
        "verb": {"id": verb or JUPYTER + "/verbs/run"},
        "object": {"id": f"http://cells/codeCell-{cell}" if cell else None,
                   "definition": {"type": JUPYTER + "/activities/codeCell",
                                  "extensions": {} if source is MISSING else {CONTENT: source}}},
        "context": {"contextActivities": {"parent": [{
            "id": "http://notebooks/content-hash",
            "definition": {"type": JUPYTER + "/activities/jupyterNotebook",
                           "extensions": {FILEPATH: name}},
        }]}},
        "actor": {"account": {"homePage": "https://example.test", "name": actor}},
        "result": {"success": success, "extensions": extensions or {}},
    }
    if timestamp is not None:
        record["timestamp"] = timestamp
    if registration is not None:
        record["context"]["registration"] = registration
    if count is not None:
        record["result"]["execution_count"] = count
    return record


class NormalizerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.log = Path(directory.name) / "raw_statements.jsonl"

    def normalize(self, *records):
        self.log.write_text(
            "".join((record if isinstance(record, str) else json.dumps(record)) + "\n"
                    for record in records),
            encoding="utf-8",
        )
        return normalize_juxl_logs(self.log)

    def test_juxl_logger_against_kernel_outputs(self):
        events = normalize_juxl_logs(FIXTURE)["events"]
        self.assertEqual(len(events), 8)
        self.assertEqual([event["executionCount"] for event in events], [None] * 8)
        self.assertEqual([event["timestamp"] for event in events], [None] * 8)
        self.assertEqual([event["errorType"] for event in events], [
            "NameError", "SyntaxError", "ZeroDivisionError", None, "JSONDecodeError",
            "IndexError", "IndentationError", None,
        ])
        self.assertEqual([event["codeContext"]["errorLine"] for event in events],
                         [2, 1, 2, None, 2, 2, 2, None])
        self.assertEqual(events[1]["codeContext"]["columnOffset"], 7)
        self.assertEqual(events[6]["codeContext"]["columnOffset"], 0)
        self.assertEqual(events[5]["codeContext"]["sourceLines"], ["é = [1]", "é[4]"])
        self.assertEqual(events[3]["outcome"], "success")

    def test_real_juxl_attempts_with_edited_and_unchanged_source(self):
        events = normalize_juxl_logs(FIXTURE.with_name("juxl-repeated-attempts.jsonl"))["events"]
        self.assertEqual(len(events), 7)
        self.assertNotEqual(events[0]["notebookId"], events[2]["notebookId"])
        self.assertEqual(events[0]["cellId"], events[2]["cellId"])
        self.assertEqual(events[0]["notebookId"], events[3]["notebookId"])
        self.assertEqual(events[0]["errorType"], "NameError")
        self.assertEqual(events[1]["errorType"], "ZeroDivisionError")
        for failure in events[:2]:
            link = failure["fixLink"]
            self.assertEqual(link["fixEventId"], events[3]["eventId"])
            self.assertTrue(link["codeChanged"])
            self.assertIsNone(link["activeTimeToFixSeconds"])
        link = events[4]["fixLink"]
        self.assertEqual(link["fixEventId"], events[6]["eventId"])
        self.assertFalse(link["codeChanged"])
        self.assertEqual(link["fixedCode"], "print(external_value)")

    def test_invalid_timestamps_stay_missing_and_known_dates_sort(self):
        late = statement(timestamp="2026-01-01T10:00:01.100+01:00", count=8)
        early = statement(timestamp="2026-01-01T09:00:01.025Z")
        invalid = statement(timestamp="nonsense")
        naive = statement(timestamp="2026-01-01T09:00:01")
        result = self.normalize(late, invalid, early, naive)
        self.assertEqual(result, normalize_juxl_logs(self.log))
        self.assertEqual([e["timestamp"] for e in result["events"]],
                         ["2026-01-01T09:00:01.025Z", "2026-01-01T09:00:01.100Z", None, None])
        self.assertEqual(result["events"][1]["executionCount"], 8)
        self.assertEqual(result["sessionEndTime"], "2026-01-01T09:00:01.100Z")

    def test_execution_is_not_inferred_from_output_or_non_run_failure(self):
        records = [
            statement(verb=GENERIC + "/verbs/edited", success=False, extensions={ERROR: "NameError: edit"}),
            statement(success=True, extensions={OUTPUT: "NameError: just printed"}),
            statement(success=True, extensions={ERROR: {"ename": "TypeError", "evalue": "stale"}}),
            statement(success=None, extensions={OUTPUT: [{"output_type": "stream", "text": "Traceback"}]}),
            statement(success=None, extensions={OUTPUT: [{"output_type": "error", "ename": "TypeError"}]}),
            statement(success=True, extensions={OUTPUT: '[{"output_type":"execute_result","execution_count":17}]'}),
        ]
        events = self.normalize(*records)["events"]
        self.assertEqual([e["outcome"] for e in events], ["success", "success", "error", "success"])
        self.assertEqual(events[-1]["executionCount"], 17)
        self.assertIsNone(events[2]["rawMessage"])
        self.assertIsNone(events[2]["codeContext"]["errorLine"])

    def test_structured_and_plain_exceptions_with_no_fake_error_line(self):
        structured = {"ename": "UnitFailure", "evalue": "first\nsecond", "line": 2, "columnOffset": 0}
        text = "Traceback (most recent call last):\nUnitFailure: something: detailed"
        events = self.normalize(
            statement(success=False, extensions={ERROR: structured}, source=["x = 1\n", "bad()\n"]),
            statement(success=False, extensions={ERROR: text}),
            statement(success=False, extensions={ERROR: "{broken", OUTPUT: [
                {"output_type": "error", "ename": "KeyError", "evalue": "'key'"},
            ]}),
            statement(success=False, extensions={ERROR: "{broken"}),
        )["events"]
        self.assertEqual(events[0]["errorType"], "UnitFailure")
        self.assertEqual(events[0]["rawMessage"], "first\nsecond")
        self.assertEqual(events[0]["codeContext"]["sourceLines"], ["x = 1", "bad()"])
        self.assertEqual(events[0]["codeContext"]["errorLine"], 2)
        self.assertEqual(events[0]["codeContext"]["columnOffset"], 0)
        self.assertEqual(events[1]["rawMessage"], "something: detailed")
        self.assertIsNone(events[1]["codeContext"]["errorLine"])
        self.assertEqual(events[2]["errorType"], "KeyError")
        self.assertIsNone(events[3]["rawMessage"])

    def test_frame_and_pointer_stay_with_the_executed_source(self):
        traceback = [
            "Cell In[8], line 1\n----> 1 result = f(é[0])\n                   ~^^^",
            "Cell In[2], line 2, in f(x)\n----> 2     return x / 0\n                   ~~^",
            "File /library.py:5\n----> 5 foo()\n        ^^^",
        ]
        event, = self.normalize(statement(
            success=False, source="result = f(é[0])\n# another line",
            extensions={ERROR: {"ename": "RuntimeError", "traceback": traceback}},
        ))["events"]
        context = event["codeContext"]
        self.assertEqual(context["errorLine"], 1)
        self.assertEqual(context["columnOffset"], 12)
        self.assertEqual(context["faultyToken"], "é[0]")

    def test_repeated_attempts_resolve_within_notebook_actor_and_registration(self):
        records = [
            statement(success=False, registration="s", source="call()\n"),
            statement(success=True, registration="s", name="other.ipynb"),
            statement(success=True, registration="s", actor="bob"),
            statement(success=True, registration="different"),
            statement(success=False, registration="s", source="call()\n"),
            statement(success=True, registration="s", source="call()\n"),
        ]
        events = self.normalize(*records)["events"]
        self.assertEqual(len({e["eventId"] for e in events}), len(events))
        for index in (0, 4):
            link = events[index]["fixLink"]
            self.assertEqual(link["fixEventId"], events[-1]["eventId"])
            self.assertIsNone(link["activeTimeToFixSeconds"])
            self.assertEqual(link["brokenCode"], "call()\n")
            self.assertFalse(link["codeChanged"])

    def test_missing_identity_deletion_and_notebook_close_break_associations(self):
        records = [
            statement(success=False, name=None), statement(name=None),
            statement(success=False, cell=None), statement(cell=None),
            statement(success=False),
            statement(verb=GENERIC + "/verbs/deleted"),
            statement(),
            statement(success=False),
            {
                "actor": statement()["actor"], "verb": {"id": GENERIC + "/verbs/closed"},
                "object": statement()["context"]["contextActivities"]["parent"][0],
            },
            statement(),
        ]
        events = self.normalize(*records)["events"]
        self.assertEqual(len(events), 8)
        self.assertTrue(all(e["fixLink"] is None for e in events))
        self.assertIsNone(events[2]["cellId"])

    def test_stable_ids_and_duplicate_statement_ids(self):
        first = statement(timestamp="2026-01-01T00:00:02Z")
        earlier = statement(timestamp="2026-01-01T00:00:01Z")
        earlier["id"] = "eeccd67f-e8a9-4cca-bb69-8d262259700a"
        first_id = self.normalize(first)["events"][0]["eventId"]
        events = self.normalize(first, earlier, earlier)["events"]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]["eventId"], first_id)

    def test_malformed_records_are_isolated_and_empty_session_is_stable(self):
        empty = normalize_juxl_logs(self.log)
        self.assertIsNone(empty["sessionStartTime"])
        self.assertEqual(empty, normalize_juxl_logs(self.log))
        events = self.normalize(
            "{partial", "null", "[]", "123", {"verb": None},
            {"verb": {"id": 5}}, statement(source={"bogus": 1}),
            {**statement(source=MISSING), "object": {"definition": []}},
        )["events"]
        self.assertEqual(len(events), 2)
        self.assertTrue(all(e["codeContext"] is None for e in events))

    def test_fix_timing_excludes_idle_only_in_same_notebook(self):
        events = self.normalize(
            statement(success=False, timestamp="2026-01-01T00:00:00Z", source=MISSING),
            statement(name="other.ipynb", timestamp="2026-01-01T00:01:40Z"),
            statement(timestamp="2026-01-01T00:03:20Z", source=""),
        )["events"]
        link = events[0]["fixLink"]
        self.assertEqual((link["activeTimeToFixSeconds"], link["idleSecondsExcluded"]), (120, 80))
        self.assertIsNone(link["brokenCode"])
        self.assertEqual(link["fixedCode"], "")
        self.assertIsNone(link["codeChanged"])


    def test_platform_and_reopen_separate_notebook_histories(self):
        first = statement(success=False)
        second = statement()
        for row, host in ((first, "a"), (second, "b")):
            row["context"]["contextActivities"]["category"] = [{
                "id": f"https://{host}.example.test/lab",
                "definition": {"type": JUPYTER + "/activities/jupyterlab"},
            }]
        failed = statement(success=False, name="reopened.ipynb")
        reopened = {
            "actor": failed["actor"], "verb": {"id": GENERIC + "/verbs/opened"},
            "object": failed["context"]["contextActivities"]["parent"][0],
        }
        events = self.normalize(first, second, failed, reopened, statement(name="reopened.ipynb"))["events"]
        self.assertNotEqual(events[0]["notebookId"], events[1]["notebookId"])
        self.assertIsNone(events[0]["fixLink"])
        self.assertIsNone(events[2]["fixLink"])

    def test_undated_deletion_prevents_linking_dated_runs_across_it(self):
        failed = statement(success=False, timestamp="2026-01-01T00:00:00Z")
        deleted = statement(verb=GENERIC + "/verbs/deleted")
        finished = statement(timestamp="2026-01-01T00:01:00Z")
        error, success = self.normalize(failed, deleted, finished)["events"]
        self.assertIsNone(error["fixLink"])
        self.assertEqual(success["outcome"], "success")

    def test_traceback_with_wide_character_keeps_line_only(self):
        event, = self.normalize(statement(
            success=False, source="漢[0]",
            extensions={ERROR: {"ename": "IndexError", "traceback": [
                "Cell In[5], line 1\n----> 1 漢[0]\n         ^",
            ]}},
        ))["events"]
        self.assertEqual(event["codeContext"]["errorLine"], 1)
        self.assertIsNone(event["codeContext"]["columnOffset"])

    def test_chained_error_location_comes_from_final_exception(self):
        event, = self.normalize(statement(
            success=False, source="first()\nsecond()",
            extensions={ERROR: {"ename": "LookupError", "traceback": [
                "Cell In[13], line 1\n----> 1 first()",
                "During handling of the above exception, another exception occurred:",
                '  File "<ipython-input-13-abcd>", line 2\n    second()\n    ^^^^^^',
                "LookupError: failed",
            ]}},
        ))["events"]
        self.assertEqual(event["codeContext"]["errorLine"], 2)
        self.assertEqual(event["codeContext"]["columnOffset"], 0)

    def test_shared_receipt_time_does_not_measure_a_fix_duration(self):
        received_at = "2026-01-01T00:00:00Z"
        events = self.normalize(
            {"receivedAt": received_at, "statement": statement(success=False)},
            {"receivedAt": received_at, "statement": statement(success=True)},
        )["events"]
        self.assertEqual(events[0]["fixLink"]["fixEventId"], events[1]["eventId"])
        self.assertIsNone(events[0]["fixLink"]["activeTimeToFixSeconds"])

    def test_timing_keeps_subsecond_precision_and_respects_clock_basis(self):
        failed = statement(success=False, timestamp="2026-01-01T00:00:00.900Z")
        middle = statement(cell="other", timestamp="2026-01-01T00:00:01.100Z")
        fixed = statement(timestamp="2026-01-01T00:00:01.900Z")
        events = self.normalize(failed, middle, fixed)["events"]
        self.assertEqual(events[0]["fixLink"]["activeTimeToFixSeconds"], 1)

        receipt = {"receivedAt": "2026-01-01T00:00:01.100Z", "statement": statement(cell="other")}
        events = self.normalize(failed, receipt, fixed)["events"]
        self.assertEqual(events[0]["fixLink"]["fixEventId"], events[-1]["eventId"])
        self.assertIsNone(events[0]["fixLink"]["activeTimeToFixSeconds"])

if __name__ == "__main__":
    unittest.main()
