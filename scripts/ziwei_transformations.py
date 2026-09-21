"""十四主星及左辅右弼、文昌文曲的十干四化落宫。"""
import json
from pathlib import Path

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'

with (Path(__file__).resolve().parents[1] / 'rules' / 'four_transformations.json').open(encoding='utf-8') as stream:
    TRANSFORMATION_RULES = json.load(stream)
with (Path(__file__).resolve().parents[1] / 'rules' / 'auxiliary_stars.json').open(encoding='utf-8') as stream:
    AUXILIARY_RULES = json.load(stream)


def auxiliary_positions(lunar_month, hour_index):
    """补足十干四化会用到的左辅、右弼、文昌、文曲。"""
    if not 1 <= lunar_month <= 12 or not 0 <= hour_index <= 11:
        raise ValueError('辅星定位要求农历月为1至12、时辰索引为0至11')
    inputs = {'lunar_month': lunar_month, 'hour_index': hour_index}
    result = {}
    for star, rule in AUXILIARY_RULES['stars'].items():
        value = inputs[rule['input']]
        result[star] = (BRANCHES.index(rule['base']) +
                        rule['direction'] * (value + rule['offset'])) % 12
    return result


def transformations_for_stem(stem, star_positions, scope):
    if scope not in ('natal', 'decadal', 'minor_limit', 'yearly', 'palace'):
        raise ValueError('四化 scope 须为 natal、decadal、minor_limit、yearly 或 palace')
    if stem not in TRANSFORMATION_RULES['table']:
        raise ValueError('四化天干须为甲至癸')
    result = []
    for transformation, star in zip(TRANSFORMATION_RULES['order'],
                                    TRANSFORMATION_RULES['table'][stem]):
        if star not in star_positions:
            raise ValueError(f'四化原星缺少落宫：{stem}干{star}化{transformation}')
        index = star_positions[star]
        result.append({
            'scope': scope, '天干': stem, '四化': transformation, '原星': star,
            'palace_index': index, '宫位': index + 1, '地支': BRANCHES[index],
            'rule_version': TRANSFORMATION_RULES['version'],
            '释义边界': TRANSFORMATION_RULES['meanings'][transformation]
        })
    return result


def palace_flying_transformations(palaces, star_positions):
    name_by_index = {BRANCHES.index(palace['地支']): palace['宫名'] for palace in palaces}
    edges = []
    for palace in palaces:
        source_index = BRANCHES.index(palace['地支'])
        for item in transformations_for_stem(palace['宫干'], star_positions, 'palace'):
            target_index = item['palace_index']
            edge = {
                **item,
                'source_palace': {
                    '宫名': palace['宫名'], '宫干': palace['宫干'], '地支': palace['地支'],
                    'palace_index': source_index, '宫位': source_index + 1
                },
                'target_palace': {
                    '宫名': name_by_index[target_index], '地支': BRANCHES[target_index],
                    'palace_index': target_index, '宫位': target_index + 1
                },
                'self_transform': source_index == target_index,
                'flying_transform': source_index != target_index,
                'calculation_trace': f"{palace['宫名']}宫干{palace['宫干']}使{item['原星']}化{item['四化']}"
            }
            if item['四化'] == '忌':
                clash_index = (target_index + 6) % 12
                edge['忌冲宫'] = {
                    '宫名': name_by_index[clash_index], '地支': BRANCHES[clash_index],
                    'palace_index': clash_index, '宫位': clash_index + 1
                }
            edges.append(edge)
    return {
        'status': 'available', 'scope': 'palace',
        'rule_version': TRANSFORMATION_RULES['version'], 'edges': edges,
        'self_transformations': [edge for edge in edges if edge['self_transform']],
        'sources': TRANSFORMATION_RULES['sources']
    }


def calculate_transformations(birth_stem, star_positions, limits, palaces):
    decadal = limits['decadal']['active']
    decadal_items = (transformations_for_stem(decadal['宫干'], star_positions, 'decadal')
                     if decadal['status'] == 'available' else [])
    minor_stem = limits['minor_limit']['宫干']
    year_stem = limits['yearly']['天干']
    def layer(status, stem, items, source_layer, **extra):
        return {
            'status': status, '天干': stem, 'source_layer': source_layer,
            'rule_version': TRANSFORMATION_RULES['version'], 'items': items, **extra
        }

    palace_flying = palace_flying_transformations(palaces, star_positions)
    return {
        'status': 'available', 'rule_version': TRANSFORMATION_RULES['version'],
        'natal': layer('available', birth_stem,
                       transformations_for_stem(birth_stem, star_positions, 'natal'), 'birth_year'),
        'decadal': layer('available' if decadal_items else 'childhood',
                         decadal.get('宫干'), decadal_items, 'decadal_palace'),
        'minor_limit': layer('available', minor_stem,
                             transformations_for_stem(minor_stem, star_positions, 'minor_limit'),
                             'minor_limit_palace', field='palace_stem_transformations'),
        'yearly': layer('available', year_stem,
                        transformations_for_stem(year_stem, star_positions, 'yearly'), 'target_year'),
        'palace_flying': palace_flying,
        'sources': TRANSFORMATION_RULES['sources']
    }
