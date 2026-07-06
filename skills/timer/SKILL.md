---
name: timer
description: Set a countdown timer that announces itself out loud when done.
triggers:
  - "\\bset (?:a )?timer\\b(?P<args>.*)$"
  - "\\btimer for (?P<args>.+)$"
  - "\\bremind me in (?P<args>.+)$"
examples:
  - "Set a timer for 10 minutes"
  - "Remind me in 45 seconds to check the oven"
---

# Timer

Parse a duration (seconds, minutes, hours — words or digits) and an optional
label from the utterance. Confirm immediately; when the timer fires, announce
it through the speaker even if a conversation is in progress.
