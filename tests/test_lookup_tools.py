"""
Tests for the order lookup tools in tools/.

Each test runs a tool the way Claude will, as a command, and checks the JSON it prints and
its exit code. They use the fixed demo records in data/store.sqlite (see data/README.md),
found by email, so they keep working after the database is regenerated.

Run from the project root:
    python -m unittest discover -s tests -v
"""

import json
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
DB = ROOT / "data" / "store.sqlite"

sys.path.insert(0, str(TOOLS))
import store_db  # noqa: E402


def run_tool(script, *args):
    proc = subprocess.run([sys.executable, str(TOOLS / script), *args],
                          capture_output=True, text=True, encoding="utf-8")
    return proc.returncode, json.loads(proc.stdout)


def demo_order_id(email, status=None):
    """The newest order of a demo customer, optionally with a given status."""
    sql = "SELECT o.order_id FROM orders o JOIN customers c USING (customer_id) WHERE c.email = ?"
    params = [email]
    if status:
        sql += " AND o.status = ?"
        params.append(status)
    with closing(sqlite3.connect(str(DB))) as conn:
        row = conn.execute(sql + " ORDER BY o.order_date DESC LIMIT 1", params).fetchone()
    return row[0]


class FindOrderById(unittest.TestCase):
    SCRIPT = "find_order_by_id.py"

    def test_known_order(self):
        order_id = demo_order_id("noa.levi@example.com", "shipped")
        code, out = run_tool(self.SCRIPT, str(order_id))
        self.assertEqual(code, 0)
        self.assertTrue(out["found"])
        order = out["order"]
        self.assertEqual(order["order_id"], order_id)
        self.assertEqual(order["status"], "shipped")
        self.assertEqual(order["customer"]["email"], "noa.levi@example.com")
        self.assertTrue(order["delivery"]["tracking_number"].startswith("SS"))
        self.assertEqual([i["name"] for i in order["items"]], ["Pixelon P8 - 256GB"])

    def test_accepts_common_formats(self):
        order_id = demo_order_id("noa.levi@example.com", "shipped")
        for text in (f"#{order_id}", f"  {order_id} ", f"order {order_id}", f"Order No. {order_id}"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(code, 0)
                self.assertEqual(out["order"]["order_id"], order_id)

    def test_partially_refunded_order(self):
        code, out = run_tool(self.SCRIPT, str(demo_order_id("elena.kogan@example.net")))
        order = out["order"]
        self.assertEqual(order["payment"]["status"], "partially_refunded")
        returned = [i["name"] for i in order["items"] if i["returned_quantity"]]
        self.assertEqual(returned, ["Auralis Pods Lite Earbuds - White"])
        self.assertAlmostEqual(order["payment"]["refunded_amount"], 299.9)

    def test_cancelled_order(self):
        code, out = run_tool(self.SCRIPT, str(demo_order_id("ahmad.khalil@example.com")))
        self.assertEqual(out["order"]["status"], "cancelled")
        self.assertIsNotNone(out["order"]["cancelled_at"])
        self.assertEqual(out["order"]["payment"]["status"], "refunded")

    def test_late_delivery_is_flagged(self):
        code, out = run_tool(self.SCRIPT, str(demo_order_id("tamar.azoulay@example.org")))
        self.assertEqual(out["order"]["status"], "shipped")
        self.assertTrue(out["order"]["delivery_overdue"])

    def test_no_match(self):
        code, out = run_tool(self.SCRIPT, "123")  # order numbers have 6 digits
        self.assertEqual(code, 0)
        self.assertTrue(out["ok"])
        self.assertFalse(out["found"])

    def test_missing_value(self):
        for args in ([""], []):
            with self.subTest(args=args):
                code, out = run_tool(self.SCRIPT, *args)
                self.assertEqual(code, 2)
                self.assertEqual(out["error"], "invalid_input")

    def test_malformed_input(self):
        for text in ("abc", "12.5", "-5", "0522223344", "114712; DROP TABLE orders"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(code, 2)
                self.assertFalse(out["ok"])


class FindOrdersByEmail(unittest.TestCase):
    SCRIPT = "find_orders_by_email.py"

    def test_known_customer(self):
        code, out = run_tool(self.SCRIPT, "noa.levi@example.com")
        self.assertEqual(code, 0)
        customer = out["customer"]
        self.assertEqual((customer["first_name"], customer["last_name"]), ("Noa", "Levi"))
        self.assertEqual(customer["total_orders"], 2)
        dates = [o["order_date"] for o in customer["orders"]]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_normalises_email(self):
        expected = run_tool(self.SCRIPT, "noa.levi@example.com")[1]["customer"]["customer_id"]
        for text in ("  Noa.Levi@EXAMPLE.com ", "Noa Levi <noa.levi@example.com>", "mailto:noa.levi@example.com"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(out["customer"]["customer_id"], expected)

    def test_customer_without_orders(self):
        code, out = run_tool(self.SCRIPT, "lior.bendavid@example.com")
        self.assertTrue(out["found"])
        self.assertEqual(out["customer"]["total_orders"], 0)
        self.assertEqual(out["customer"]["orders"], [])

    def test_limit(self):
        out = run_tool(self.SCRIPT, "shira.peretz@example.com")[1]
        self.assertEqual((out["customer"]["total_orders"], out["customer"]["orders_shown"]), (25, 10))
        out = run_tool(self.SCRIPT, "shira.peretz@example.com", "--limit", "30")[1]
        self.assertEqual(out["customer"]["orders_shown"], 25)

    def test_no_match(self):
        code, out = run_tool(self.SCRIPT, "nobody@example.com")
        self.assertEqual(code, 0)
        self.assertFalse(out["found"])

    def test_malformed_input(self):
        for text in ("", "not-an-email", "noa.levi@", "@example.com", "noa levi@example.com"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(code, 2)
                self.assertEqual(out["error"], "invalid_input")


class FindOrdersByName(unittest.TestCase):
    SCRIPT = "find_orders_by_name.py"

    def test_single_match(self):
        code, out = run_tool(self.SCRIPT, "Noa Levi")
        self.assertEqual(code, 0)
        self.assertEqual(out["match_count"], 1)
        self.assertFalse(out["ambiguous"])
        self.assertEqual(out["customers"][0]["email"], "noa.levi@example.com")

    def test_multiple_matches(self):
        code, out = run_tool(self.SCRIPT, "David Katz")
        self.assertEqual(out["match_count"], 2)
        self.assertTrue(out["ambiguous"])
        self.assertEqual({c["email"] for c in out["customers"]}, {"david.katz@example.com", "dkatz88@example.net"})

    def test_name_variants(self):
        for text in ("katz, david", "  DAVID   katz "):
            with self.subTest(text=text):
                self.assertEqual(run_tool(self.SCRIPT, text)[1]["match_count"], 2)
        for text in ("Lior Ben-David", "lior ben david", "lior bendavid", "Ben-David, Lior"):
            with self.subTest(text=text):
                out = run_tool(self.SCRIPT, text)[1]
                self.assertEqual(out["customers"][0]["email"], "lior.bendavid@example.com")

    def test_no_match(self):
        code, out = run_tool(self.SCRIPT, "Nobody Special")
        self.assertEqual(code, 0)
        self.assertFalse(out["found"])

    def test_malformed_input(self):
        for text in ("", "David", "david.katz@example.com", "114712"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(code, 2)
                self.assertEqual(out["error"], "invalid_input")


class FindOrdersByPhone(unittest.TestCase):
    SCRIPT = "find_orders_by_phone.py"

    def test_known_customer_in_any_format(self):
        for text in ("050-111-2233", "0501112233", "+972 50-111-2233", "+972501112233",
                     "00972501112233", "(050) 111 2233", "501112233"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(code, 0)
                self.assertEqual(out["query"]["phone"], "+972501112233")
                self.assertEqual(out["match_count"], 1)
                self.assertEqual(out["customers"][0]["email"], "noa.levi@example.com")

    def test_shared_phone_returns_both(self):
        code, out = run_tool(self.SCRIPT, "052-222-3344")
        self.assertTrue(out["ambiguous"])
        self.assertEqual({c["first_name"] for c in out["customers"]}, {"Yossi", "Rivka"})

    def test_no_match(self):
        for text in ("050-000-0000", "+1 212 555 0100"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(code, 0)
                self.assertFalse(out["found"])

    def test_malformed_input(self):
        for text in ("", "abc", "123", "052-222-3344-5566", "noa.levi@example.com"):
            with self.subTest(text=text):
                code, out = run_tool(self.SCRIPT, text)
                self.assertEqual(code, 2)
                self.assertEqual(out["error"], "invalid_input")


class Safety(unittest.TestCase):
    def test_database_is_read_only(self):
        conn = store_db.connect(DB)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM orders")
        finally:
            conn.close()

    def test_sql_injection_is_just_text(self):
        with closing(sqlite3.connect(str(DB))) as conn:
            before = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        code, out = run_tool("find_orders_by_name.py", "Robert'); DROP TABLE customers;--")
        self.assertEqual(code, 0)
        self.assertFalse(out["found"])
        with closing(sqlite3.connect(str(DB))) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0], before)

    def test_missing_database(self):
        code, out = run_tool("find_order_by_id.py", "114712", "--db", str(ROOT / "missing.sqlite"))
        self.assertEqual(code, 3)
        self.assertEqual(out["error"], "database_not_found")

    def test_no_street_address_or_phone_in_output(self):
        order_id = demo_order_id("noa.levi@example.com", "shipped")
        outputs = [
            run_tool("find_order_by_id.py", str(order_id))[1],
            run_tool("find_orders_by_email.py", "noa.levi@example.com")[1],
            run_tool("find_orders_by_phone.py", "050-111-2233")[1],
        ]
        for out in outputs:
            out.pop("query")  # echoes back what was searched for, which is fine
            text = json.dumps(out)
            self.assertNotIn("+972501112233", text)
            self.assertNotIn("street", text)


if __name__ == "__main__":
    unittest.main()
