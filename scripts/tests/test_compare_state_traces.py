import importlib.util
import io
import json
import pathlib
import unittest

path = pathlib.Path(__file__).resolve().parents[1] / "compare_state_traces.py"
spec = importlib.util.spec_from_file_location("trace_compare", path)
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)


def tick(t, v="12.4", entity=42):
    return {"tick":t, "digest":9, "fields":[{"component":"Ledger","entity":entity,"field":"balance","value":v}]}


def stream(*items):
    return io.BytesIO(b"\n".join(json.dumps(x).encode() for x in items))


class Compare(unittest.TestCase):
    def test_equal_and_collision(self):
        self.assertEqual(cmp.compare(stream(tick(1),tick(3)),stream(tick(1),tick(3))),(0,"2 identical ticks"))
        s, reason = cmp.compare(stream(tick(1),tick(3)),stream(tick(1),tick(3,"99")))
        self.assertEqual(s,1)
        self.assertIn("tick 3, entity 42, Ledger.balance",reason)
        self.assertIn("12.4",reason)

    def test_structure(self):
        self.assertEqual(cmp.compare(stream(tick(1)),stream(tick(1),tick(2))),(1,"tick 2 absent from left"))
        with self.assertRaises(ValueError):
            cmp.compare(stream(tick(1),tick(1)),stream(tick(1),tick(1)))
        repeated = tick(1)
        repeated["fields"] *= 2
        with self.assertRaises(ValueError):
            cmp.compare(stream(repeated),stream(repeated))
        self.assertIn("<absent>",cmp.compare(stream(tick(5)),stream(tick(5,entity=43)))[1])

    def test_bad_field_shape(self):
        bad = tick(1)
        bad["fields"] = {}
        with self.assertRaisesRegex(ValueError, "fields must be an array"):
            cmp.compare(stream(bad), stream(bad))
