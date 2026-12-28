"""Бюджет напряжения последовательной DC-цепи, не заключение Ex/SIL.

Сопротивление участков задается при расчетной температуре. Каждый участок
описывает физический проводник, поэтому автоматического множителя 2 нет.
"""
import math


def dc_budget(data):
    required = ('supply_min_V', 'load_min_V', 'current_A', 'segments', 'fixed_drops_V')
    missing = [key for key in required if data.get(key) is None]
    if missing:
        return {'status': 'not_evaluated', 'missing': missing}
    def number(value, name):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(name + ': требуется конечное неотрицательное число')
        return value
    supply = number(data['supply_min_V'], 'supply_min_V')
    load = number(data['load_min_V'], 'load_min_V')
    current = number(data['current_A'], 'current_A')
    if not isinstance(data['segments'], list) or not data['segments']:
        raise ValueError('segments: необходим непустой список проводников')
    resistance = 0.0
    ids = set()
    for segment in data['segments']:
        for key in ('id', 'length_m', 'resistance_ohm_per_km'):
            if segment.get(key) is None:
                return {'status': 'not_evaluated', 'missing': ['segment.' + key]}
        if not isinstance(segment['id'], str) or not segment['id'] or segment['id'] in ids:
            raise ValueError('Идентификаторы участков должны быть непустыми и уникальными')
        ids.add(segment['id'])
        resistance += number(segment['length_m'], 'length_m') * number(segment['resistance_ohm_per_km'], 'resistance_ohm_per_km') / 1000
    if not isinstance(data['fixed_drops_V'], list):
        raise ValueError('fixed_drops_V: требуется список')
    fixed = sum(number(v, 'fixed_drop') for v in data['fixed_drops_V'])
    wire_drop = current * resistance
    available = supply - fixed - wire_drop
    margin = available - load
    return {'status': 'pass' if margin >= 0 else 'fail', 'scope': 'dc_voltage_budget_only',
            'method_version': '1.0.0', 'resistance_ohm': resistance,
            'wire_drop_V': wire_drop, 'fixed_drop_V': fixed,
            'load_available_V': available, 'margin_V': margin,
            'excluded': ['Ex', 'SIL', 'ampacity', 'short_circuit', 'HART_impedance', 'transients', 'temperature_conversion']}
