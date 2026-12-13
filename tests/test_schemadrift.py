import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from schemadrift import diff, infer
from schemadrift.cli import main
from schemadrift.diff import flat_changes
from schemadrift.infer import is_optional, load_documents, type_name
from schemadrift.render_html import to_html
from schemadrift.render_text import to_json, to_text


def drift(old, new):
    return diff(infer(old if isinstance(old, list) else [old]),
                infer(new if isinstance(new, list) else [new]))


def kinds(root):
    return sorted((path, c["kind"]) for path, c in flat_changes(root))


class InferTests(unittest.TestCase):
    def test_type_names(self):
        self.assertEqual(type_name(None), "null")
        self.assertEqual(type_name(True), "boolean")  # bool is not an integer
        self.assertEqual(type_name(3), "integer")
        self.assertEqual(type_name(3.5), "number")
        self.assertEqual(type_name("x"), "string")
        self.assertEqual(type_name([]), "array")
        self.assertEqual(type_name({}), "object")

    def test_non_json_value_rejected(self):
        with self.assertRaises(TypeError):
            type_name(object())

    def test_nested_object(self):
        node = infer([{"a": {"b": 1}}])
        self.assertEqual(node["props"]["a"]["node"]["props"]["b"]["node"]["types"], {"integer"})

    def test_optional_when_missing_from_some_objects(self):
        node = infer([{"a": 1, "b": 2}, {"a": 3}])
        self.assertFalse(is_optional(node, "a"))
        self.assertTrue(is_optional(node, "b"))

    def test_array_items_merge(self):
        node = infer([{"xs": [{"k": 1}, {"k": 2, "m": 3}]}])
        items = node["props"]["xs"]["node"]["items"]
        self.assertTrue(is_optional(items, "m"))
        self.assertFalse(is_optional(items, "k"))

    def test_mixed_types_are_all_recorded(self):
        node = infer([{"v": 1}, {"v": "one"}, {"v": None}])
        self.assertEqual(node["props"]["v"]["node"]["types"], {"integer", "string", "null"})

    def test_empty_array_has_no_item_types(self):
        node = infer([{"xs": []}])
        self.assertEqual(node["props"]["xs"]["node"]["items"]["types"], set())


