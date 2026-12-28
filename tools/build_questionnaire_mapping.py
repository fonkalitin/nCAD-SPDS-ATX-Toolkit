"""Собрать нейтральную карту подписей ОЛ из runtime-индекса. Без Office/CAD."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "runtime" / "expert-kb"
PUB = Path(__file__).resolve().parents[1] / "knowledge" / "atx" / "expert-kb"


def key(text: str) -> str:
    return re.sub(r"\s+", "", text).lower().replace("ё", "е")


RAW = [
    ("Позиция (количество)|Позиционное обозначение (количество):", "identity", "Обозначения экземпляров и их количество; тег не гарантирует идентичность между документами.", "Сопоставить позиции со СВП и ведомостью, не считать число подписей количеством приборов."),
    ("Агрегатное состояние", "phase", "Фаза среды при рабочих условиях.", "Определяет пригодность принципа измерения и отбора импульса."),
    ("Среда", "medium", "Состав и свойства измеряемой технологической среды.", "Проверить материалы смачиваемых частей, уплотнения, коррозию и опасные свойства."),
    ("Место установки", "installation_location", "Аппарат, линия или конструкция установки прибора.", "Уточняет монтаж, трассу и условия среды; сама строка не доказывает классификацию зоны."),
    ("Система управления", "control_system", "Принадлежность канала к системе управления или защиты.", "Сопоставить канал РСУ/ПАЗ, требования независимости и кабельный маршрут."),
    ("Маркировка взрывозащиты", "ex_marking", "Полная маркировка выбранного исполнения.", "Сопоставить зону, группу, температуру, сертификат и особые условия."),
    ("Выходной сигнал", "signal", "Электрический интерфейс и диагностическое поведение выхода.", "Определяет тип входа, барьер/реле, питание и число жил."),
    ("Шкала прибора (диапазон уставок ),", "range", "Настроенный диапазон или диапазон допустимых уставок.", "Не смешивать предел сенсора, шкалу, уставку и аварийный предел."),
]


def main():
    index_path = BASE / "questionnaire-index.json"
    if not index_path.is_file():
        raise SystemExit("Сначала соберите runtime/expert-kb/questionnaire-index.json")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    dictionary = {}
    for labels, concept, meaning, impact in RAW:
        for label in labels.split("|"):
            dictionary[key(label)] = (concept, meaning, impact)
    rows = []
    seen = set()
    for doc in index.get("documents") or []:
        for label in doc.get("labels") or []:
            ident = key(label)
            if ident in seen:
                continue
            seen.add(ident)
            found = dictionary.get(ident)
            item = {
                "label": label,
                "status": "mapped" if found else "unmapped",
                "interpretation_status": "expert_review",
                "normative_basis": "not_verified",
            }
            if found:
                item.update(concept_id=found[0], meaning=found[1], design_consequence=found[2])
            else:
                item["reason"] = "Нужно прочитать структуру листа; автоматическое толкование не назначено"
            rows.append(item)
    result = {
        "version": "1.0.0",
        "scope": "Нейтральная карта подписей. Имена файлов, SHA, метаданные и заполненные значения не входят.",
        "coverage": dict(Counter(row["status"] for row in rows)),
        "rows": rows,
    }
    BASE.mkdir(parents=True, exist_ok=True)
    (BASE / "questionnaire-mapping.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(result["coverage"])


if __name__ == "__main__":
    main()
