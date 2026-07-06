"""Note capture: verbatim thought -> vault Inbox, auto-wikilinked."""

from datetime import datetime


def run(args, ctx):
    text = args.strip()
    if not text:
        return "I didn't catch what to note down."

    # Link any existing vault note whose title appears in the text.
    body = text
    if ctx.vault:
        for note in ctx.vault.iter_notes():
            title = note.title
            if len(title) > 3 and title.lower() in body.lower() and f"[[{title}]]" not in body:
                idx = body.lower().index(title.lower())
                body = body[:idx] + f"[[{body[idx:idx + len(title)]}]]" + body[idx + len(title):]

    stamp = datetime.now().strftime("%Y-%m-%d %H%M")
    title_words = " ".join(text.split()[:6])
    inbox = ctx.config.vault.inbox_dir if ctx.config else "Inbox"
    path = ctx.vault.write(
        title=f"{stamp} {title_words}",
        body=body,
        folder=inbox,
        frontmatter={"type": "capture", "source": "voice"},
    )
    return f"Noted. Filed as {path.stem} in the inbox."