class DiffTests(unittest.TestCase):
    def test_identical_shapes_have_no_drift(self):
        root = drift({"a": 1, "b": "x"}, {"a": 99, "b": "y"})  # values differ, shape same
        self.assertEqual(root["summary"]["total"], 0)
        self.assertEqual(root["status"], "same")

    def test_added_field_not_breaking(self):
        root = drift({"a": 1}, {"a": 1, "b": 2})
        self.assertEqual(kinds(root), [("$.b", "added")])
        self.assertEqual(root["summary"]["breaking"], 0)

    def test_removed_field_is_breaking(self):
        root = drift({"a": 1, "b": 2}, {"a": 1})
        self.assertEqual(kinds(root), [("$.b", "removed")])
        self.assertEqual(root["summary"]["breaking"], 1)

    def test_removing_an_already_optional_field_is_not_breaking(self):
        root = drift([{"a": 1, "b": 2}, {"a": 1}], {"a": 1})
        self.assertEqual(kinds(root), [("$.b", "removed")])
        self.assertEqual(root["summary"]["breaking"], 0)

    def test_type_change_is_breaking(self):
        root = drift({"id": 1}, {"id": "1"})
        self.assertEqual(kinds(root), [("$.id", "type_changed")])
        self.assertEqual(root["summary"]["breaking"], 1)

    def test_integer_to_number_is_widened_not_breaking(self):
        root = drift({"p": 1}, {"p": 1.5})
        self.assertEqual(kinds(root), [("$.p", "widened")])
        self.assertEqual(root["summary"]["breaking"], 0)

    def test_became_optional_is_breaking(self):
        root = drift([{"a": 1}, {"a": 2}], [{"a": 1}, {}])
        self.assertEqual(kinds(root), [("$.a", "became_optional")])
        self.assertEqual(root["summary"]["breaking"], 1)

    def test_became_required_is_not_breaking(self):
        root = drift([{"a": 1}, {}], [{"a": 1}, {"a": 2}])
        self.assertEqual(kinds(root), [("$.a", "became_required")])
        self.assertEqual(root["summary"]["breaking"], 0)

    def test_change_inside_array_items(self):
        root = drift({"xs": [{"k": 1}]}, {"xs": [{"k": "one"}]})
        self.assertEqual(kinds(root), [("$.xs[].k", "type_changed")])

    def test_status_bubbles_up_to_parents(self):
        root = drift({"a": {"b": {"c": 1}}}, {"a": {"b": {"c": "x"}}})
        self.assertEqual(root["status"], "changed")
        a = root["children"][0]
        self.assertEqual(a["status"], "changed")
        self.assertEqual(a["children"][0]["status"], "changed")

    def test_added_object_counts_once(self):
        root = drift({"a": 1}, {"a": 1, "o": {"x": 1, "y": {"z": 2}}})
        self.assertEqual(root["summary"]["added"], 1)  # the object, not each child
        added = [c for c in root["children"] if c["key"] == "o"][0]
        self.assertEqual(added["status"], "added")
        self.assertEqual(len(added["children"]), 2)  # but its fields are still shown

    def test_object_replaced_by_string(self):
        root = drift({"a": {"x": 1}}, {"a": "text"})
        self.assertEqual(kinds(root), [("$.a", "type_changed")])

    def test_top_level_type_change(self):
        root = drift([[1, 2]], {"a": 1})  # one sample: an array, then one: an object
        self.assertEqual(kinds(root), [("$", "type_changed")])

    def test_top_level_arrays_compare_their_items(self):
        root = drift([[{"a": 1}]], [[{"a": 1, "b": 2}]])  # one sample each: an array
        self.assertEqual(kinds(root), [("$[].b", "added")])


class LoadTests(unittest.TestCase):
    def _write(self, name, text):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_json_file(self):
        self.assertEqual(load_documents(self._write("a.json", '{"a": 1}')), [{"a": 1}])

    def test_jsonl_file_skips_blank_lines(self):
        path = self._write("a.jsonl", '{"a": 1}\n\n{"a": 2}\n')
        self.assertEqual(load_documents(path), [{"a": 1}, {"a": 2}])

    def test_jsonl_makes_a_field_optional(self):
        path = self._write("a.ndjson", '{"a": 1, "b": 2}\n{"a": 3}\n')
        node = infer(load_documents(path))
        self.assertTrue(is_optional(node, "b"))

    def test_bad_json_names_the_file(self):
        path = self._write("bad.json", "{nope")
        with self.assertRaises(ValueError) as ctx:
            load_documents(path)
        self.assertIn("bad.json", str(ctx.exception))

    def test_bad_jsonl_names_the_line(self):
        path = self._write("bad.jsonl", '{"a": 1}\n{oops\n')
        with self.assertRaises(ValueError) as ctx:
            load_documents(path)
        self.assertIn("line 2", str(ctx.exception))

    def test_empty_jsonl_is_an_error(self):
        with self.assertRaises(ValueError):
            load_documents(self._write("empty.jsonl", "\n\n"))


