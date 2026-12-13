import csv
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "csvshape.py"


class TestCLI(unittest.TestCase):
    def check(self, data, status, *flags):
        p = subprocess.run([sys.executable, str(CLI), "-", "--json", *flags],
                           input=data.encode() if isinstance(data, str) else data,
                           capture_output=True)
        self.assertEqual(p.returncode, status, p.stderr or p.stdout)
        self.assertEqual(p.stderr, b"")
        return json.loads(p.stdout)

    def test_physical_lines(self):
        r = self.check('id,x\r\n01,"a\r\nb"\r\n01,b\r\n', 1, "--key", "id")
        self.assertEqual(r["issues"], [dict(code="duplicate_key", line=4, first_line=2)])
        self.assertEqual(r["rows"], 2)

    def test_utf8_bom_tab(self):
        self.check("\ufeffשם\tid\nיוסי\t1\n", 0, "--delimiter", "tab", "--require", "שם")

    def test_composite_key(self):
        r = self.check("a,b\na|b,c\na,b|c\na|b, c \n", 1, "--key", "a", "--key", "b")
        self.assertEqual(r["invalid_rows"], 1)
        self.assertEqual(r["issues"][0]["first_line"], 2)

    def test_limit_and_redaction(self):
        r = self.check("private_id,x\nsecret,y\nsecret,\nsecret,\n", 1,
                       "--key", "private_id", "--require", "x", "--limit", "1")
        self.assertEqual(r["omitted"], 3)
        self.assertEqual(r["invalid_rows"], 2)
        self.assertNotIn("secret", str(r))
        self.assertNotIn("private_id", str(r))

    def test_headers(self):
        for data, code in [("", "missing_header"), ("a, a\n", "duplicate_header"),
                           ("a, \n", "empty_header")]:
            self.assertIn(code, self.check(data, 2)["counts"])

    def test_unknown_rule(self):
        self.assertFalse(self.check("a\n1\n", 2, "--key", "b")["complete"])

    def test_invalid_utf8(self):
        self.assertIn("read_error", self.check(b"id\n\xff", 2)["counts"])

    def test_unclosed_quote(self):
        r = self.check('id\n1\n"broken\n2', 2)
        self.assertEqual(r["rows"], 1)
        self.assertEqual(r["issues"][0]["line"], 3)

    def test_widths_and_blank_lines(self):
        r = self.check("id,x\n\n1\n2,3,4\n", 1, "--limit", "0")
        self.assertEqual(r["counts"], {"wrong_width": 3})
        self.assertEqual(r["issues"], [])

    def test_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reference.csv"
            path.write_text("a,b,c\n", encoding="utf8")
            r = self.check("b,a,d\n1,2,3\n", 1, "--against", str(path))
            self.assertEqual(r["counts"], dict(moved_column=2, missing_column=1, extra_column=1))
            self.assertEqual(r["invalid_rows"], 0)

    def test_randomized_roundtrip(self):
        rng = random.Random(42)
        out = io.StringIO(newline="")
        writer = csv.writer(out)
        writer.writerow(["id", "text"])
        seen = set()
        for _ in range(1000):
            key = rng.randrange(800)
            writer.writerow([key, "".join(rng.choices('abc,"\r\nאב', k=40))])
            seen.add(key)
        r = self.check(out.getvalue(), 1, "--key", "id")
        self.assertEqual(r["rows"], 1000)
        self.assertEqual(r["counts"], {"duplicate_key": 1000-len(seen)})

    def test_blank_keys(self):
        r = self.check("id,x\n ,a\n,b\n", 1, "--key", "id")
        self.assertEqual(r["counts"], {"blank_value": 2})
