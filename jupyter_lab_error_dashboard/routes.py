import json
from pathlib import Path
import tornado.web
from jupyter_server.utils import url_path_join

LOG_DIR = Path("juxl_logs")
LOG_FILE = LOG_DIR / "raw_statements.jsonl"


class RouteHandler(tornado.web.RequestHandler):
    def get(self):
        self.set_header("Content-Type", "application/json")
        self.finish(json.dumps({"data": "Error Dashboard backend is active!"}))


class XapiReceiverHandler(tornado.web.RequestHandler):
    def check_xsrf_cookie(self):
        # Disable Tornado's global XSRF cookie check for local xAPI XHR requests
        pass

    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Experience-API-Version")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")

    def options(self):
        self.set_status(204)
        self.finish()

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
    xapi_route = url_path_join(base_url, "jupyter-lab-error-dashboard", "xapi", "statements/?")

    web_app.add_handlers(
        host_pattern,
        [
            (hello_route, RouteHandler),
            (xapi_route, XapiReceiverHandler),
        ],
    )


# import json

# from jupyter_server.base.handlers import APIHandler
# from jupyter_server.utils import url_path_join
# import tornado

# class HelloRouteHandler(APIHandler):
#     # The following decorator should be present on all verb methods (head, get, post,
#     # patch, put, delete, options) to ensure only authorized user can request the
#     # Jupyter server
#     @tornado.web.authenticated
#     def get(self):
#         self.finish(json.dumps({
#             "data": (
#                 "Hello, world!"
#                 " This is the '/jupyter-lab-error-dashboard/hello' endpoint."
#                 " Try visiting me in your browser!"
#             ),
#         }))


# def setup_route_handlers(web_app):
#     host_pattern = ".*$"
#     base_url = web_app.settings["base_url"]

#     hello_route_pattern = url_path_join(base_url, "jupyter-lab-error-dashboard", "hello")
#     handlers = [(hello_route_pattern, HelloRouteHandler)]

#     web_app.add_handlers(host_pattern, handlers)
