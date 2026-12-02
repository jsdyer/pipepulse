import csv
import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from refresh import refresh, parse, NUMERIC

HEAD = ["Date","Pipeline","Key Point","Direction Of Flow","Trade Type","Product",*NUMERIC]


def source(points=("Alpha",), month="2020-01-01", value="0"):
    data=io.StringIO()
    writer=csv.writer(data)
    writer.writerow(HEAD)
    for point in points:
        writer.writerow([month,"Example",point,"west","export","oil",value,"",""])
    return data.getvalue().encode()


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/"web").mkdir()
        self.config={"sources":[{"id":"a","slug":"a","name":"A","products":["oil"],"utilizationPoints":[]}],"historyLimit":2}
        self.path=self.root/"web/data/index.json"
        self.settings()

    def settings(self):
        (self.root/"web/config.json").write_text(json.dumps(self.config))

    def run_source(self, payload, time):
        refresh(self.root,lambda url:payload,time)
        return json.loads(self.path.read_text())

    def test_capture_unchanged_check_and_expanded_coverage(self):
        one=self.run_source(source(),"2020-02-01T12:00:00Z")
        repeat=self.run_source(source(),"2020-02-08T12:00:00Z")
        self.assertEqual(one["captures"],repeat["captures"])
        self.assertNotEqual(one["checkedAt"],repeat["checkedAt"])
        self.config["sources"].append({"id":"b","slug":"b","name":"B","products":[],"utilizationPoints":[]})
        self.settings()
        now=self.run_source(source(),"2020-02-15T12:00:00Z")
        self.assertEqual([c["rowCount"] for c in now["captures"]],[2,1])
        for entry in now["captures"]:
            with gzip.open(self.path.parent/entry["file"],"rt") as f:
                self.assertEqual(len(json.load(f)["sources"]),len(entry["sources"]))

    def test_bad_or_truncated_source_keeps_previous_good_index(self):
        self.run_source(source(("Alpha","Beta")),"2020-02-01T12:00:00Z")
        before=self.path.read_bytes()
        for bad in [source(), source(value="NaN"),source(value="-1"),source(month="2019-12-01"), b"Error"]:
            with self.assertRaises(ValueError):
                self.run_source(bad,"2020-02-08T12:00:00Z")
            self.assertEqual(self.path.read_bytes(),before)

    def test_duplicate_rejected_and_null_distinct_from_zero(self):
        parsed=parse(source(),"a")
        self.assertEqual(parsed[0][-3:],[0,None,None])
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            parse(source(("Alpha","Alpha")),"a")
