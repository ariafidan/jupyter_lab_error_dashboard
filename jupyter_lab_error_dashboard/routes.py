import json
from pathlib import Path
import tornado
from jupyter_server.auth.decorator import allow_unauthenticated
from jupyter_server.base.handlers import APIHandler
from jupyter_server.utils import url_path_join

try:
    from .normalizer import normalize_juxl_logs
except ImportError:
    normalize_juxl_logs = None

LOG_DIR = Path("juxl_logs")
LOG_FILE = LOG_DIR / "raw_statements.jsonl"


class RouteHandler(APIHandler):
    @tornado.web.authenticated
    def get(self):
        self.set_header("Content-Type", "application/json")
        self.finish(json.dumps({"data": "Error Dashboard backend is active!"}))


class EventsHandler(APIHandler):
    @tornado.web.authenticated
    def get(self):
        self.set_header("Content-Type", "application/json")
        log_path = Path.cwd() / "juxl_logs" / "raw_statements.jsonl"
        session = {
            "schemaVersion": "1.1",
            "sessionId": "juxl-local-session",
            "sourceType": "juxl_xapi",
            "events": [],
        }
        if normalize_juxl_logs is not None:
            try:
                session = normalize_juxl_logs(log_path)
            except Exception as exc:
                self.log.warning(f"normalize_juxl_logs failed: {exc}")
        self.finish(json.dumps(session, ensure_ascii=False))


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
        try:
            payload = json.loads(self.request.body.decode("utf-8"))
            statements = payload if isinstance(payload, list) else [payload]

            LOG_DIR.mkdir(exist_ok=True)
            with LOG_FILE.open("a", encoding="utf-8") as f:
                for stmt in statements:
                    f.write(json.dumps(stmt, ensure_ascii=False) + "\n")

            self.set_header("Content-Type", "application/json")
            self.set_status(200)
            self.finish(json.dumps({"status": "ok", "received": len(statements)}))
        except Exception as exc:
            self.set_status(400)
            self.finish(json.dumps({"status": "error", "detail": str(exc)}))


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
