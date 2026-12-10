"""Local HTTP interface for blinded human annotations."""

import argparse
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from annotation_tool.backend import (
    load_public_package,
    validate_annotation,
    build_submission,
)

from evaluation.annotation_store import save_submission

ROOT = Path(__file__).resolve().parent


def create_handler(packages, evaluator_id, output_dir):

    class Handler(BaseHTTPRequestHandler):

        def log_message(self, format, *args):
            pass

        def send_json(self, data, status=200):
            body = json.dumps(
                data,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")

            self.send_response(status)
            self.send_header(
                "Content-Type",
                "application/json; charset=utf-8"
            )
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/packages":
                self.send_json({
                    "evaluator_id": evaluator_id,
                    "packages": packages,
                })
                return

            if self.path == "/api/health":
                self.send_json({"status": "ok"})
                return

            if self.path == "/":
                html_path = ROOT / "index.html"

                if not html_path.is_file():
                    self.send_json({
                        "error": "Interface not installed yet"
                    }, 503)
                    return

                body = html_path.read_bytes()

                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "text/html; charset=utf-8"
                )
                self.send_header(
                    "Content-Length",
                    str(len(body))
                )
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)
                return

            self.send_json({"error": "Not found"}, 404)

        def do_POST(self):
            try:
                if self.headers.get("Origin") not in {
                    None,
                    f"http://127.0.0.1:{self.server.server_port}",
                }:
                    self.send_json({"error": "Invalid origin"}, 403)
                    return

                if self.headers.get_content_type() != "application/json":
                    raise ValueError("JSON content required")

                length = int(
                    self.headers.get("Content-Length", "0")
                )

                if not 0 < length <= 5_000_000:
                    raise ValueError("Invalid request size")

                data = json.loads(
                    self.rfile.read(length)
                )

                package = packages[data["document_type"]]

                if self.path == "/api/validate":

                    item = next(
                        item for item in package["items"]
                        if item["evaluation_id"]
                        == data["annotation"]["evaluation_id"]
                    )

                    validate_annotation(
                        item,
                        data["annotation"],
                    )

                    self.send_json({"valid": True})
                    return

                if self.path == "/api/submit":

                    submission = build_submission(
                        package,
                        data["annotations"],
                        evaluator_id,
                    )

                    path = save_submission(
                        output_dir,
                        submission,
                        evaluator_id=evaluator_id,
                    )

                    self.send_json({
                        "saved": True,
                        "filename": path.name,
                        "record_count": len(
                            submission["annotations"]
                        ),
                    })
                    return

                self.send_json({"error": "Not found"}, 404)

            except (ValueError, TypeError, KeyError, StopIteration) as exc:
                self.send_json({
                    "valid": False,
                    "error": str(exc) or "Invalid record",
                }, 400)

            except FileExistsError:
                self.send_json({
                    "error": "Submission already exists. "
                             "Overwrite prevented."
                }, 409)

    return Handler


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--public-dir",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--evaluator",
        choices=["researcher_a", "researcher_b"],
        required=True,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--port",
        type=int,
        default=8765,
    )

    args = parser.parse_args()

    if args.public_dir.name != "public":
        raise ValueError("Select the public annotation directory")

    packages = {
        path.stem: load_public_package(path)
        for path in sorted(args.public_dir.glob("*.json"))
    }

    if not packages:
        raise ValueError("No public packages found")

    handler = create_handler(
        packages,
        args.evaluator,
        args.output_dir,
    )

    server = ThreadingHTTPServer(
        ("127.0.0.1", args.port),
        handler,
    )

    print("Human Annotation Tool")
    print("Evaluator:", args.evaluator)
    print("Packages:", len(packages))
    print("Records:", sum(
        p["record_count"]
        for p in packages.values()
    ))
    print(f"URL: http://127.0.0.1:{args.port}")
    print("Press Ctrl+C to stop.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
