"""Plain-text and JSON output for a drift tree."""

import json

from .diff import flat_changes


def _clean(node):
    """A JSON-safe copy of the tree (drops internals the reader does not need)."""
    out = {
        "key": node["key"],
        "path": node["path"],
        "status": node["status"],
        "types": node.get("types", []),
        "changes": node["changes"],
        "children": [_clean(c) for c in node["children"]],
    }
    if "optional" in node:
        out["optional"] = node["optional"]
    return out


def to_json(root, old_label, new_label):
    return json.dumps(
        {
            "old": old_label,
            "new": new_label,
            "summary": root["summary"],
            "tree": _clean(root),
        },
        indent=2,
        sort_keys=True,
    )


def to_text(root, old_label, new_label):
    summary = root["summary"]
    lines = ["schema-drift: %s -> %s" % (old_label, new_label)]
    rows = flat_changes(root)
    if not rows:
        lines.append("No structural drift found.")
        return "\n".join(lines) + "\n"
    lines.append(
        "%d change%s, %d breaking"
        % (summary["total"], "" if summary["total"] == 1 else "s", summary["breaking"])
    )
    lines.append("")
    width = max(len(path) for path, _ in rows)
    for path, change in rows:
        tag = "BREAKING" if change["breaking"] else "ok      "
        lines.append("%s  %s  %s" % (tag, path.ljust(width), change["message"]))
    lines.append("")
    lines.append(
        "added %d | removed %d | type changed %d | widened %d | "
        "became optional %d | became required %d"
        % (
            summary["added"],
            summary["removed"],
            summary["type_changed"],
            summary["widened"],
            summary["became_optional"],
            summary["became_required"],
        )
    )
    return "\n".join(lines) + "\n"
