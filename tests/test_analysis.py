"""
基本單元測試：不需要下載原始資料就能執行。
    python -m unittest discover -s tests -v
"""

import unittest
from pathlib import Path

import pandas as pd

from src.detect import evaluate, standard_templates
from src.explore import to_template
from src.parse import parse_line

API_LINE = ('nova-api.log.1.2017-05-16_13:53:08 2017-05-16 00:00:00.008 25746 INFO '
            'nova.osapi_compute.wsgi.server [req-38101a0b-2096-447d-96ea-a692162415ae '
            '113d3a99c3da401fbd62cc2caa5b96d2 54fadb412c4e40cdbaed9335e4c35a9e - - -] '
            '10.11.10.1 "GET /v2/54fadb412c4e40cdbaed9335e4c35a9e/servers/detail HTTP/1.1" '
            'status: 200 len: 1893 time: 0.2477829')
VM_LINE = ('nova-compute.log.1.2017-05-16_13:55:31 2017-05-16 00:00:04.500 2931 INFO '
           'nova.compute.manager [req-3ea4052c-895d-4b64-9e2d-04d64c4d94ab - - - - -] '
           '[instance: b4b6cba0-4f87-4656-8e4d-f7e5c428ccf9] Took 19.84 seconds to spawn '
           'the instance on the hypervisor.')
EMPTY_ERROR = ('nova-compute.log.1.2017-05-16_13:55:31 2017-05-16 00:00:04.500 2931 ERROR '
               'nova.compute.manager')


class TestParse(unittest.TestCase):
    def test_api_line_fields(self):
        r = parse_line(API_LINE)
        self.assertEqual(r["service"], "nova-api")
        self.assertEqual(r["level"], "INFO")
        self.assertEqual(r["http_status"], 200)
        self.assertAlmostEqual(r["response_time"], 0.2477829)
        self.assertTrue(r["request_id"].startswith("req-38101a0b"))
        self.assertTrue(r["message"].startswith("10.11.10.1"))

    def test_instance_id_extracted(self):
        r = parse_line(VM_LINE)
        self.assertEqual(r["instance_id"], "b4b6cba0-4f87-4656-8e4d-f7e5c428ccf9")
        self.assertIsNone(r["http_status"])

    def test_line_without_message_is_parsed(self):
        r = parse_line(EMPTY_ERROR)
        self.assertEqual(r["level"], "ERROR")
        self.assertEqual(r["message"], "")

    def test_malformed_line_rejected(self):
        self.assertIsNone(parse_line("this is not a log line"))


class TestSample(unittest.TestCase):
    SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"

    def test_every_sample_line_parses(self):
        files = sorted(self.SAMPLE.glob("*_sample.log"))
        self.assertEqual(len(files), 3)
        for f in files:
            lines = f.read_text(encoding="utf-8").splitlines()
            failed = [l for l in lines if parse_line(l) is None]
            self.assertEqual(failed, [], f"{f.name} has unparsed lines")


class TestTemplate(unittest.TestCase):
    def test_variables_masked(self):
        t = to_template(parse_line(VM_LINE)["message"])
        self.assertEqual(t, "[instance: <ID>] Took <NUM> seconds to spawn the instance on the hypervisor.")

    def test_same_event_same_template(self):
        a = "[instance: 11111111-1111-1111-1111-111111111111] Took 1.5 seconds to build instance."
        b = "[instance: 22222222-2222-2222-2222-222222222222] Took 30 seconds to build instance."
        self.assertEqual(to_template(a), to_template(b))


class TestRules(unittest.TestCase):
    def test_standard_templates_threshold(self):
        normal = pd.DataFrame({"template_set": ["T1,T2", "T1,T2", "T1,T3"]})
        self.assertEqual(standard_templates(normal, min_share=0.95), {"T1"})

    def test_evaluate_counts(self):
        feat = pd.DataFrame({
            "scenario": ["abnormal"] * 4 + ["normal1"],
            "is_anomalous_vm": [True, True, False, False, False],
            "rule": [True, False, True, False, False],
        })
        r = evaluate(feat, ["rule"]).iloc[0]
        self.assertEqual((r.TP, r.FP, r.FN, r.TN), (1, 1, 1, 1))
        self.assertAlmostEqual(r.precision, 0.5)
        self.assertAlmostEqual(r.recall, 0.5)


if __name__ == "__main__":
    unittest.main()
