#!/usr/bin/env python3
"""Vol-normalized dislocation + momentum rotation for solana-bars-1h.

Mechanism: rank every symbol by how far it has fallen from its 24-bar
high relative to its own hourly volatility (a washout in units of its
own noise), blended with 6/12-bar momentum in the same units. Buy
washouts that are deep in vol units, or momentum risers still below
their high. Seven seats at 14% of equity keep any single name small;
exits are take-profit, stop, trailing, max-hold, and a weak-momentum
rotation cut. Deterministic, standard library only, own protocol code.
"""
import json
import math
import sys

SEATS = 7
WEIGHT = 0.14
DIP_MIN = 0.04
SCORE_MIN = 3.5
MOM_MIN = 0.015
MOM_DIP_MIN = 0.01
TAKE_PROFIT = 0.02
STOP = 0.05
MAX_HOLD = 36
TRAIL_ARM = 0.015
TRAIL = 0.012
WEAK_MOM = -0.02
MIN_HOLD = 6
SLIPPAGE_BPS = 300


class Bot:
    def __init__(self):
        self.history = {}
        self.entry = {}
        self.counter = 0

    def next_id(self):
        self.counter += 1
        return "o%d" % self.counter

    def features(self, symbol):
        h = self.history.get(symbol, [])
        if len(h) < 13:
            return None
        window = h[-24:]
        dip = 1.0 - h[-1] / max(window)
        rets = [math.log(h[j] / h[j - 1]) for j in range(len(h) - 12, len(h))]
        vol = math.sqrt(sum(r * r for r in rets) / len(rets))
        vol = max(vol, 0.002)
        mom6 = h[-1] / h[-7] - 1.0
        mom12 = h[-1] / h[-13] - 1.0
        return {
            "dip": dip,
            "score": dip / vol,
            "mom6": mom6,
            "rank": min(dip / vol, 8.0) + 0.5 * mom6 / vol + 0.3 * mom12 / vol,
        }

    def on_batch(self, batch):
        seq = batch["seq"]
        for bar in batch["bars"]:
            self.history.setdefault(bar["symbol"], []).append(int(bar["c"]))
        account = batch["account"]
        cash = int(account["cash_quote_units"])
        equity = int(account.get("equity_quote_units", cash))
        positions = {p["symbol"]: p for p in account["positions"]}
        orders = []
        feats = {}
        for symbol in self.history:
            f = self.features(symbol)
            if f:
                feats[symbol] = f
        selling = set()
        for symbol, pos in positions.items():
            close = self.history[symbol][-1]
            qty = int(pos["qty"])
            cost = int(pos.get("cost_quote_units", 0))
            if symbol not in self.entry:
                self.entry[symbol] = [seq, close, close]
            start, entry_price, peak = self.entry[symbol]
            peak = max(peak, close)
            self.entry[symbol] = [start, entry_price, peak]
            ret = close / entry_price - 1.0 if entry_price else 0.0
            held = seq - start
            weak = (
                symbol in feats
                and feats[symbol]["mom6"] < WEAK_MOM
                and held >= MIN_HOLD
            )
            if (
                ret >= TAKE_PROFIT
                or ret <= -STOP
                or held >= MAX_HOLD
                or (ret > TRAIL_ARM and close < peak * (1.0 - TRAIL))
                or weak
            ):
                orders.append(
                    {
                        "side": "sell",
                        "client_id": self.next_id(),
                        "symbol": symbol,
                        "qty": str(qty),
                        "max_slippage_bps": SLIPPAGE_BPS,
                    }
                )
                selling.add(symbol)
                self.entry.pop(symbol, None)
        ranked = sorted(feats.items(), key=lambda kv: -kv[1]["rank"])
        open_seats = SEATS - len(positions) + len(selling)
        seat_budget = int(equity * WEIGHT)
        budget = min(cash, seat_budget)
        for symbol, f in ranked:
            if open_seats <= 0 or budget <= 0:
                break
            if symbol in positions and symbol not in selling:
                continue
            washout = f["dip"] >= DIP_MIN and f["score"] >= SCORE_MIN
            riser = f["mom6"] >= MOM_MIN and f["dip"] >= MOM_DIP_MIN
            if washout or riser:
                orders.append(
                    {
                        "side": "buy",
                        "client_id": self.next_id(),
                        "symbol": symbol,
                        "notional_quote_units": str(budget),
                        "max_slippage_bps": SLIPPAGE_BPS,
                    }
                )
                open_seats -= 1
                cash -= budget
                budget = min(cash, seat_budget)
        return orders[:16]


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "batch":
            orders = bot.on_batch(msg)
            reply = {"type": "reply", "seq": msg["seq"], "orders": orders}
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()