class OutputTests(unittest.TestCase):
    def setUp(self):
        self.root = drift({"a": 1, "gone": 1}, {"a": "x", "new": 1})

    def test_text_lists_changes_and_marks_breaking(self):
        text = to_text(self.root, "old.json", "new.json")
        self.assertIn("BREAKING", text)
        self.assertIn("$.gone", text)
        self.assertIn("old.json -> new.json", text)

    def test_text_for_no_drift(self):
        text = to_text(drift({"a": 1}, {"a": 2}), "o", "n")
        self.assertIn("No structural drift found.", text)

    def test_json_output_round_trips(self):
        data = json.loads(to_json(self.root, "o", "n"))
        self.assertEqual(data["summary"]["breaking"], self.root["summary"]["breaking"])
        self.assertEqual(data["tree"]["path"], "$")

    def test_html_embeds_valid_json(self):
        page = to_html(self.root, "o.json", "n.json")
        match = re.search(
            r'<script type="application/json" id="data">(.*?)</script>', page, re.S
        )
        self.assertIsNotNone(match)
        data = json.loads(match.group(1))
        self.assertEqual(data["tree"]["path"], "$")

    def test_html_cannot_be_broken_out_of_by_field_names(self):
        evil = {"</script><img src=x onerror=alert(1)>": 1, "<!--": 2}
        page = to_html(drift({}, evil), "a", "b")
        # the only closing script tags are the template's own two, and no raw
        # comment opener survives, so the data cannot end its own script block
        self.assertEqual(page.count("</script>"), 2)
        self.assertNotIn("<!--", page)
        match = re.search(
            r'<script type="application/json" id="data">(.*?)</script>', page, re.S
        )
        data = json.loads(match.group(1))
        names = [c["key"] for c in data["tree"]["children"]]
        self.assertIn("</script><img src=x onerror=alert(1)>", names)

    def test_html_title_is_escaped(self):
        page = to_html(self.root, "<b>.json", "n.json")
        self.assertIn("&lt;b&gt;.json", page)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def _file(self, name, value):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
        return path

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_exit_zero_without_flag_even_when_breaking(self):
        a, b = self._file("a.json", {"x": 1}), self._file("b.json", {"x": "1"})
        code, out, _ = self.run_cli(a, b)
        self.assertEqual(code, 0)
        self.assertIn("BREAKING", out)

    def test_fail_on_breaking(self):
        a, b = self._file("a.json", {"x": 1}), self._file("b.json", {"x": "1"})
        code, _, _ = self.run_cli(a, b, "--fail-on-breaking")
        self.assertEqual(code, 1)

    def test_fail_on_breaking_passes_when_only_additions(self):
        a, b = self._file("a.json", {"x": 1}), self._file("b.json", {"x": 1, "y": 2})
        code, _, _ = self.run_cli(a, b, "--fail-on-breaking")
        self.assertEqual(code, 0)

    def test_missing_file_is_exit_two(self):
        code, _, err = self.run_cli(os.path.join(self.dir, "nope.json"), os.path.join(self.dir, "nope2.json"))
        self.assertEqual(code, 2)
        self.assertIn("schemadrift:", err)

    def test_json_format(self):
        a, b = self._file("a.json", {"x": 1}), self._file("b.json", {"x": 1, "y": 2})
        code, out, _ = self.run_cli(a, b, "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["summary"]["added"], 1)

    def test_html_report_is_written(self):
        a, b = self._file("a.json", {"x": 1}), self._file("b.json", {"x": 1, "y": 2})
        report = os.path.join(self.dir, "r.html")
        code, _, _ = self.run_cli(a, b, "--html", report)
        self.assertEqual(code, 0)
        with open(report, encoding="utf-8") as handle:
            self.assertIn("Schema drift", handle.read())

    def test_html_to_unwritable_path_is_exit_two(self):
        a, b = self._file("a.json", {"x": 1}), self._file("b.json", {"x": 1})
        code, _, err = self.run_cli(a, b, "--html", os.path.join(self.dir, "no", "such", "r.html"))
        self.assertEqual(code, 2)


class ExampleTests(unittest.TestCase):
    def test_bundled_example_has_the_documented_result(self):
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        old = infer(load_documents(os.path.join(here, "examples", "orders_v1.json")))
        new = infer(load_documents(os.path.join(here, "examples", "orders_v2.json")))
        s = diff(old, new)["summary"]
        self.assertEqual((s["total"], s["breaking"]), (9, 3))


if __name__ == "__main__":
    unittest.main()
