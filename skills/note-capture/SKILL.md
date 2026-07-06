---
name: note-capture
description: Capture a spoken thought into the vault inbox as a markdown note.
triggers:
  - "^(?:jarvis[, ]+)?(?:take a note|note to self|remember)[:, ]*(?P<args>.+)$"
  - "^capture[:, ]+(?P<args>.+)$"
examples:
  - "Take a note: ship the demo build Friday"
  - "Remember the client prefers dark mode"
---

# Note Capture

Write the utterance verbatim into the vault's Inbox folder. Mentioned topics
that already exist as notes become `[[wikilinks]]`, wiring the new thought
into the memory graph automatically.
