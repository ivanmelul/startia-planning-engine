"""Hours from Monday 00:00 shown as a weekday and a clock time, in English or Spanish."""
from __future__ import annotations

from planning.contract import WEEK_HOURS

DAYS = {"en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), "es": ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")}
WEEK_SUFFIX = {"en": " (+%dw)", "es": " (+%d sem)"}


def hour_label(hour: float, lang: str = "en") -> str:
    """The week ends at 'Sun 24:00'; later hours carry a week suffix."""
    if lang not in DAYS:
        raise ValueError("unknown language %r (use one of %s)" % (lang, ", ".join(sorted(DAYS))))
    days = DAYS[lang]
    if hour == WEEK_HOURS:
        return "%s 24:00" % days[6]
    day = int(hour // 24)
    rem = hour - day * 24
    hh, mm = int(rem), int(round((rem - int(rem)) * 60))
    if mm == 60:
        hh, mm = hh + 1, 0
    if hh == 24:
        day, hh = day + 1, 0
    weeks = day // 7
    return "%s %02d:%02d%s" % (days[day % 7], hh, mm, WEEK_SUFFIX[lang] % weeks if weeks else "")
