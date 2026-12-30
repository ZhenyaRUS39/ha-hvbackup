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
        )

    def edit(self, value):
        self.coordinator.edit(self.vm, self.key, value)
