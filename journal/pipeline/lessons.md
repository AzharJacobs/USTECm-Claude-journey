# Proposed lessons (not active; current_rules.md is never edited here)

## 2026-12-21 (written 2026-12-22 09:14 SAST)

- When a plan's entry is already through the market at 16:45 (EA skips it), redraw a new zone at the nearest level below or above price, because the old zone is dead (from: F, H, A, B).
- When the SL is less than ~10 pts beyond the swing that made the zone, widen it to clear the usual wick, or skip the setup (from: E).
- When one sell is already open on an index, do not place a second sell on the same index in the same zone area (from: S2).

## 2026-12-22 (written 2026-12-22 22:01 SAST)

- When I see USTEC and US30 both fill sells within 15 min of each other, close or cancel the weaker one at once (from: plans N, M, O). L5 says "take the cleaner one", but the EA does not enforce it.
- When I see a sell plan after a new low and 2 or more sells already stopped out in the last hour, wait for a 15m close below the last 15m low before re-arming (from: plans M, N, O).
- When I see a fill within 15 min of the end of a blackout with no 5m rejection candle, cancel it and wait for the rejection (from: USTEC-K).

## 2026-12-23 (written 2026-12-23 22:01 SAST)

- When I see a strong 1H and 15m trend day and the near-edge TP1 gives under 1.5R, set TP1 at the nearest swing and score R off TP2, or wait for a deeper entry. Do not just skip (from: US30 B and C, missed +5.5R and +3.0R).
- When I see price move more than 60 pts past a plan's zone, away from the entry, or a 1H close against the plan direction, cancel the plan and redraw (from: USTEC 10:05 sell, 08:05 plans).
- When I see a sell plan on USTEC and USTEC makes higher highs on 15m for 2 or more swings, drop it even if the 1H still reads down (from: USTEC 10:05 sell).

## 2026-12-24 (written 2026-12-30 09:37 SAST)

- When I see the 15m is down at plan time on a buy, do not arm the buy. Wait until the 15m prints a higher low, then arm it (from: US30 B 1224-1205-B, −1R).
- When I see a deep buy zone (more than ~40 pts under price) on a day with the 1H and 15m both up and the other index already running, add a shallow zone with TP1 at least 1.5R. Do not wait for the deep one only (from: US30 A 1224-0835-A, missed +2.0R).
- When I see a re-armed buy at the same level that a plan just used, with price holding higher lows, move the zone up to the latest 5m pause low. Do not re-use the old swing (from: US30 C 1224-1335-C, missed by 8.4 pts).
