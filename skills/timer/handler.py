"""Timer: parse a duration, confirm, announce out loud when it fires."""

import re
import threading

UNITS = {
    "second": 1, "sec": 1, "s": 1,
    "minute": 60, "min": 60, "m": 60,
    "hour": 3600, "hr": 3600, "h": 3600,
}
WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "a": 1, "an": 1, "half": 0.5,
}
DURATION_RE = re.compile(
    r"(\d+(?:\.\d+)?|" + "|".join(WORD_NUMBERS) + r")\s*"
    r"(seconds?|secs?|minutes?|mins?|hours?|hrs?|[smh])\b",
    re.IGNORECASE,
)


def run(args, ctx):
    total = 0.0
    for amount, unit in DURATION_RE.findall(args):
        value = float(amount) if amount[0].isdigit() else WORD_NUMBERS[amount.lower()]
        total += value * UNITS[unit.lower().rstrip("s") if len(unit) > 1 else unit.lower()]
    if total <= 0:
        return "How long should the timer run?"

    label_match = re.search(r"\bto (.+)$", args, re.IGNORECASE)
    label = label_match.group(1).strip() if label_match else "your timer"

    speak = ctx.speak

    def fire():
        speak(f"Time's up — {label}.")
        if ctx.bus:
            ctx.bus.publish("timer.fired", label=label, seconds=total)

    threading.Timer(total, fire).start()
    if ctx.bus:
        ctx.bus.publish("timer.set", label=label, seconds=total)

    if total >= 3600:
        value, unit = total / 3600, "hour"
    elif total >= 60:
        value, unit = total / 60, "minute"
    else:
        value, unit = total, "second"
    plural = "" if value == 1 else "s"
    return f"Timer set for {value:g} {unit}{plural}."
