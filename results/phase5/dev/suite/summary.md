# Discrepancies found, 2 nights pooled

Made by score_suite from summary.json (dedup tolerance 0.3 m, sightings within 2.5 m).

| | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| missing | 4 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| extra | 4 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| wrong_sku | 4 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| misplaced | 4 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| all | 16 | 0 | 0 | 1.0 | 1.0 | 1.0 |

Spread over the nights: precision 1.0 to 1.0, recall 1.0 to 1.0, f1 1.0 to 1.0.

- Occluded traps: 4 held, 0 sprung.
- Recall over discrepancies whose locations were wholly covered: 15 of 15 (1.0).
- Discrepancies located (a finding names one of their addresses): 16 of 16.
- Low-confidence findings: 0, of which 0 true.

| Scenario | Night | Coverage | Sim time [s] | Wall time [s] | RTF | TP | FP | FN | Traps sprung |
|---|---|---|---|---|---|---|---|---|---|
| s001 | s001-20261231-072209 | 0.9333 | 652.94 | 1772.56 | 0.368 | 8 | 0 | 0 | 0 |
| s001_blocked | s001_blocked-20261231-080859 | 0.8667 | 1130.6 | 3100.95 | 0.365 | 8 | 0 | 0 | 0 |
