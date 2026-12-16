import json
import subprocess
import sys
import unittest


def batch(seq, close, positions=None):
    return {
        "type": "batch",
        "seq": seq,
        "t": seq * 3600000,
        "bars": [
            {
                "symbol": "SOL",
                "t": seq * 3600000,
                "o": str(close),
                "h": str(close),
                "l": str(close),
                "c": str(close),
                "v": None,
                "o_depth": ["1000000000000"],
                "c_depth": ["1000000000000"],
            }
        ],
        "fills": [],
        "account": {
            "cash_quote_units": "10000000000",
            "equity_quote_units": "10000000000",
            "positions": positions or [],
        },
    }


class ProtocolTest(unittest.TestCase):
    def run_bot(self, messages):
        proc = subprocess.run(
            [sys.executable, "-P", "-s", "main.py"],
            input="\n".join(json.dumps(m) for m in messages) + "\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [json.loads(l) for l in proc.stdout.splitlines() if l.strip()]

    def test_reply_per_batch_typed(self):
        msgs = [{"type": "hello"}] + [batch(i, 1000) for i in range(3)]
        msgs.append({"type": "done"})
        replies = self.run_bot(msgs)
        self.assertEqual(len(replies), 3)
        for i, r in enumerate(replies):
            self.assertEqual(r["type"], "reply")
            self.assertEqual(r["seq"], i)
            self.assertIsInstance(r["orders"], list)

    def test_washout_buys(self):
        msgs = [{"type": "hello"}]
        price = 10000
        for i in range(30):
            msgs.append(batch(i, price))
        for i in range(30, 38):
            msgs.append(batch(i, 10000 - (i - 29) * 100))  # gradual 8% washout
        msgs.append({"type": "done"})
        replies = self.run_bot(msgs)
        orders = replies[-1]["orders"]
        self.assertTrue(any(o["side"] == "buy" for o in orders), orders)

    def test_deterministic(self):
        msgs = [{"type": "hello"}] + [batch(i, 10000 - i * 50) for i in range(30)]
        msgs.append({"type": "done"})
        self.assertEqual(self.run_bot(msgs), self.run_bot(msgs))


if __name__ == "__main__":
    unittest.main()
