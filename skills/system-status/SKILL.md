---
name: system-status
description: Report the machine's health — disk space, load average, uptime.
triggers:
  - "\\b(system|machine) status\\b"
  - "\\bhow('s| is) the (system|machine)\\b"
  - "\\bstatus report\\b"
examples:
  - "Jarvis, system status"
  - "How's the machine doing?"
---

# System Status

Summarize host health in one or two spoken sentences: disk usage on the root
volume, 1-minute load average, and uptime. Round numbers aggressively —
this is read aloud, not printed. A full snapshot is filed into the vault as
a report so trends are queryable later.
