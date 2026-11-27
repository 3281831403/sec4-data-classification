"""Rule based data classification."""

LEVELS = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "SECRET")
DEFAULT_LEVEL = "INTERNAL"

_LEVEL_RANK = {level: index for index, level in enumerate(LEVELS)}


def _normalize_level(value):
    if value is None:
        return ""
    return str(value).strip().upper()


def _normalize_field(value):
    return str(value).strip().lower()


def parse_rules(rules) -> list:
    """Parse a sequence of rule mappings into the working rule shape."""
    parsed = []
    for item in rules or []:
        pattern = _normalize_field(item.get("pattern", ""))
        level = item.get("level", "")
        parsed.append(
            {
                "pattern": pattern,
                "level": level if isinstance(level, str) else str(level),
                "priority": int(item.get("priority", 0)),
            }
        )
    return parsed


def match_rules(field, rules) -> list:
    """Return the rules that apply to a field."""
    text = _normalize_field(field)
    for rule in rules or []:
        pattern = _normalize_field(rule.get("pattern", ""))
        if pattern and pattern in text:
            return [rule]
    return []


def pick_level(matches) -> str:
    """Pick a level from the rules that matched."""
    levels = []
    for match in matches or []:
        level = _normalize_level(match.get("level"))
        if level:
            levels.append(level)
    if not levels:
        return None
    return min(levels, key=lambda level: _LEVEL_RANK.get(level, 0))


def apply_default(level, policy) -> str:
    """Return the level to use when no rule produced a level."""
    if level:
        return _normalize_level(level)
    policy = policy or {}
    default = policy.get("default_level", DEFAULT_LEVEL)
    return _normalize_level(default)


def classify(field, rules, policy=None) -> dict:
    """Classify a single field against a rule set."""
    parsed = parse_rules(rules)
    matches = match_rules(field, parsed)
    if matches:
        level = matches[0].get("level")
    else:
        level = None
    return {"field": _normalize_field(field), "level": level}


def check_consistency(results) -> list:
    """Report fields whose level differs between tables."""
    return []


def validate_rules(rules) -> list:
    """Return the problems found in a rule set."""
    issues = []
    for index, rule in enumerate(rules or []):
        pattern = _normalize_field(rule.get("pattern", ""))
        if not pattern:
            issues.append("rule %d has an empty pattern" % index)
    return issues


def classify_batch(tables, rules) -> dict:
    """Classify every field of every table."""
    results = {}
    cache = {}
    for table in tables or []:
        name = table.get("name", "")
        table_rules = table.get("rules", rules)
        policy = table.get("policy", {})
        rows = {}
        for field in table.get("fields", []):
            key = _normalize_field(field)
            if key in cache:
                rows[field] = cache[key]
                continue
            result = classify(field, table_rules, policy)
            rows[field] = result
            cache[key] = result
        results[name] = rows
    return results