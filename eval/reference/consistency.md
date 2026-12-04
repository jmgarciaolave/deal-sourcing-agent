# Consistency: Claude scorer, 3 runs (notes withheld, temperature 0)

| Run | 3-class accuracy | Wrongly excluded (of 42 pursued) | Exclusions caught (of 15) |
|---|---|---|---|
| 1 | 0.86 | 3 | 13 |
| 2 | 0.842 | 4 | 13 |
| 3 | 0.842 | 5 | 13 |
| Majority of 3 | 0.842 | 4 | 13 |

Companies whose decision changed between runs: 5 of 57.
Score spread across runs (0-100 scale): mean 1.6, max 9.0.

| Company | Searcher | Decisions (runs 1-3) | Scores |
|---|---|---|---|
| AvBuyer | pursue | pursue, review, review | 61.0, 58.0, 58.0 |
| Visual Approach Analytics | pursue | review, pursue, review | 58.0, 61.0, 58.0 |
| Apex Oil Lab | review | drop, drop, review | 53.0, 53.0, 59.0 |
| Aerosecure Maintenance & Avionics | pursue | pursue, pursue, drop | 60.0, 60.0, 69.0 |
| Flite Instruments & Avionics | pursue | pursue, drop, pursue | 60.0, 58.0, 60.0 |
