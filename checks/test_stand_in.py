"""The stand-in must answer in the public shape and save nothing without the second, matching call."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "stand-in"))
import stand_in as s  # noqa: E402

KIND = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def wrong(value, shape, at="answer"):
    """What doesn't fit the public shape."""
    if "anyOf" in shape:
        return [] if any(not wrong(value, x) for x in shape["anyOf"]) else [at + " fits none of the choices"]
    kinds = shape.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if kinds and not any(number and (k == "number" or value == int(value)) if k in ("number", "integer") else isinstance(value, KIND[k]) for k in kinds):
        return ["%s should be %s" % (at, kinds)]
    out = ["%s isn't one of %s" % (at, shape["enum"])] if "enum" in shape and value not in shape["enum"] else []
    if isinstance(value, dict):
        known = shape.get("properties", {})
        out += ["%s.%s is missing" % (at, k) for k in shape.get("required", []) if k not in value]
        out += ["%s.%s isn't in the public shape" % (at, k) for k in value if k not in known]
        for k in value:
            out += wrong(value[k], known.get(k, {}), "%s.%s" % (at, k))
    if isinstance(value, list):
        for i, item in enumerate(value):
            out += wrong(item, shape.get("items", {}), "%s[%d]" % (at, i))
    return out


class StandIn(unittest.TestCase):
    def company(self, scene="usual"):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return s.StandIn(folder.name, scene)

    def test_every_answer_has_the_public_shape(self):
        shapes = {t["name"]: t["outputSchema"] for t in s.TOOLS}
        for scene in s.SCENES:
            company = self.company(scene)
            for tool, asked in (("get_my_needs_you", {}), ("list_time_off_to_decide", {}), ("get_payroll_readiness_summary", {}),
                                ("get_payroll_readiness_summary", {"month": "2027-01"}),
                                ("decide_time_off_request", {"time_off_id": "tof_standin0000001", "decision": "approve"})):
                answer, outcome = company.call(tool, asked)
                with self.subTest(scene=scene, tool=tool):
                    if outcome != "refused":
                        self.assertEqual(wrong(answer, shapes[tool]), [])

    def test_nothing_is_saved_without_a_matching_second_call(self):
        company = self.company()
        ask = {"time_off_id": "tof_standin0000001", "decision": "approve"}
        first, outcome = company.call("decide_time_off_request", ask)
        self.assertIn("nothing saved", outcome)
        kept = first["approval_required"]
        full = dict(ask, confirmation_token=kept["confirmation_token"], approved_change=kept["approved_change"])
        for change in ({"approved_change": "Approve everything."}, {"time_off_id": "tof_standin0000002"}, {"decision": "decline"},
                       {"confirmation_token": "apr_0000000000000000"}):
            self.assertEqual(company.call("decide_time_off_request", dict(full, **change))[1], "refused", change)
        self.assertEqual(company.state()["decided"], {})
        self.assertEqual(company.call("decide_time_off_request", full)[1], "saved")
        self.assertEqual(company.call("decide_time_off_request", full)[1], "refused")
        self.assertEqual(company.state()["decided"], {"tof_standin0000001": "approve"})
        self.assertEqual(len(company.log.read_text(encoding="utf-8").splitlines()), 7)

    def test_late_and_over_the_limit(self):
        late = self.company("expired")
        ask = {"time_off_id": "tof_standin0000001", "decision": "approve"}
        kept = late.call("decide_time_off_request", ask)[0]["approval_required"]
        self.assertIn("expired", late.call("decide_time_off_request", dict(ask, confirmation_token=kept["confirmation_token"], approved_change=kept["approved_change"]))[0])
        self.assertIn("in HollyHR", self.company().call("decide_time_off_request", {"time_off_id": "tof_standin0000004", "decision": "approve"})[0])

    def test_it_speaks_the_protocol(self):
        company = self.company()
        self.assertIsNone(s.reply_to(company, {"jsonrpc": "2.0", "method": "notifications/initialized"}))
        listed = s.reply_to(company, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([t["name"] for t in listed], [t["name"] for t in s.TOOLS])
        json.dumps(listed)


if __name__ == "__main__":
    unittest.main()
