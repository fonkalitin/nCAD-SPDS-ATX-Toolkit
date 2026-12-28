"""Проверка полноты формулировок замечаний комплекта АТХ."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "id",
    "rule_ids",
    "severity",
    "status",
    "title",
    "places",
    "observed",
    "essence",
    "why",
    "recommendation",
    "tracking",
    "suz",
)
ALLOWED_STATUS = {"pass", "fail", "needs_review", "not_evaluated", "not_applicable"}
TERSE_PATTERNS = (
    re.compile(r"\b\d+\s+против\s+\d+\b", re.I),
    re.compile(r"сумма перечней.{0,40}расход", re.I),
    re.compile(r"в перечне LS .{0,20}вместо", re.I),
)
LOCATOR_HINTS = (
    "лист",
    "стр.",
    "таблиц",
    "схем",
    "перечн",
    "спецификац",
    "адресац",
    "опросн",
    "позиц",
)


class WordingError(ValueError):
    """Замечание сформулировано слишком кратко или без места."""


def _text(value: Any) -> str:
    return str(value or "").strip()


def validate_issue(issue: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    issue_id = _text(issue.get("id")) or "<без номера>"
    for field in REQUIRED_FIELDS:
        if field not in issue or issue.get(field) in (None, "", []):
            errors.append(f"{issue_id}: нет поля {field}")
    status = _text(issue.get("status"))
    if status and status not in ALLOWED_STATUS:
        errors.append(f"{issue_id}: недопустимый статус {status}")
    title = _text(issue.get("title"))
    essence = _text(issue.get("essence"))
    why = _text(issue.get("why"))
    recommendation = _text(issue.get("recommendation"))
    places = issue.get("places") or []
    observed = issue.get("observed") or []
    if title and len(title) < 40:
        errors.append(f"{issue_id}: заголовок слишком короткий")
    if essence and len(essence) < 220:
        errors.append(f"{issue_id}: суть короче 220 знаков")
    if why and len(why) < 80:
        errors.append(f"{issue_id}: не раскрыто, почему это важно")
    if recommendation and len(recommendation) < 60:
        errors.append(f"{issue_id}: рекомендация слишком краткая")
    suz = issue.get("suz") or {}
    suz_text = _text(suz.get("text"))
    suz_where = _text(suz.get("where"))
    suz_action = _text(suz.get("action"))
    if not suz_where or not suz_text or not suz_action:
        errors.append(f"{issue_id}: в suz нужны where, text и action")
    if suz_text and not (90 <= len(suz_text) <= 420):
        errors.append(f"{issue_id}: текст СУЗ должен быть 90–420 знаков")
    if suz_action and len(suz_action) < 30:
        errors.append(f"{issue_id}: действие в СУЗ слишком краткое")
    if suz_text:
        for pattern in TERSE_PATTERNS:
            if pattern.search(suz_text):
                errors.append(f"{issue_id}: в СУЗ краткая формула без раскрытия")
    if isinstance(places, list) and len(places) < 2:
        errors.append(f"{issue_id}: нужно указать не меньше двух мест сверки")
    if isinstance(observed, list) and len(observed) < 2:
        errors.append(f"{issue_id}: нужно привести оба наблюдённых значения")
    blob = " ".join([title, essence, why, recommendation, " ".join(map(str, places))])
    if blob and not any(hint in blob.lower() for hint in LOCATOR_HINTS):
        errors.append(f"{issue_id}: нет указания листа, таблицы или позиции")
    for pattern in TERSE_PATTERNS:
        if pattern.search(essence) and len(essence) < 280:
            errors.append(f"{issue_id}: краткая формула без раскрытия места и причины")
    for item in observed:
        if not isinstance(item, dict) or not _text(item.get("source")) or not _text(item.get("value")):
            errors.append(f"{issue_id}: наблюдение без источника или значения")
            break
    return errors


def validate_findings(findings: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    issues = findings.get("issues")
    if not isinstance(issues, list) or not issues:
        return ["нет списка issues"]
    seen: set[str] = set()
    for issue in issues:
        issue_id = _text(issue.get("id"))
        if issue_id in seen:
            errors.append(f"повтор номера {issue_id}")
        seen.add(issue_id)
        errors.extend(validate_issue(issue))
    return errors


def assert_findings(findings: dict[str, Any]) -> None:
    errors = validate_findings(findings)
    if errors:
        raise WordingError("; ".join(errors))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Проверить полноту формулировок замечаний")
    parser.add_argument("findings")
    args = parser.parse_args(argv)
    findings = json.loads(Path(args.findings).read_text(encoding="utf-8"))
    errors = validate_findings(findings)
    if errors:
        print("\n".join(errors))
        return 1
    print("формулировки полные")
    return 0


if __name__ == "__main__":
    sys.exit(main())
