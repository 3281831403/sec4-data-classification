from classify import (
    classify,
    classify_batch,
    match_rules,
    parse_rules,
    pick_level,
)


def test_parse_rules_normalizes_pattern_and_level():
    parsed = parse_rules(
        [{"pattern": " Email ", "level": " secret ", "priority": 3}]
    )
    assert parsed == [{"pattern": "email", "level": "SECRET", "priority": 3}]


def test_match_rules_returns_all_hits_by_priority():
    rules = [
        {"pattern": "email", "level": "INTERNAL", "priority": 1},
        {"pattern": "contact_email", "level": "SECRET", "priority": 9},
    ]
    matches = match_rules("contact_email", rules)
    assert [match["level"] for match in matches] == ["SECRET", "INTERNAL"]


def test_pick_level_returns_highest_level():
    matches = [
        {"pattern": "a", "level": "PUBLIC", "priority": 1},
        {"pattern": "b", "level": "SECRET", "priority": 5},
        {"pattern": "c", "level": "INTERNAL", "priority": 3},
    ]
    assert pick_level(matches) == "SECRET"


def test_classify_reports_level_and_evidence():
    rules = [{"pattern": "email", "level": "CONFIDENTIAL", "priority": 5}]
    result = classify("email", rules, {"default_level": "PUBLIC"})
    assert result["level"] == "CONFIDENTIAL"
    assert result["matched"][0]["pattern"] == "email"
    assert result["is_default"] is False


def test_batch_keeps_tables_independent():
    tables = [
        {
            "name": "orders",
            "fields": ["email"],
            "rules": [{"pattern": "email", "level": "SECRET", "priority": 5}],
        },
        {"name": "exports", "fields": ["email"], "rules": []},
    ]
    result = classify_batch(tables, [])
    assert result["orders"]["email"]["level"] == "SECRET"
    assert result["exports"]["email"]["level"] == "INTERNAL"