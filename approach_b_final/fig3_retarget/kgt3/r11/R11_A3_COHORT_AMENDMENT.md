# R11 A3 fresh-cohort amendment (written 2026-11-29 ~17:20 IST; no fresh-cohort planner outcome exists yet)

Made at the user's request (17:15 IST): aim for 20-30 fresh long roots. This replaces only the cutoff and the long cap of `R11_A3_SCHEDULE.md`.

**New cutoff:** 2026-11-29 **20:30 IST (15:00 UTC)**.

**Long roots.**
- Every roster root certified by the ported derivation (one per fresh parent family; pool A → K4 child, pool B → K5 child) with ledger `utc` ≤ cutoff.
- Parents come from the r11g / r11h / r11k namespaces (gvlab, gvlab2, gvlab).
- Cap: the **first 30 by certification `utc`**.

**Short roots.**
- Unchanged: generator STATUS `filled_map` snapshot taken at the cutoff, first 20 per stratum (K0, K1, K2, K3, NONE) by slot order.

**Split.**
- Unchanged family-hash audit/test split:
  - long: `sha256('R11-A2|'+parent) % 5` ∈ {0, 1} → AUDIT;
  - short: `sha256('R11-A2S|'+root_id) % 5` ∈ {0, 1} → AUDIT.

**Rules that stay fixed.**
- Inclusion depends only on generator / derivation certification timestamps and slot order, never on planner performance.
- No fresh outcome is opened before the final assembly at the cutoff.

**Waves.**
- **Wave 1:** an automatic assembly at 18:00 IST (the old cutoff) starts planning the roots certified by then. All of those roots are also included under this amended rule.
- **Wave 2:** after 20:30 IST, plans the newly included roots with the identical frozen arms, config, H_max, budget and planning lane type.
- **Verification** of every fresh plan happens only after the final cohort is sealed.
- **Timing caveat:** wall-clock contention can differ between waves; this is disclosed.

**Hosts.**
- Long generation is added on gvlab (8 workers, namespace r11k).
- gvlab2 stays guard-paused at its by-design 95 °C reading; its guard is not changed.
- The laptop is NOT used for generation: /home has only 3.5 GB free, below the 20 GiB rule.
