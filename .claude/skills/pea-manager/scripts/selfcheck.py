#!/usr/bin/env python3
"""Assert-based self-check for the pea-manager scripts (stdlib only, no network).

Run: python3 .claude/skills/pea-manager/scripts/selfcheck.py  -> prints OK
"""
import math

import compute_indicators as ci
import scan_universe as su

if __name__ == "__main__":
    # MACD: a linear ramp seeded with an SMA sits at the standard EMA's steady-state
    # lag ((n-1)/2), so line = 12.5 - 5.5 = 7.0 and histogram = 0. Wilder drifts to 14.
    ramp = [float(i) for i in range(1, 121)]
    line, sig, hist, date, kind, since = ci.compute_macd(ramp)
    assert abs(line - 7.0) < 0.01 and abs(hist) < 0.01, (line, hist)
    assert date == "N/A"
    assert ci.compute_macd(ramp[:30])[5] is None  # too short: NaN values, no crossover

    # LL-01 score: each confirmation matches the checklist wording.
    down = [100.0 - i for i in range(40)]                 # RSI 0
    rec = down + [down[-1] + k for k in range(1, 6)]      # 5 up bars: RSI ~31
    vols = [100] * len(rec)
    _, _, _, d = ci.score_ll01(rec, rec, vols, float("nan"), "none", None, 5.0)
    assert d["rsi_recovery"] and d["above_ema5"] and not d["volume_candle"] and not d["macd_cross"], d
    up = [float(i) for i in range(1, 61)]
    assert not ci.score_ll01(up, up, [100] * 60, 0.0, "none", None, 5.0)[3]["rsi_recovery"]
    o = up[:-1] + [up[-1] - 1]                            # last bar green
    v = [100] * 59 + [200]
    assert ci.score_ll01(up, o, v, 0.0, "none", None, 5.0)[3]["volume_candle"]
    assert not ci.score_ll01(up, o, [100] * 59 + [10], 0.0, "none", None, 5.0)[3]["volume_candle"]  # partial bar
    assert ci.score_ll01(up, o, v, 0.5, "bullish", 3, 5.0)[:3] == (3, True, "ENTER")
    assert ci.score_ll01(up, o, v, 0.5, "bullish", 3, 5.0, gate_reason="x")[2] == "WATCH"
    assert ci.score_ll01(up, o, v, 0.5, "bullish", 11, 5.0)[3]["macd_cross"] is False   # stale crossover
    # short history (recent IPO): no raise
    assert ci.score_ll01(up[:10], up[:10], [100] * 10, float("nan"), "none", None, float("nan"))[0:3] == (1, False, "WATCH")

    # Scan exclusion: only open positions and active watchlist headings count as tracked.
    t = ("## Portfolio Composition\n| Orange | FR0000133308 | ORA.PA | 25 |\n| Fonds X | LU1 | — | 5 |\n"
         "## Closed Positions\n| Airbus | 5 |\n## Thesis\n### Vinci — SOLD\n"
         "## Watchlist — Candidats court terme\n> **SPIE** — retirée\n"
         "### Rexel (RXL.PA) — ISIN FR0010451203\n- Thèse: comme Legrand\n")
    a = su.active_text(t)
    assert "Orange" in a and "Rexel" in a
    assert all(x not in a for x in ("Airbus", "Vinci", "SPIE", "Legrand"))
    assert su.tracked_tickers(a) == {"ORA.PA", "RXL.PA"}  # the tickerless fund row is harmless
    # Name matching is only a fallback for rows without a ticker: a held "Amundi ... ETF"
    # must not hide the stock Amundi, nor "Siemens Healthineers" hide Siemens.
    a2 = su.active_text("## Portfolio Composition\n| Amundi PEA Nasdaq-100 UCITS ETF | FR0011871110 | PUST.PA | 58 |\n"
                        "| Fonds X | LU1 | — | 5 |\n## Watchlist — Candidats long terme\n### Siemens Healthineers (SHL.DE) — ISIN DE000SHL1006\n")
    held, names = su.tracked_tickers(a2), su.untickered_lines(a2)
    assert not su.is_tracked({"ticker": "AMUN.PA", "name": "Amundi"}, names, held)
    assert not su.is_tracked({"ticker": "SIE.DE", "name": "Siemens"}, names, held)
    assert su.is_tracked({"ticker": "SHL.DE", "name": "Siemens Healthineers"}, names, held)
    assert su.is_tracked({"ticker": "FX.PA", "name": "Fonds X"}, names, held)
    # Recent IPO (< 20 bars): support/resistance returns the 4 values its caller unpacks.
    assert len(ci.compute_support_resistance(up[:15], up[:15], up[:15])) == 4
    assert abs(ci.change_pct([100.0] * 5 + [110.0], 5) - 10.0) < 1e-9
    assert math.isnan(ci.change_pct([1.0, 2.0], 5))

    # Entry gate: risk/reward below 2 caps ENTER at WATCH; unknown R/R does not gate.
    nan = float("nan")
    assert "risk/reward" in ci.ll01_gate_reason(10, nan, nan, 50, rr=1.5)
    assert ci.ll01_gate_reason(10, nan, nan, 50, rr=2.0) is None
    assert ci.ll01_gate_reason(10, nan, nan, 50, rr=nan) is None
    assert "overbought" in ci.ll01_gate_reason(10, nan, nan, 75, rr=1.5)  # existing reasons keep priority

    # Long-term scan: a downtrend is reported in the note but does not cap the group.
    fall = [300.0 - i for i in range(250)]
    bars = {"closes": fall, "opens": fall, "highs": fall, "lows": fall, "volumes": [100] * 250}
    capped, uncapped = su.evaluate(bars), su.evaluate(bars, cap=False)
    assert "downtrend" in capped["gate"] and su.group(capped) == "GATED"
    assert "downtrend" in uncapped["gate"] and su.group(uncapped) != "GATED"

    print("OK")
