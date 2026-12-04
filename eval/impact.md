# Impact and consistency: research agent (57 companies, name + location only)

The agent works unattended for about 38.7 s per company (36.8 min for the batch). The searcher then reads 49 profiles (outreach, review, or a drop the runs disagreed on) and skims 8 stable drops.

| Manual minutes per company (assumption) | By hand (hours) | With agent (hours) | Searcher time saved |
|---|---|---|---|
| 10 | 9.5 | 2.8 | 71% |
| 20 | 19.0 | 5.5 | 71% |
| 30 | 28.5 | 8.2 | 71% |

Model cost: $2.28 for the batch ($0.04 per company): research $1.68, scoring 3 runs $0.6.
Good companies dropped without any flag: 0.
Consistency (3 scoring runs on the same profile): 11 of 57 companies change decision; scores move 2.9 points on average.
