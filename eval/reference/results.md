# Evaluation vs the searcher's screening decisions

Label counts: {'pursue': 42, 'drop': 8, 'review': 7}

| System | 3-class accuracy | Exclusion precision | Exclusion recall | Wrongly excluded (pursue) | Missed exclusions |
|---|---|---|---|---|---|
| always_pursue (majority baseline) | 0.737 | None | 0.0 | 0 | 15 |
| aviation_keyword_rule (business-rule baseline) | 0.719 | 0.0 | 0.0 | 1 | 15 |
| rules_scorer (notes withheld - headline) | 0.754 | 0.684 | 0.867 | 6 | 2 |
| rules_scorer (with notes - leaky upper bound) | 0.754 | 0.684 | 0.867 | 6 | 2 |
| claude_scorer (notes withheld - headline) | 0.86 | 0.812 | 0.867 | 3 | 2 |
| claude_scorer (with notes - leaky upper bound) | 0.737 | 0.65 | 0.867 | 7 | 2 |

Exclusion = review or drop. Precision/recall treat 'exclude' as the positive class.

## Disagreements: rules_scorer (notes withheld - headline) scorer (14)

| Company | Searcher | Agent | Score | Hard-fail reason |
|---|---|---|---|---|
| AvBuyer | pursue | review | 59.0 |  |
| mba Aviation | pursue | review | 59.0 |  |
| Predictronics | pursue | drop | 69.0 | not_aviation: matched 'mostly industrial' |
| Aerogility | pursue | drop | 57.0 | not_aviation: no aviation terms found |
| Apex Oil Lab | review | drop | 52.5 | not_aviation: no aviation terms found |
| MRT Laboratories | review | drop | 52.5 | not_aviation: no aviation terms found |
| MyFAA.com | review | pursue | 75.0 |  |
| FindAircraft.com | pursue | review | 59.0 |  |
| Guardian Jet | pursue | review | 59.0 |  |
| CoachAir Aviation Intelligence | review | drop | 81.0 | too_early_or_tiny: matched 'Early-stage' |
| Aviation Analytics | drop | pursue | 81.0 |  |
| Hayes Instrument Service | review | drop | 52.5 | not_aviation: no aviation terms found |
| Tra-Cal | review | drop | 52.5 | not_aviation: no aviation terms found |
| Patron Compliance Solutions | review | drop | 69.0 | not_aviation: matched 'FMCSA' |

## Disagreements: rules_scorer (with notes - leaky upper bound) scorer (14)

| Company | Searcher | Agent | Score | Hard-fail reason |
|---|---|---|---|---|
| AvBuyer | pursue | review | 48.5 |  |
| mba Aviation | pursue | review | 59.0 |  |
| Predictronics | pursue | drop | 75.0 | not_aviation: matched 'mostly industrial' |
| Aerogility | pursue | drop | 57.0 | not_aviation: no aviation terms found |
| Apex Oil Lab | review | drop | 70.5 | not_aviation: matched 'not aviation' |
| MRT Laboratories | review | drop | 64.5 | not_aviation: matched 'not aviation' |
| MyFAA.com | review | pursue | 76.5 |  |
| FindAircraft.com | pursue | review | 59.0 |  |
| Guardian Jet | pursue | review | 56.0 |  |
| CoachAir Aviation Intelligence | review | drop | 76.5 | too_early_or_tiny: matched 'Early-stage' |
| Aviation Analytics | drop | pursue | 81.0 |  |
| Hayes Instrument Service | review | drop | 64.5 | not_aviation: matched 'not aviation' |
| Tra-Cal | review | drop | 64.5 | not_aviation: matched 'not aviation' |
| Patron Compliance Solutions | review | drop | 76.5 | not_aviation: matched 'FMCSA' |

## Disagreements: claude_scorer (notes withheld - headline) scorer (8)

| Company | Searcher | Agent | Score | Hard-fail reason |
|---|---|---|---|---|
| Visual Approach Analytics | pursue | review | 58.0 |  |
| Apex Oil Lab | review | drop | 53.0 | Not aviation-related: described as serving industrial equipment with no stated aviation customers or workflow |
| MyFAA.com | review | pursue | 83.0 |  |
| CoachAir Aviation Intelligence | review | drop | 65.0 | Early-stage company, per its description, so not a mature search-fund target. |
| Aviation Analytics | drop | pursue | 67.0 |  |
| BF Aerospace | pursue | drop | 58.0 | Part 145 component repair station is an MRO itself, which the thesis excludes (we buy service/data providers, not MROs). |
| APEX Waterjetting Global | pursue | review | 50.0 |  |
| Patron Compliance Solutions | review | drop | 56.0 | Not aviation-related: described as trucking fleet DOT/FMCSA compliance, with no evidence of aviation customers. |

## Disagreements: claude_scorer (with notes - leaky upper bound) scorer (15)

| Company | Searcher | Agent | Score | Hard-fail reason |
|---|---|---|---|---|
| AvBuyer | pursue | review | 55.0 |  |
| Predictronics | pursue | review | 57.0 |  |
| AviaCost | pursue | drop | 66.0 | Early-stage: founded in 2024, not a mature business |
| Visual Approach Analytics | pursue | review | 58.0 |  |
| Apex Oil Lab | review | drop | 53.0 | Not aviation-related: industrial equipment oil analysis, not focused on aviation. |
| MRT Laboratories | review | drop | 53.0 | not aviation-related |
| MyFAA.com | review | pursue | 77.0 |  |
| Jet Advisors | pursue | review | 59.0 |  |
| CoachAir Aviation Intelligence | review | drop | 57.0 | Early-stage company (founded 2022, ~4 staff, no reported revenue), outside the mature search-fund target. |
| Aviation Analytics | drop | pursue | 67.0 |  |
| Aerosecure Maintenance & Avionics | pursue | drop | 60.0 | Is itself a Part 145 MRO/repair station; thesis excludes buying MROs, only service/data providers to them. |
| APEX Waterjetting Global | pursue | review | 50.0 |  |
| Hayes Instrument Service | review | drop | 53.0 | Not aviation-related: general electronics calibration, not aviation-specific |
| Tra-Cal | review | drop | 50.0 | not aviation-related |
| Patron Compliance Solutions | review | drop | 53.0 | Not aviation-related (trucking/FMCSA-focused) and early-stage (founded 2024). |
