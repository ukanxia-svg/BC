TRUE_VALUES = {"y", "yes", "t", "true", "on", "1"}
FALSE_VALUES = {"n", "no", "f", "false", "off", "0"}

def is_truthy(val: str | bool | int | None) -> bool:
    if val is None or isinstance(val, (bool, int)):
        return bool(val)

    if isinstance(val, str):
        normalized = val.strip().lower()
        if normalized in TRUE_VALUES:
            return True
        if normalized in FALSE_VALUES:
            return False

    raise ValueError(f"invalid truth value {val!r}")
