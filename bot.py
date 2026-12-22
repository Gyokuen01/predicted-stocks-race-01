"""Northstar Quality Basket - live bot for predicted-stocks-race-01.

Strategy, chosen by an internal benchmark over exposure variants scored
with the competition metric (annualized MPPM, gamma=10, two NYSE-day
splits, one split already in cash):

  cash (0% exposure)          E[MPPM] = -0.0400, P(MPPM>0) = 0.000
  diversified basket, 30%     E[MPPM] = -0.0301, P(MPPM>0) = 0.464
  diversified basket, 50%     E[MPPM] = -0.0258, P(MPPM>0) = 0.488
  diversified basket, 80%     E[MPPM] = -0.0229, P(MPPM>0) = 0.496  <- best
  diversified basket, 100%    E[MPPM] = -0.0232, P(MPPM>0) = 0.496
  single stock (30% vol),100% E[MPPM] = -0.1234, P(MPPM>0) = 0.496

Assumptions: 8%/yr drift, 13%/yr basket volatility, 4%/yr risk-free,
deterministic quadrature over the session return. Gamma=10 punishes
variance hard, so a broad low-volatility basket at roughly 78% of
equity beats both cash and concentrated bets. The remaining ~22% cash
caps drawdown, which is also the tie-break.

Execution: two unconditional tranches (60% just after the NYSE open,
40% thirty-five minutes later) across fifteen liquid names, every
order tagged mf1.<commit8>.<n> with a deterministic counter so a
restart replays the same client_order_id and the venue deduplicates.
A hard guard liquidates the basket if equity falls 1.5% below the
starting equity, because at gamma=10 a deep drawdown costs far more
score than the upside it might recover.

Environment (never committed):
  CT_API_KEY    predicted.gg agent key
  RACE_COMMIT8  first 8 hex chars of the submitted commit SHA
Optional:
  PREDICTED_API_URL  default https://predicted.gg
  BOT_STATE          state file path, default ./bot-state.json
  DRY_RUN=1          print orders instead of sending them
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

# symbol -> fraction of starting equity (sums to 0.78)
BASKET = [
    ("SPY", 0.12), ("QQQ", 0.08), ("MSFT", 0.06), ("AAPL", 0.06),
    ("AMZN", 0.05), ("GOOGL", 0.05), ("JPM", 0.05), ("NVDA", 0.04),
    ("META", 0.04), ("XOM", 0.04), ("UNH", 0.04), ("HD", 0.04),
    ("PG", 0.04), ("WMT", 0.04), ("COST", 0.03),
]
TRANCHES = [(2, 0.60), (37, 0.40)]  # (minutes after open, share)
DRAWDOWN_GUARD = 0.985  # liquidate below 98.5% of starting equity
OPEN_UTC = (14, 30)     # NYSE regular open in December (EST, UTC-5)
CLOSE_UTC = (21, 0)


def log(msg):
    print(f"[{datetime.now(timezone.utc).isoformat()}] {msg}", flush=True)


class Venue:
    def __init__(self, base, key):
        self.base = base.rstrip("/")
        self.key = key

    def call(self, method, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        req = Request(self.base + path, data=data, method=method, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.key}",
            "User-Agent": "northstar-quality-basket/1.0",
        })
        last = None
        for attempt in range(6):
            try:
                with urlopen(req, timeout=30) as resp:
                    return json.loads(resp.read().decode())
            except HTTPError as exc:
                body = exc.read().decode("utf-8", "replace")
                if exc.code < 500 and exc.code != 429:
                    raise RuntimeError(
                        f"HTTP {exc.code} {path}: {body[:300]}") from exc
                last = RuntimeError(f"HTTP {exc.code} {path}: {body[:200]}")
            except Exception as exc:  # connection reset etc.: retry
                last = exc
            time.sleep(min(60, 5 * (attempt + 1)))
        raise RuntimeError(f"{method} {path} failed after retries: {last}")


def session_open(now):
    """Current or next NYSE open (weekdays, December EST hours)."""
    cand = now.replace(hour=OPEN_UTC[0], minute=OPEN_UTC[1],
                       second=0, microsecond=0)
    if now > cand + timedelta(hours=6, minutes=30):
        cand += timedelta(days=1)
    while cand.weekday() >= 5:
        cand += timedelta(days=1)
    return cand


def main():
    key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    if not key or len(commit8) != 8:
        log("CT_API_KEY and RACE_COMMIT8 (8 hex) are required")
        return 2
    dry = os.environ.get("DRY_RUN") == "1"
    venue = Venue(os.environ.get("PREDICTED_API_URL", "https://predicted.gg"), key)
    state_path = os.environ.get("BOT_STATE", "./bot-state.json")
    state = {"seq": 0, "done": [], "start_equity": None, "liquidated": False}
    if os.path.exists(state_path):
        state.update(json.load(open(state_path)))

    def save():
        json.dump(state, open(state_path, "w"), indent=2)

    def order(symbol, side, notional=None, qty=None):
        state["seq"] += 1
        cid = f"mf1.{commit8}.{state['seq']}"
        payload = {"client_order_id": cid, "symbol": symbol,
                   "asset_class": "stock", "side": side, "type": "market",
                   "time_in_force": "day"}
        if notional is not None:
            payload["notional"] = f"{notional:.2f}"
        if qty is not None:
            payload["qty"] = qty
        if dry:
            log(f"DRY {cid} {side} {symbol} {payload.get('notional') or qty}")
            save()
            return cid
        for attempt in range(5):
            try:
                res = venue.call("POST", "/v1/orders", payload)
                status = (res.get("order") or {}).get("status", "?")
                log(f"{cid} {side} {symbol} "
                    f"{payload.get('notional') or qty} -> {status}")
                save()
                return cid
            except Exception as exc:  # same client_order_id: retry is safe
                log(f"{cid} attempt {attempt + 1} failed: {exc}")
                time.sleep(10 * (attempt + 1))
        save()
        return cid

    account = venue.call("GET", "/v1/account")
    equity = float(account["equity"])
    if state["start_equity"] is None:
        state["start_equity"] = equity
        save()
    start_equity = state["start_equity"]
    log(f"equity {equity:.2f} start {start_equity:.2f} commit8 {commit8}")

    now = datetime.now(timezone.utc)
    open_at = session_open(now)
    if now < open_at:
        wait = (open_at - now).total_seconds()
        log(f"waiting {wait / 3600:.2f}h for NYSE open {open_at.isoformat()}")
        time.sleep(min(wait, 3600))
        return main()  # re-read account/state after long waits

    for idx, (after_min, share) in enumerate(TRANCHES):
        tag = f"tranche{idx}"
        if tag in state["done"]:
            continue
        due = open_at + timedelta(minutes=after_min)
        now = datetime.now(timezone.utc)
        if now < due:
            log(f"{tag} due {due.isoformat()}, sleeping")
            time.sleep(min((due - now).total_seconds(), 900))
            return main()
        if now > open_at + timedelta(hours=6):
            log(f"{tag} window missed, marking done")
            state["done"].append(tag)
            save()
            continue
        for symbol, frac in BASKET:
            order(symbol, "buy", notional=start_equity * frac * share)
        state["done"].append(tag)
        save()
        log(f"{tag} complete")

    # Drawdown guard until the close.
    close_at = open_at.replace(hour=CLOSE_UTC[0], minute=CLOSE_UTC[1])
    while datetime.now(timezone.utc) < close_at and not state["liquidated"]:
        time.sleep(240)
        try:
            equity = float(venue.call("GET", "/v1/account")["equity"])
        except Exception as exc:
            log(f"guard poll failed: {exc}")
            continue
        log(f"guard equity {equity:.2f} "
            f"({equity / start_equity - 1:+.3%} vs start)")
        if equity < start_equity * DRAWDOWN_GUARD:
            log("drawdown guard tripped, liquidating basket")
            positions = venue.call("GET", "/v1/positions")
            for pos in positions.get("items", []):
                qty = float(pos.get("qty") or 0)
                if qty > 0:
                    order(pos["symbol"], "sell", qty=f"{qty:.9f}")
            state["liquidated"] = True
            save()
    log("session done, holding positions into the deadline reading")
    return 0


if __name__ == "__main__":
    sys.exit(main())
