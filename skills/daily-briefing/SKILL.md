---
name: daily-briefing
description: Summarize recent vault activity — new captures, reports, and open threads — as a spoken briefing.
triggers:
  - "\\b(daily|morning) brief(ing)?\\b"
  - "\\bwhat('s| is) new\\b.*\\b(vault|notes)\\b"
  - "\\bcatch me up\\b"
examples:
  - "Jarvis, morning briefing"
  - "Catch me up"
---

# Daily Briefing

Collect the notes created or modified in the last 24 hours, hand them to the
brain, and deliver a briefing that:

- opens with a one-sentence headline of the day
- groups items by theme, not by folder
- flags anything that reads like an open task or unanswered question
- stays under 90 seconds when spoken aloud

The full briefing is also filed as a report, wikilinked to every note it
mentions, so briefings chain into a queryable daily log.
