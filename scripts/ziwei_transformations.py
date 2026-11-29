"""十四主星及左辅右弼、文昌文曲的十干四化与宫干飞化/自化。"""
import json
from pathlib import Path

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'

with (Path(__file__).resolve().parents[1] / 'rules' / 'four_transformations.json').open(encoding='utf-8') as stream:
    TRANSFORMATION_RULES = json.load(stream)
with (Path(__file__).resolve().parents[1] / 'rules' / 'auxiliary_stars.json').open(encoding='utf-8') as stream:
    AUXILIARY_RULES = json.load(stream)


def auxiliary_positions(lunar_month, hour_index):
    """左辅、右弼、文昌、文曲定位。"""
    if not 1 <= lunar_month <= 12 or not 0 <= hour_index <= 11:
        raise ValueError('辅星定位要求农历月为1至12、时辰索引为0至11')
    inputs = {'lunar_month': lunar_month, 'hour_index': hour_index}
    result = {}
    for star, rule in AUXILIARY_RULES['stars'].items():
        value = inputs[rule['input']]
        result[star] = (BRANCHES.index(rule['base']) +
                        rule['direction'] * (value + rule['offset'])) % 12
    return result


def transformations_for_stem(stem, star_positions, name_by_index):
    if stem not in TRANSFORMATION_RULES['table']:
        raise ValueError('四化天干须为甲至癸')
    result = []
    for transformation, star in zip(TRANSFORMATION_RULES['order'],
                                    TRANSFORMATION_RULES['table'][stem]):
        if star not in star_positions:
            raise ValueError(f'四化原星缺少落宫：{stem}干{star}化{transformation}')
        index = star_positions[star]
        item = {
            '四化': transformation,
            '原星': star,
            '地支': BRANCHES[index],
            '本命宫': name_by_index[index],
        }
        if transformation == '忌':
            clash = (index + 6) % 12
            item['忌冲'] = f"{name_by_index[clash]}({BRANCHES[clash]})"
        result.append(item)
    return result


def palace_flying_transformations(palaces, star_positions):
    name_by_index = {BRANCHES.index(palace['地支']): palace['宫名'] for palace in palaces}
    edges = []
    self_list = []
    for palace in palaces:
        source_index = BRANCHES.index(palace['地支'])
        for item in transformations_for_stem(palace['宫干'], star_positions, name_by_index):
            target_index = BRANCHES.index(item['地支'])
            is_self = source_index == target_index
            edge = {
                '发出宫': f"{palace['宫名']}({palace['宫干']}{palace['地支']})",
                '四化': item['四化'],
                '原星': item['原星'],
                '落宫': f"{item['本命宫']}({item['地支']})",
                '自化': is_self,
            }
            if '忌冲' in item:
                edge['忌冲'] = item['忌冲']
            edges.append(edge)
            if is_self:
                self_item = {
                    '宫名': palace['宫名'],
                    '地支': palace['地支'],
                    '原星': item['原星'],
                    '四化': item['四化'],
                }
                if '忌冲' in item:
                    self_item['忌冲'] = item['忌冲']
                self_list.append(self_item)
    return {'自化': self_list, '宫干飞化': edges}


def calculate_transformations(birth_stem, star_positions, limits, palaces, *, include_flying=False):
    name_by_index = {BRANCHES.index(palace['地支']): palace['宫名'] for palace in palaces}
    decadal = limits['大限']['当前']
    decadal_items = (transformations_for_stem(decadal['宫干'], star_positions, name_by_index)
                     if decadal.get('status') == 'available' else [])
    minor_stem = limits['小限']['宫干']
    year_stem = limits['流年']['天干']
    flying = palace_flying_transformations(palaces, star_positions)
    result = {
        '生年四化': {'天干': birth_stem, '项': transformations_for_stem(birth_stem, star_positions, name_by_index)},
        '大限四化': {'天干': decadal.get('宫干'), '项': decadal_items},
        '小限四化': {'天干': minor_stem, '项': transformations_for_stem(minor_stem, star_positions, name_by_index)},
        '流年四化': {'天干': year_stem, '项': transformations_for_stem(year_stem, star_positions, name_by_index)},
        '自化': flying['自化'],
    }
    if include_flying:
        result['宫干飞化'] = flying['宫干飞化']
    return result
