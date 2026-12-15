from datetime import datetime, timezone
import json
import logging
from uuid import UUID, uuid4

import tornado
from jupyter_server.auth.decorator import allow_unauthenticated
from jupyter_server.base.handlers import APIHandler
from jupyter_server.utils import url_path_join

from .error_analysis import name_typo_hint
from .normalizer import LOG_FILE, format_utc_timestamp, normalize_juxl_logs


class RouteHandler(APIHandler):
    @tornado.web.authenticated
    def get(self):
        self.finish({"data": "Error Dashboard backend is active!"})


class EventsHandler(APIHandler):
    @tornado.web.authenticated
    def get(self):
        try:
            session = normalize_juxl_logs(LOG_FILE)
        except OSError as exc:
            self.log.exception("Could not read Juxl statements")
            raise tornado.web.HTTPError(500, reason="Could not read Juxl statements") from exc
        for event in session["events"]:
            context = event["codeContext"]
            if event["errorType"] == "NameError" and context is not None:
                hint = name_typo_hint(event["rawMessage"], context["sourceLines"], context["errorLine"])
                if hint is not None:
                    event["errorSubPattern"] = "name_typo"
                    event["plainExplanation"] = hint
        self.finish(session)


class XapiReceiverHandler(tornado.web.RequestHandler):
    def check_xsrf_cookie(self):
        pass

    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header(
            "Access-Control-Allow-Headers",
            "Content-Type, Authorization, X-Experience-API-Version",
        )
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")

    @allow_unauthenticated
    def options(self):
        self.set_status(204)
        self.finish()

    @allow_unauthenticated
    def post(self):
        received_at = format_utc_timestamp(datetime.now(timezone.utc))
        try:
            payload = json.loads(self.request.body)
            statements = payload if isinstance(payload, list) else [payload]
            if not statements or not all(_is_statement(stmt) for stmt in statements):
                raise ValueError("Expected xAPI statements with verb and object activities")
            statement_ids = [_statement_id(stmt) for stmt in statements]
            lines = "".join(
                json.dumps({"receivedAt": received_at, "statementId": statement_id,
                            "statement": stmt}, allow_nan=False) + "\n"
                for stmt, statement_id in zip(statements, statement_ids)
            ).encode("utf-8")
        except (ValueError, RecursionError):
            self.set_status(400)
            self.finish({"status": "error", "detail": "Expected a statement or non-empty statement array"})
            return

        try:
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with LOG_FILE.open("a+b") as log:
                # A legacy file or interrupted append may be missing its final separator.
                if log.tell() > 0:
                    log.seek(-1, 2)
                    if log.read(1) != b"\n":
                        lines = b"\n" + lines
                log.write(lines)
        except OSError:
            logging.getLogger(__name__).exception("Could not append Juxl statements")
            self.set_status(500)
            self.finish({"status": "error", "detail": "Could not store Juxl statements"})
            return
        # The Juxl xAPI connection indexes the returned statement IDs.
        self.set_header("Content-Type", "application/json")
        self.finish(json.dumps(statement_ids))


def _statement_id(statement: dict) -> str:
    value = statement.get("id")
    if value is None:
        return str(uuid4())
    if not isinstance(value, str):
        raise ValueError("An xAPI statement ID must be a UUID")
    return str(UUID(value))


def _is_statement(value):
    if not isinstance(value, dict):
        return False
    verb = value.get("verb")
    return (isinstance(verb, dict) and isinstance(verb.get("id"), str)
            and bool(verb["id"].strip()) and isinstance(value.get("object"), dict))


def setup_route_handlers(web_app):
    host_pattern = ".*$"
    base_url = web_app.settings["base_url"]
    hello_route = url_path_join(base_url, "jupyter-lab-error-dashboard", "get-example")
    events_route = url_path_join(base_url, "jupyter-lab-error-dashboard", "events")
    xapi_route = url_path_join(base_url, "jupyter-lab-error-dashboard", "xapi", "statements/?")

    web_app.add_handlers(
        host_pattern,
        [
            (hello_route, RouteHandler),
            (events_route, EventsHandler),
            (xapi_route, XapiReceiverHandler),
        ],
    )
