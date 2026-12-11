"""Offline research checks only. Run: python research/three_tool_checks.py"""
from datetime import datetime, timezone
from fractions import Fraction as F
import unittest


def ordered(*times):
    return all(isinstance(t, datetime) and t.utcoffset() is not None for t in times) and all(
        a.astimezone(timezone.utc) <= b.astimezone(timezone.utc)
        for a, b in zip(times, times[1:]))


def observable(accepted, available, decision):
    # Never substitute transaction date for public availability.
    return ordered(accepted, available, decision)


def entry_clock(bar_close, decision, fill):
    # Tied timestamps need separate event ordering proof; flag for review.
    return ordered(bar_close, decision, fill) and decision.timestamp() < fill.timestamp()


def risk_check(equity, positions, candidate):
    """Long-only fixture: tuples (sector, shares, reference price, stop).
    Whole cents; planned stop risk only, not a gap-loss guarantee.
    Caller supplies the reference; never credit locked profits against risk.
    """
    book = [*positions, candidate]
    if type(equity) is not int or equity <= 0 or any(
        not sector or any(type(n) is not int or n <= 0 for n in (qty, px, stop))
        for sector, qty, px, stop in book):
        raise ValueError("invalid position or equity")
    risk = sum(qty * max(px - stop, 0) for _, qty, px, stop in book)
    return F(risk, equity), 20 * risk <= equity and sum(
        s == candidate[0] for s, *_ in book) <= 2


def settled_pnl(qty, entry, exits, total_cost):
    """Actual fills in cents; reject incomplete exits rather than mark as wins."""
    if qty <= 0 or entry <= 0 or total_cost < 0 or any(
        n <= 0 or px <= 0 for n, px in exits) or sum(n for n, _ in exits) != qty:
        raise ValueError("invalid or unreconciled ledger")
    return sum(n * (px - entry) for n, px in exits) - total_cost


class Checks(unittest.TestCase):
    def test_scanner(self):
        a, b, c = [datetime.fromisoformat("2026-12-11T" + s) for s in
                   ("16:01-05:00", "21:02+00:00", "21:03+00:00")]
        self.assertTrue(observable(a, b, c))
        self.assertFalse(observable(a, c, b))
        self.assertFalse(observable(None, b, c))
        self.assertFalse(observable(a.replace(tzinfo=None), b, c))

    def test_entry(self):
        a, b = [datetime(2026, 12, 11, h, tzinfo=timezone.utc) for h in (15, 16)]
        self.assertTrue(entry_clock(a, a, b))
        self.assertFalse(entry_clock(b, a, b))
        self.assertFalse(entry_clock(a, a, a))

    def test_heat(self):
        p = ("tech", 1, 350, 100)
        self.assertEqual(risk_check(10000, [p], p), (F(1, 20), True))
        self.assertFalse(risk_check(9999, [p], p)[1])
        self.assertFalse(risk_check(50000, [p, p], p)[1])
        self.assertFalse(risk_check(4000, [("other", 1, 100, 200)], p)[1])

    def test_exit(self):
        self.assertEqual(settled_pnl(2, 100, [(1, 110), (1, 85)], 2), -7)
        with self.assertRaises(ValueError):
            settled_pnl(2, 100, [(1, 110)], 2)


if __name__ == "__main__":
    unittest.main()
