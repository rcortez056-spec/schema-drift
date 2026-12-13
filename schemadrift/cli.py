import argparse
import os
import sys

from .infer import infer, load_documents
from .diff import diff
from .render_text import to_json, to_text
from .render_html import to_html


def build_parser():
    p = argparse.ArgumentParser(
        prog="schemadrift",
        description="Compare the structure of two JSON samples and show what drifted.",
    )
    p.add_argument("old", help="the earlier sample (.json, .jsonl or .ndjson)")
    p.add_argument("new", help="the later sample (.json, .jsonl or .ndjson)")
    p.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="what to print to the terminal (default: text)",
    )
    p.add_argument(
        "--html",
        metavar="FILE",
        help="also write an interactive, self-contained HTML report to FILE",
    )
    p.add_argument(
        "--fail-on-breaking",
        action="store_true",
        help="exit with status 1 if any breaking change is found (for CI)",
    )
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        old_schema = infer(load_documents(args.old))
        new_schema = infer(load_documents(args.new))
    except (OSError, ValueError) as err:
        sys.stderr.write("schemadrift: %s\n" % err)
        return 2

    root = diff(old_schema, new_schema)
    old_label = os.path.basename(args.old)
    new_label = os.path.basename(args.new)

    if args.format == "json":
        sys.stdout.write(to_json(root, old_label, new_label) + "\n")
    else:
        sys.stdout.write(to_text(root, old_label, new_label))

    if args.html:
        try:
            with open(args.html, "w", encoding="utf-8") as handle:
                handle.write(to_html(root, old_label, new_label))
        except OSError as err:
            sys.stderr.write("schemadrift: cannot write %s: %s\n" % (args.html, err))
            return 2

    if args.fail_on_breaking and root["summary"]["breaking"]:
        return 1
    return 0
