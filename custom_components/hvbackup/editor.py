"""Build one draft per VM from the most recent confirmed Windows rule."""

from .entity import Entity

DAYS = (1, 2, 3, 4, 5, 6, 0)
MODES = ["off", "daily", "weekly", "interval"]


def fields(row):
    rule = row.get("rule") or {}
    days = str(rule.get("days", "")).split(",")
    return {
        "mode": rule.get("mode", "off") if row.get("auto") else "off",
        "minutes": rule.get("minutes", 60),
        "time": rule.get("time", "03:00"),
        "second": rule.get("second", "15:00"),
        "twice": bool(rule.get("second")),
        **{f"day_{d}": str(d) in days for d in DAYS},
    }


def relevant(key, draft):
    """Allow edits only for fields used by the currently selected mode."""
    mode = draft["mode"]
    if key == "minutes":
        return mode == "interval"
    if key.startswith("day_"):
        return mode == "weekly"
    if key in ("time", "twice", "second"):
        return mode in ("daily", "weekly") and (key != "second" or draft["twice"])
    return key == "mode"


def describe_schedule(row, language):
    """Format the host's last reported rule, independent of any pending edits."""
    ru = language == "ru"
    rule = row.get("rule") or {}
    mode = rule.get("mode")
    if row.get("auto") is False or mode == "off":
        return "Автокопирование выключено" if ru else "Automatic backups off"
    if not row.get("auto") or not mode:
        return None
    minutes = rule.get("minutes")
    if mode == "interval" and type(minutes) is int and 1 <= minutes <= 43200:
        prefix = "Интервал" if ru else "Interval"
        unit = "мин" if ru else "min"
        return f"{prefix} · {rule['minutes']} {unit}"
    if mode not in ("daily", "weekly") or not rule.get("time"):
        return None
    for value in (rule["time"], rule.get("second")):
        if value is not None and (not isinstance(value, str) or len(value) != 5):
            return None
    times = (" и " if ru else " and ").join(
        filter(None, (rule["time"], rule.get("second")))
    )
    if mode == "daily":
        prefix = "Ежедневно" if ru else "Daily"
        return f"{prefix} · {times}"
    labels = (
        ("Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб")
        if ru
        else ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
    )
    days = str(rule.get("days", "")).split(",")
    chosen = ", ".join(labels[d] for d in DAYS if str(d) in days)
    if not chosen:
        return None
    return (
        f"По дням недели · {chosen} в {times}"
        if ru
        else f"Weekly · {chosen} at {times}"
    )


def options(draft):
    mode = draft["mode"]
    result = {"mode": mode}
    if mode == "interval":
        result["minutes"] = draft["minutes"]
    if mode in ("daily", "weekly"):
        result["time"] = draft["time"]
        if draft["twice"]:
            result["second"] = draft["second"]
        if mode == "weekly":
            result["days"] = [d for d in DAYS if draft[f"day_{d}"]]
    return result


class RuleField(Entity):
    """Device controls are staged together until the user presses Save."""

    @property
    def draft(self):
        return self.coordinator.draft(self.vm)

    @property
    def available(self):
        h = self.coordinator
        return (
            super().available
            and h.controls
            and h.data.get("rulesEnabled") is True
            and bool(self.row.get("rule"))
            and relevant(self.key, self.draft)
        )

    def edit(self, value):
        self.coordinator.edit(self.vm, self.key, value)
