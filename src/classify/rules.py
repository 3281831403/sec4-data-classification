"""Rule based data classification.

The classification contract is:

* every rule that matches a field is collected (not just the first one);
* matches are ordered by ``priority`` from high to low;
* when several matches disagree, the highest level wins;
* the result records the matched rules so a level can be traced back to them;
* fields with no match fall back to the policy default level;
* the same field always classifies to the same level, and every table in a
batch is classified independently with its own rules and policy.
"""

LEVELS = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "SECRET")
DEFAULT_LEVEL = "INTERNAL"

_LEVEL_RANK = {level: index for index, level in enumerate(LEVELS)}


def _normalize_level(value):
    if value is None:
        return ""
    return str(value).strip().upper()


def _normalize_field(value):
    if value is None:
        return ""
    return str(value).strip().lower()


def _priority(value):
    """Return a comparable integer priority, tolerating bad input."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def parse_rules(rules) -> list:
    """Parse a sequence of rule mappings into the working rule shape."""
    parsed = []
    for item in rules or []:
        if not isinstance(item, dict):
            continue
        parsed.append(
            {
                "pattern": _normalize_field(item.get("pattern", "")),
                "level": _normalize_level(item.get("level")),
                "priority": _priority(item.get("priority", 0)),
            }
        )
    return parsed


def match_rules(field, rules) -> list:
    """Return every rule that applies to a field, highest priority first.

    A rule applies when its (normalized) pattern is a substring of the
    (normalized) field name.  All hits are returned so the result can be
    traced back to every rule that contributed to it; the ordering is by
    descending priority and, for equal priorities, the original rule order
    (a stable sort keeps the result deterministic).
    """
    text = _normalize_field(field)
    matches = []
    for rule in rules or []:
        if not isinstance(rule, dict):
            continue
        pattern = _normalize_field(rule.get("pattern", ""))
        if pattern and pattern in text:
            matches.append(rule)
    return sorted(matches, key=lambda rule: -_priority(rule.get("priority", 0)))


def pick_level(matches) -> str:
    """Pick the highest level among the rules that matched.

    Priority decides the order in which rules are evaluated, but when
    several rules match, the strongest (highest) level wins.  Levels outside
    the known scale are ignored; when nothing usable is left, ``None`` is
    returned so the caller can fall back to the default level.
    """
    best_level = None
    best_rank = -1
    for match in matches or []:
        if not isinstance(match, dict):
            continue
        level = _normalize_level(match.get("level"))
        rank = _LEVEL_RANK.get(level)
        if rank is None:
            continue
        if rank > best_rank:
            best_level = level
            best_rank = rank
    return best_level


def apply_default(level, policy) -> str:
    """Return a usable level, falling back to the policy default.

    A missing or unknown level is replaced by ``policy["default_level"]``,
    which itself falls back to ``DEFAULT_LEVEL`` so classification always
    produces one of the defined levels.
    """
    normalized = _normalize_level(level)
    if normalized in _LEVEL_RANK:
        return normalized
    policy = policy or {}
    default = _normalize_level(policy.get("default_level", DEFAULT_LEVEL))
    if default in _LEVEL_RANK:
        return default
    return DEFAULT_LEVEL


def classify(field, rules, policy=None) -> dict:
    """Classify a single field against a rule set."""
    parsed = parse_rules(rules)
    matches = match_rules(field, parsed)
    level = pick_level(matches)
    if level is None:
        level = apply_default(None, policy)
        is_default = True
    else:
        is_default = False
    return {
        "field": _normalize_field(field),
        "level": level,
        "matched": matches,
        "is_default": is_default,
    }


def check_consistency(results) -> list:
    """Report fields whose level differs between tables.

    ``results`` is the mapping produced by :func:`classify_batch` (table name
    -> field name -> classification result), but a flat sequence of
    classification results is accepted as well.  One message is returned per
    field whose level is not the same in every table it appears in.
    """
    field_entries = {}

    if isinstance(results, dict):
        for table, rows in results.items():
            if not isinstance(rows, dict):
                continue
            for field, result in rows.items():
                if isinstance(result, dict):
                    name = result.get("field", field)
                    level = result.get("level")
                else:
                    name = field
                    level = result
                field_entries.setdefault(_normalize_field(name), []).append(
                    (str(table), _normalize_level(level))
                )
    elif isinstance(results, (list, tuple)):
        for result in results:
            if not isinstance(result, dict):
                continue
            field_entries.setdefault(_normalize_field(result.get("field", "")), []).append(
                (str(result.get("table", "")), _normalize_level(result.get("level")))
            )

    issues = []
    for field in sorted(field_entries):
        entries = sorted(field_entries[field], key=lambda entry: entry[0])
        levels = {level for _, level in entries}
        if len(levels) > 1:
            detail = ", ".join("%s=%s" % (table, level) for table, level in entries)
            issues.append("field '%s' has inconsistent levels: %s" % (field, detail))
    return issues


def validate_rules(rules) -> list:
    """Return the problems found in a rule set."""
    issues = []
    for index, rule in enumerate(rules or []):
        if not isinstance(rule, dict):
            issues.append("rule %d is not a mapping" % index)
            continue
        pattern = _normalize_field(rule.get("pattern", ""))
        if not pattern:
            issues.append("rule %d has an empty pattern" % index)
        level = _normalize_level(rule.get("level"))
        if level not in _LEVEL_RANK:
            issues.append("rule %d has an invalid level %r" % (index, rule.get("level")))
        priority = rule.get("priority", 0)
        try:
            int(priority)
        except (TypeError, ValueError):
            issues.append("rule %d has an invalid priority %r" % (index, priority))
    return issues


def classify_batch(tables, rules=None, policy=None) -> dict:
    """Classify every field of every table.

    Each table is classified on its own: a table's ``rules`` (when given,
    even an empty list) and ``policy`` override the batch-wide ones and are
    never shared with another table.  Nothing is cached between tables, so
    the same column cannot inherit another table's classification.
    """
    results = {}
    for table in tables or []:
        if not isinstance(table, dict):
            continue
        name = table.get("name", "")
        if "rules" in table:
            table_rules = table.get("rules") or []
        else:
            table_rules = rules
        table_policy = table.get("policy")
        if table_policy is None:
            table_policy = policy
        rows = {}
        for field in table.get("fields", []) or []:
            rows[field] = classify(field, table_rules, table_policy)
        results[name] = rows
    return results
