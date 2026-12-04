# 2-minute video script (about 300 words, addressed to a searcher)

One line per slide. The same text is in the speaker notes of the deck.

| Slide | Speaker | Time | Line |
|---|---|---|---|
| 1 Cover | Arthur | 0:00-0:12 | A searcher looking for an aviation-services company to buy gets long lists of names from sourcing platforms. Each one must be researched by hand. We built an agent that does this first pass. |
| 2 Problem | Arthur | 0:12-0:24 | The searcher asks five questions: is it aviation, is revenue recurring, is it the right size, is it independent, is it asset-light. Answering them takes about twenty minutes per company. |
| 3 Workflow | Jonathan | 0:24-0:38 | Our agent starts from only the name and the city. Claude decides what to search and which pages to read, writes a profile with sources, and scores it three times. The searcher approves, and the agent cannot send anything. |
| 4 Agent at work | Jonathan | 0:38-0:52 | Here is a real run. From "BF Aerospace, Fort Lauderdale", in 52 seconds it found a parts distributor with a repair station, airline customers, eleven to fifty staff, independent. Every fact has a source. |
| 5 Design | Jonathan | 0:52-1:04 | We gave it our own search tools, because the course gateway drops built-in search, and the model just invented websites. Code also caps the searches and removes names and phone numbers. |
| 6 Results | Jose Manuel | 1:04-1:20 | Does it work? Saying yes to every company catches no bad fit. Keyword rules catch six of fifteen. Our agent catches eleven of fifteen and keeps thirty-seven of forty-two good companies. No good company is lost silently. |
| 7 Wins and fails | Jose Manuel | 1:20-1:34 | It finds what a list cannot say, like a firm that makes oxygen generators for vets, and it flagged ten companies in the wrong city. But it follows the thesis to the letter, so the thesis needs fixing. |
| 8 Impact | Arthur | 1:34-1:48 | It saves about seventy percent of the searcher's time, for four cents per company. Some close calls change between runs, so the majority decides and the searcher checks them. |
| 9 Recommendations | Arthur | 1:48-2:00 | Our recommendation: use it as the first screen with the searcher in control, fix the thesis, and test it next on a raw export of hundreds of names. Thank you. |

**Recording notes**
- Optional demo for slide 4: a screen capture of `python -m dealagent run --research` and of
  `outputs/research_run/research_profiles.md` (BF Aerospace section).
- Show no names of people, emails or phone numbers. The repository contains none.
