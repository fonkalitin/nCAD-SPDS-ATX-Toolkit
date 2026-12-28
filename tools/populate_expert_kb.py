"""Добавить проверяемый первый пакет знаний без стирания чужих записей."""
import json
from pathlib import Path
import jsonschema

BASE = Path(__file__).resolve().parents[1] / 'knowledge/atx/expert-kb'


def main():
    path = BASE / 'knowledge-map.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    sources = [
        {'id': 'pf-stc4-2014', 'uri': 'https://files.pepperl-fuchs.com/selector_files/navi/productInfo/pds/122580_eng.pdf', 'verification': 'text_reviewed', 'edition': '2014-12-01; historical edition, current applicability not established'},
        {'id': 'pf-sr2-2026', 'uri': 'https://files.pepperl-fuchs.com/webcat/navi/productInfo/pds/70101737_eng.pdf', 'verification': 'text_reviewed', 'edition': '2026-08-27'},
        {'id': 'dc-budget-method', 'uri': '../../../tools/atx_review/electrical_budget.py', 'verification': 'text_reviewed', 'edition': '1.0.0; physical model, not normative acceptance'},
    ]
    def record(ident, kind, text, source, locator, applicability, inputs, explanation):
        return {'id': ident, 'kind': kind, 'statement': text, 'status': 'expert_review',
                'applicability': applicability, 'inputs': inputs,
                'source_refs': [{'source_id': source, 'locator': locator}],
                'ontology_refs': [], 'unknown_policy': 'not_evaluated',
                'explanation': explanation,
                'validation_cases': ['positive: exact applicability and complete inputs', 'negative: incompatible configuration', 'incomplete: missing model or revision -> not_evaluated']}
    records = [
        record('AI.PF.STC4.FIELD_SUPPLY', 'connection', 'Расчет питания полевого прибора ведется по доступному напряжению выбранного входа барьера, отдельно от его питания.', 'pf-stc4-2014', 'page 2, Input', ['KFD2-STC4-Ex1, edition 2014-12-01', 'terminals 1+/3, 20 mA'], ['barrier_revision', 'transmitter_min_V', 'cable_resistance_at_temperature'], 'В этой редакции приведено >=16 V при 20 mA; не переносить число на другой ток или модификацию. Точное сопоставление свойства онтологии еще не выполнено.'),
        record('AI.PF.STC4.HART', 'compatibility_rule', 'HART-сопротивление выбирается с учетом уже имеющейся нагрузки и предусмотренной схемы барьера.', 'pf-stc4-2014', 'page 1, Function', ['KFD2-STC4-Ex1, edition 2014-12-01'], ['loop_impedance', 'terminal_configuration'], 'Паспорт предусматривает встроенное сопротивление 250 ohm между 8 и 9 при недостаточной нагрузке. Это не предписание добавлять его во все петли.'),
        record('DI.PF.SR2.LFD', 'connection', 'Для DI хранить настройку контроля линии и инверсии вместе с типом датчика.', 'pf-sr2-2026', 'pages 1–2, Function and Input', ['KFD2-SR2-Ex1.W, edition 2026-08-27'], ['NAMUR_or_contact', 'DIP_configuration', 'field_circuit', 'required_safe_state'], 'Устройство принимает NAMUR или сухой контакт; контроль линии отключаемый, при неисправности реле обесточивается. Требуется проверка соответствия логике проекта.'),
        record('CALC.DC.BUDGET', 'calculation', 'Запас напряжения последовательной DC-цепи равен доступному напряжению нагрузки минус ее минимально необходимое напряжение.', 'dc-budget-method', 'dc_budget; test_electrical_budget.py', ['steady-state DC', 'fixed drops valid at selected current', 'segment resistance at design temperature'], ['supply_min_V', 'load_min_V', 'current_A', 'segments', 'fixed_drops_V'], 'Сегменты описывают каждый проводник. Нет скрытого множителя 2. pass ограничен бюджетом напряжения и не подтверждает Ex/SIL/нагрев/HART. Нормативный запас не задан.'),
    ]
    for collection, additions in ((data['sources'], sources), (data['records'], records)):
        index = {x['id']: x for x in collection}
        for item in additions:
            if item['id'] in index and index[item['id']] != item:
                raise ValueError('Конфликт существующей записи: ' + item['id'])
            if item['id'] not in index:
                collection.append(item)
    schema = json.loads((BASE / 'kb.schema.json').read_text(encoding='utf-8'))
    jsonschema.validate(data, schema)
    source_ids = {s['id'] for s in data['sources']}
    for r in data['records']:
        assert all(ref['source_id'] in source_ids for ref in r['source_refs'])
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Knowledge records:', len(data['records']), '; schema and references OK')


if __name__ == '__main__':
    main()
