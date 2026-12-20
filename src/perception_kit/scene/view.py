"""Look around a scene in the browser.

kit view --route scenes/graz/park.json

Serves one page, view.html, and the scene file to it. The page draws the scene with
three.js on this computer's own graphics, so no NVIDIA GPU is needed. Anything else to
show in the scene (a route, camera poses, markers) is three.js added to that page.
"""

import argparse
import shutil
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from perception_kit import DATA

PAGE = Path(__file__).with_name("view.html")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("scene", nargs="?", type=Path, default=DATA / "graz_survey" / "scene.ply")
    parser.add_argument("--route", type=Path, help="a route file to draw in the scene")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    files = {"/": (PAGE, "text/html"), "/scene.ply": (args.scene, "application/octet-stream")}
    if args.route:
        files["/route.json"] = (args.route, "application/json")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path not in files:
                return self.send_error(404)
            file, kind = files[self.path]
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(file.stat().st_size))
            self.end_headers()
            with file.open("rb") as data:
                shutil.copyfileobj(data, self.wfile)

        def log_message(self, *_: object) -> None:
            pass

    address = f"http://localhost:{args.port}"
    print(f"{args.scene} at {address}, ctrl-c to stop")
    webbrowser.open(address)
    ThreadingHTTPServer(("localhost", args.port), Handler).serve_forever()
