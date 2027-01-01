from datetime import date, timedelta
from uuid import UUID


def require(ok):
    if not ok:
        raise ValueError


def follow_up(start, days):
    require(type(days) is int and 1 <= days <= 3650)
    return start + timedelta(days=days)


def text(value, size):
    return isinstance(value, str) and value.strip() and len(value) <= size and "\x00" not in value


def parse(data):
    require(isinstance(data, dict) and set(data) == {"id", "date", "hive", "kind", "values"})
    hive, kind, v = data["hive"], data["kind"], data["values"]
    require(type(hive) is int and 1 <= hive <= 2147483647)
    require(isinstance(v, dict) and 0 < len(v) <= 60)
    start = date.fromisoformat(data["date"])
    key = UUID(data["id"])
    pending = []
    if kind == "plan":
        require(
            text(v.get("method"), 90)
            and isinstance(v.get("steps"), list)
            and 1 <= len(v["steps"]) <= 50
        )
        for step in v["steps"]:
            require(isinstance(step, dict) and text(step.get("task"), 160))
            require(type(step.get("after", False)) is bool and (not step.get("after") or pending))
            n = step["days"]
            require(type(n) is int)
            pending.append((v["method"], step["task"], start if n == 0 else follow_up(start, n)))
    elif kind == "biotech":
        require(set(v) <= {"Methode", "Folgetermin", "Anmerkungen"})
        method = v["Methode"]
        require(method in ("Königin käfigen", "Königin freilassen", "Totale Brutentnahme"))
        if "Anmerkungen" in v:
            require(text(v["Anmerkungen"], 4000))
        if "Folgetermin" in v:
            delay = v["Folgetermin"]
            require(text(delay, 4) and delay.isdecimal())
            pending.append((method, "Nachkontrolle", follow_up(start, int(delay))))
    else:
        require(kind in ("inspection", "harvest", "treatment", "profile", "honey", "medicine"))
        for k, value in v.items():
            require(
                text(k, 100)
                and (text(value, 4000) or (type(value) in (float, int) and abs(value) < 10000000))
            )
            if k in ("Stärke", "Wabensitz", "Sanftmut", "Futtermenge", "Schwarmneigung"):
                require(value in ("1", "2", "3", "4"))
        if "In Tagen" in v:
            require(kind == "inspection" and v["In Tagen"] in ("3", "7", "10", "14"))
            pending.append(
                ("Durchsicht", "Nächste Kontrolle", follow_up(start, int(v["In Tagen"])))
            )
    return key, dict(hive=hive, kind=kind, date=start, values=v), pending
