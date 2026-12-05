# 2-minute video script (about 290 words, addressed to a searcher)

One line per slide. The same text is in the speaker notes of the deck.

| Slide | Speaker | Time | Line |
|---|---|---|---|
| 1 Cover | Arthur | 0:00-0:10 | A searcher who wants to buy an aviation-services company gets long lists of names. Each one must be researched by hand. We built an agent that does it. |
| 2 Problem | Arthur | 0:10-0:20 | The searcher asks five questions: aviation, recurring revenue, size, independence, asset-light. That takes about twenty minutes per company. |
| 3 Workflow | Jonathan | 0:20-0:32 | Our agent starts from only the name and the city. It decides what to search and read, writes a profile with sources, and scores it three times. |
| 4 Agent at work | Jonathan | 0:32-0:44 | Here is a real run. From "BF Aerospace, Fort Lauderdale", in 52 seconds it found a parts distributor with airline customers, eleven to fifty staff, independent. |
| 5 What the searcher gets | Jonathan | 0:44-0:56 | What does the searcher get? A ranked shortlist, a profile for each company, and a draft email ready to send. The searcher adds the owner's name, checks it, and sends it. The agent never sends. |
| 6 Design | Jonathan | 0:56-1:04 | The agent can only search and read. Code caps the searches, flags doubts, and removes personal data. |
| 7 Results | Jose Manuel | 1:04-1:18 | Does it work? Saying yes to everyone catches no bad fit. Keyword rules catch six of fifteen. Our agent catches eleven of fifteen and keeps thirty-seven of forty-two good companies. None is lost silently. |
| 8 Wins and fails | Jose Manuel | 1:18-1:32 | It finds facts the list does not have, like a firm that makes oxygen generators for vets. It also caught ten companies in the wrong city. But it follows the thesis too literally, so the thesis needs a fix. |
| 9 Impact | Arthur | 1:32-1:46 | The searcher saves about seventy percent of the time. Close calls can change between runs, so the majority decides and the searcher checks them. |
| 10 Recommendations | Arthur | 1:46-2:00 | Our recommendation: use it as the first screen with the searcher in control, fix the thesis, and test it next on a raw export of hundreds of names. Thank you. |

**Recording notes**
- Optional demo for slides 4 and 5: a screen capture of `python -m dealagent run --research` and of
  `outputs/research_run/research_profiles.md` and `outbox_drafts.json`.
- Show no names of people, emails or phone numbers. The repository contains none.
