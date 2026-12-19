import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID

from jupyter_server.auth import IdentityProvider
from tornado.testing import AsyncHTTPTestCase
from tornado.web import Application

from jupyter_lab_error_dashboard.routes import setup_route_handlers
from test_normalizer import ERROR, FIXTURE, MISSING, statement


class EventsTests(AsyncHTTPTestCase):
    def get_app(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.log = Path(directory.name) / "juxl_logs" / "raw_statements.jsonl"
        mocking = patch("jupyter_lab_error_dashboard.routes.LOG_FILE", self.log)
        mocking.start()
        self.addCleanup(mocking.stop)
        app = Application([], base_url="/study/", login_url="/login",
                          xsrf_cookies=True, allow_unauthenticated_access=True,
                          identity_provider=IdentityProvider(token="api-test-token"),
                          cookie_secret="throwaway-test-cookie-secret")
        setup_route_handlers(app)
        return app

    def post(self, payload):
        return self.fetch("/study/jupyter-lab-error-dashboard/xapi/statements/",
                          method="POST", body=json.dumps(payload))

    def get_events(self):
        return self.fetch("/study/jupyter-lab-error-dashboard/events",
                          headers={"Authorization": "token api-test-token"})

    def events(self):
        response = self.get_events()
        self.assertEqual(response.code, 200)
        return json.loads(response.body)

    def test_batch_is_persisted_and_get_is_repeatable(self):
        statements = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(self.events()["events"], [])
        self.assertEqual(self.post(statements).code, 200)
        raw = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([row["statement"] for row in raw], statements)
        self.assertEqual(len({row["receivedAt"] for row in raw}), 1)
        session = self.events()
        self.assertEqual(session, self.events())
        self.assertEqual(len(session["events"]), 8)
        self.assertEqual(session["events"][0]["timestampSource"], "receiver")
        self.assertEqual(session["events"][0]["timestamp"], raw[0]["receivedAt"])
        self.assertIsNone(session["events"][0]["executionCount"])

    def test_events_explain_a_likely_name_typo_from_juxl(self):
        failed = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(self.post(failed).code, 200)
        event, = self.events()["events"]
        self.assertEqual(event["errorType"], "NameError")
        self.assertEqual(event["rawMessage"], "name 'student_scroe' is not defined")
        self.assertEqual(event["errorSubPattern"], "name_typo")
        self.assertIn("Did you mean 'student_score'", event["plainExplanation"])

    def test_events_explain_name_typos_in_functions_and_nested_loops(self):
        cases = [
            ("def average():\n    count = 2\n    return coutn", 3, "coutn", "count"),
            ("def outer():\n    def inner(score):\n        return scroe", 3, "scroe", "score"),
            ("async def collect(students):\n    return studnets", 2, "studnets", "students"),
            (
                "for group in groups:\n    for student, score in group:\n        print(studnet)",
                3, "studnet", "student",
            ),
            (
                "def summarize(groups):\n    for group in groups:\n        for item in group:\n"
                "            points = 10\n            print(pionts)",
                5, "pionts", "points",
            ),
            (
                "while active:\n    if report:\n        total = 0\n        print(toatl)",
                4, "toatl", "total",
            ),
        ]
        rows = [
            statement(
                cell=str(index), source=source, success=False,
                extensions={ERROR: {"ename": "NameError", "evalue": f"name '{missing}' is not defined",
                                    "line": line}},
            )
            for index, (source, line, missing, _) in enumerate(cases)
        ]
        self.assertEqual(self.post(rows).code, 200)
        events = self.events()["events"]
        self.assertEqual(len(events), len(cases))
        for event, (source, _, _, candidate) in zip(events, cases):
            with self.subTest(source=source):
                self.assertEqual(event["errorSubPattern"], "name_typo")
                self.assertIn(f"Did you mean '{candidate}'", event["plainExplanation"])

    def test_events_keep_generic_name_error_when_source_is_inconclusive(self):
        cases = [
            ("ambiguous", "share = 1\nshore = 2\nprint(shere)", 3),
            ("missing source", MISSING, 2),
            ("missing location", "shore = 1\nprint(shere)", None),
            ("invalid Python", "%time_it\nshore = 1\nprint(shere)", 3),
            ("deleted candidate", "shore = 1\ndel shore\nprint(shere)", 3),
            ("sibling branch", "if ready:\n    shore = 1\nelse:\n    print(shere)", 4),
            ("loop may never run", "for shore in items:\n    pass\nprint(shere)", 3),
            ("loop else", "for shore in items:\n    pass\nelse:\n    print(shere)", 4),
            ("deleted in an earlier iteration", "shore = 1\nwhile ready:\n    print(shere)\n    del shore", 3),
            ("global declaration", "def f():\n    global shore\n    shore = 1\n    return shere", 4),
            ("conditional deletion", "shore = 1\nif ready:\n    del shore\nprint(shere)", 4),
            ("later assignment", "print(shere)\nshore = 1", 1),
            ("different scope", "shore = 1\ndef f():\n    return shere\nf()", 3),
            ("conditional assignment", "if False:\n    shore = 1\nprint(shere)", 3),
            ("unrelated variable", "total = 1\nprint(shere)", 2),
            ("attribute access", "shore = 1\nprint(obj.shere)", 2),
            ("stored name", "shore = 1\nshere = call()", 2),
        ]
        rows = [
            statement(
                cell=str(index), source=source, success=False,
                extensions={ERROR: {"ename": "NameError", "evalue": "name 'shere' is not defined",
                                    "line": line}},
            )
            for index, (_, source, line) in enumerate(cases)
        ]
        self.assertEqual(self.post(rows).code, 200)
        events = self.events()["events"]
        self.assertEqual(len(events), len(cases))
        for (case, _, _), event in zip(cases, events):
            with self.subTest(case=case):
                self.assertEqual(event["errorType"], "NameError")
                self.assertEqual(event["rawMessage"], "name 'shere' is not defined")
                self.assertIsNone(event["errorSubPattern"])
                self.assertIsNone(event["plainExplanation"])

    def test_events_explain_missing_colon_from_juxl(self):
        failed = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[1])
        self.assertEqual(self.post(failed).code, 200)
        event, = self.events()["events"]
        self.assertEqual(event["errorType"], "SyntaxError")
        self.assertRegex(event["rawMessage"], r"^expected ':' \(.+\.py, line 1\)$")
        self.assertEqual(event["errorSubPattern"], "missing_colon")
        self.assertEqual(event["plainExplanation"], "The 'if' header on line 1 needs a colon (:) at the end.")

    def test_events_explain_missing_colon_without_guessing_a_header(self):
        rows = [
            statement(
                cell="multiline", source="if (\n    ready\n)\n    print(ready)",
                success=False,
                extensions={ERROR: {"ename": "SyntaxError", "evalue": "expected ':'", "line": 3}},
            ),
            statement(
                cell="missing", source=MISSING, success=False,
                extensions={ERROR: {"ename": "SyntaxError", "evalue": "expected ':'"}},
            ),
        ]
        self.assertEqual(self.post(rows).code, 200)
        multiline, no_source = self.events()["events"]
        self.assertEqual(multiline["errorSubPattern"], "missing_colon")
        self.assertEqual(multiline["plainExplanation"], "Python expected a colon (:) at the end of the header on line 3.")
        self.assertEqual(no_source["errorSubPattern"], "missing_colon")
        self.assertEqual(no_source["plainExplanation"], "Python expected a colon (:).")
        self.assertIsNone(no_source["codeContext"])

    def test_events_keep_generic_explanation_for_unrelated_colon_diagnostics(self):
        rows = [
            statement(
                cell=str(index), source=source, success=False,
                extensions={ERROR: {"ename": error, "evalue": message, "line": 1}},
            )
            for index, (error, message, source) in enumerate([
                ("SyntaxError", "invalid syntax", "if True: print(1+)"),
                ("SyntaxError", "':' expected after dictionary key", "{'item' 1}"),
                ("TypeError", "expected ':'", "raise TypeError()"),
            ])
        ]
        self.assertEqual(self.post(rows).code, 200)
        for event in self.events()["events"]:
            self.assertIsNone(event["errorSubPattern"])
            self.assertIsNone(event["plainExplanation"])

    def test_events_explain_expected_block_from_juxl(self):
        failed = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[6])
        self.assertEqual(self.post(failed).code, 200)
        event, = self.events()["events"]
        self.assertEqual(event["errorType"], "IndentationError")
        self.assertEqual(event["codeContext"]["errorLine"], 2)
        self.assertEqual(event["errorSubPattern"], "expected_indented_block")
        self.assertEqual(
            event["plainExplanation"],
            "Start the block one indentation level deeper than the 'def' header on line 1.",
        )

    def test_expected_block_uses_header_line_and_handles_missing_source(self):
        source = "if ready:\n    for i in items:\n        # comment\n    print(i)"
        with self.assertRaises(IndentationError) as captured:
            compile(source, "probe.ipynb", "exec")
        error = captured.exception
        rows = [
            statement(
                cell=str(index), source=cell_source, success=False,
                extensions={ERROR: {"ename": "IndentationError", "evalue": str(error),
                                    "line": error.lineno}},
            )
            for index, cell_source in enumerate((source, MISSING))
        ]
        self.assertEqual(self.post(rows).code, 200)
        nested, no_source = self.events()["events"]
        self.assertEqual(nested["codeContext"]["errorLine"], 4)
        self.assertEqual(
            nested["plainExplanation"],
            "Start the block one indentation level deeper than the 'for' header on line 2.",
        )
        self.assertEqual(no_source["errorSubPattern"], "expected_indented_block")
        self.assertIsNone(no_source["codeContext"])
        self.assertEqual(
            no_source["plainExplanation"],
            "Python expected an indented block. Start the block one indentation level deeper than its header.",
        )

    def test_events_explain_unexpected_indent_dedent_and_tab_errors(self):
        cases = [
            ("def show():\n    print(1)\n        print(2)", "unexpected_indent", "extra indentation"),
            ("if ready:\n    print(1)\n  print(2)", "inconsistent_dedent", "enclosing block"),
            ("if ready:\n\tprint(1)\n        print(2)", "mixed_tabs_and_spaces", "tabs and spaces"),
        ]
        rows = []
        for index, (source, _, _) in enumerate(cases):
            with self.assertRaises(IndentationError) as captured:
                compile(source, "probe.ipynb", "exec")
            error = captured.exception
            rows.append(statement(
                cell=str(index), source=source, success=False,
                extensions={ERROR: {"ename": type(error).__name__, "evalue": str(error),
                                    "line": error.lineno}},
            ))

        self.assertEqual(self.post(rows).code, 200)
        events = self.events()["events"]
        self.assertEqual(len(events), len(cases))
        for event, (source, pattern, message) in zip(events, cases):
            with self.subTest(source=source):
                self.assertEqual(event["errorSubPattern"], pattern)
                self.assertEqual(event["codeContext"]["errorLine"], 3)
                self.assertIn("on line 3", event["plainExplanation"])
                self.assertIn(message, event["plainExplanation"])

    def test_events_explain_index_key_and_zero_division_errors(self):
        cases = [
            ("IndexError", "list index out of range", "items = []\nitems[0]",
             "sequence_index_out_of_range", "items[0]"),
            ("KeyError", "'age'", "student = {}\nstudent['age']",
             "dict_key_not_found", "student['age']"),
            ("ZeroDivisionError", "division by zero", "count = 0\naverage = 10 / count",
             "zero_divisor", "'count' evaluated to zero"),
            ("ZeroDivisionError", "integer division or modulo by zero",
             "divisor = 0\nremainder = 10 % divisor", "zero_divisor", "'divisor' evaluated to zero"),
        ]
        rows = [
            statement(
                cell=str(index), source=source, success=False,
                extensions={ERROR: {"ename": error, "evalue": message, "line": 2}},
            )
            for index, (error, message, source, _, _) in enumerate(cases)
        ]
        self.assertEqual(self.post(rows).code, 200)
        events = self.events()["events"]
        self.assertEqual(len(events), len(cases))
        for event, (error, message, _, pattern, explanation) in zip(events, cases):
            with self.subTest(error=error, message=message):
                self.assertEqual(event["errorType"], error)
                self.assertEqual(event["rawMessage"], message)
                self.assertEqual(event["errorSubPattern"], pattern)
                self.assertIn(explanation, event["plainExplanation"])

    def test_events_avoid_guessing_the_expression_for_runtime_errors(self):
        cases = [
            ("IndexError", "list index out of range", "left[0] + right[0]", 1),
            ("KeyError", "'age'", "student['name']", 1),
            ("ZeroDivisionError", "division by zero", "a / b + c / d", 1),
            ("ZeroDivisionError", "division by zero", MISSING, 1),
            ("ZeroDivisionError", "division by zero", "a / b", None),
        ]
        rows = [
            statement(
                cell=str(index), source=source, success=False,
                extensions={ERROR: {"ename": error, "evalue": message, "line": line}},
            )
            for index, (error, message, source, line) in enumerate(cases)
        ]
        self.assertEqual(self.post(rows).code, 200)
        events = self.events()["events"]
        self.assertEqual(len(events), len(cases))
        for event in events:
            self.assertIsNone(event["errorSubPattern"])
            self.assertIsNone(event["plainExplanation"])

    def test_receiver_acknowledges_each_statement_with_its_uuid(self):
        statements = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()[:2]]
        statements[1]["id"] = "eeccd67f-e8a9-4cca-bb69-8d262259700a"
        response = self.post(statements)
        self.assertEqual(response.code, 200)
        first, second = json.loads(response.body)
        self.assertEqual(str(UUID(first)), first)
        self.assertEqual(second, statements[1]["id"])
        first_record = json.loads(self.log.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(first_record["statementId"], first)
        self.assertEqual(json.loads(self.post(statements[1]).body), [second])
        self.assertEqual(len(self.events()["events"]), 2)

    def test_receiver_resynchronizes_after_an_incomplete_log_line(self):
        statement = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[0])
        self.log.parent.mkdir()
        self.log.write_bytes(b'{"truncated"')
        self.assertEqual(self.post(statement).code, 200)
        session = self.events()
        self.assertEqual(session["normalizationWarnings"]["invalidRecords"], 1)
        self.assertEqual(len(session["events"]), 1)

    def test_valid_source_time_takes_priority_over_receipt(self):
        statement = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[0])
        statement["timestamp"] = "2026-01-01T02:03:04.123+01:00"
        self.assertEqual(self.post(statement).code, 200)
        event, = self.events()["events"]
        self.assertEqual(event["timestampSource"], "source")
        self.assertEqual(event["timestamp"], "2026-01-01T01:03:04.123Z")

    def test_invalid_batch_is_rejected_without_partial_append(self):
        statement = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[0])
        for payload in ([statement, None], [], 42, {"verb": None}):
            self.assertEqual(self.post(payload).code, 400)
        self.assertFalse(self.log.exists())

    def test_storage_failure_is_an_http_error(self):
        self.log.parent.mkdir()
        self.log.mkdir()
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.get_events().code, 500)
        statement = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[0])
        with self.assertLogs(level="ERROR"):
            response = self.post(statement)
        self.assertEqual(response.code, 500)
        self.assertEqual(json.loads(response.body)["status"], "error")
