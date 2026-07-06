"""Daily briefing: recent vault activity -> spoken summary + filed report."""

import time


def run(args, ctx):
    cutoff = time.time() - 24 * 3600
    recent = []
    for note in ctx.vault.iter_notes():
        try:
            if note.path.stat().st_mtime >= cutoff:
                recent.append(note)
        except OSError:
            continue

    if not recent:
        return "Nothing new in the vault since yesterday. All quiet."

    digest = "\n\n".join(
        f"### {n.title}\n{n.excerpt(500)}" for n in recent[:20]
    )

    if ctx.brain:
        skill_md = (ctx.config.skills_path / "daily-briefing" / "SKILL.md").read_text()
        briefing = ctx.brain(
            f"{skill_md}\n\nHere are the notes from the last 24 hours:\n\n{digest}\n\n"
            "Deliver the briefing now, as spoken prose."
        )
    else:
        titles = ", ".join(n.title for n in recent[:8])
        briefing = f"{len(recent)} notes touched in the last day: {titles}."

    if ctx.reports:
        ctx.reports.write("Daily Briefing", briefing, source="daily-briefing",
                          links=[n.title for n in recent[:20]])
    return briefing
