# Discrepancies found, 10 nights pooled

Made by score_suite from summary.json (dedup tolerance 0.3 m, sightings within 2.5 m).

| | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| missing | 19 | 1 | 1 | 0.95 | 0.95 | 0.95 |
| extra | 19 | 1 | 1 | 0.95 | 0.95 | 0.95 |
| wrong_sku | 20 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| misplaced | 18 | 2 | 2 | 0.9 | 0.9 | 0.9 |
| all | 76 | 4 | 4 | 0.95 | 0.95 | 0.95 |

Spread over the nights: precision 0.75 to 1.0, recall 0.75 to 1.0, f1 0.75 to 1.0.

- Occluded traps: 20 held, 0 sprung.
- Recall over discrepancies whose locations were wholly covered: 73 of 76 (0.9605).
- Discrepancies located (a finding names one of their addresses): 80 of 80.
- Low-confidence findings: 1, of which 1 true.

| Scenario | Night | Coverage | Sim time [s] | Wall time [s] | RTF | TP | FP | FN | Traps sprung |
|---|---|---|---|---|---|---|---|---|---|
| s101 | s101-20261231-093133 | 0.9333 | 651.37 | 1741.03 | 0.374 | 8 | 0 | 0 | 0 |
| s102 | s102-20261231-100101 | 0.9333 | 648.87 | 1561.17 | 0.416 | 8 | 0 | 0 | 0 |
| s103 | s103-20261231-102733 | 0.9333 | 658.07 | 1739.38 | 0.378 | 8 | 0 | 0 | 0 |
| s104 | s104-20261231-105704 | 0.9333 | 666.37 | 1564.39 | 0.426 | 8 | 0 | 0 | 0 |
| s105 | s105-20261231-112332 | 0.9111 | 658.83 | 1533.13 | 0.43 | 8 | 0 | 0 | 0 |
| s106 | s106-20261231-114940 | 0.9333 | 652.23 | 1626.3 | 0.401 | 6 | 2 | 2 | 0 |
| s107 | s107-20261231-121709 | 0.9333 | 657.07 | 1620.51 | 0.405 | 8 | 0 | 0 | 0 |
| s108 | s108-20261231-124444 | 0.9111 | 635.47 | 1481.62 | 0.429 | 8 | 0 | 0 | 0 |
| s109 | s109-20261231-134037 | 0.9333 | 647.48 | 1529.83 | 0.423 | 6 | 2 | 2 | 0 |
| s110 | s110-20261231-131501 | 0.9333 | 658.77 | 1496.22 | 0.44 | 8 | 0 | 0 | 0 |
