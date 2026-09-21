"""六煞定位与固定版本星曜亮度。"""
import json
from pathlib import Path

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / 'rules' / 'malefic_stars.json').open(encoding='utf-8') as stream:
    MALEFIC_RULES = json.load(stream)
with (ROOT / 'rules' / 'brightness.json').open(encoding='utf-8') as stream:
    BRIGHTNESS_RULES = json.load(stream)


def malefic_positions(year_stem, year_branch, hour_index):
    if year_stem not in MALEFIC_RULES['lucun'] or year_branch not in MALEFIC_RULES['huo_ling_base']:
        raise ValueError('六煞定位需要有效的生年干支')
    if not 0 <= hour_index <= 11:
        raise ValueError('六煞定位的时辰索引须为0至11')
    lucun = BRANCHES.index(MALEFIC_RULES['lucun'][year_stem])
    huo_base, ling_base = MALEFIC_RULES['huo_ling_base'][year_branch]
    hai = BRANCHES.index(MALEFIC_RULES['kong_jie_base'])
    return {
        '擎羊': (lucun + 1) % 12,
        '陀罗': (lucun - 1) % 12,
        '火星': (BRANCHES.index(huo_base) + hour_index) % 12,
        '铃星': (BRANCHES.index(ling_base) + hour_index) % 12,
        '地空': (hai - hour_index) % 12,
        '地劫': (hai + hour_index) % 12,
    }


def brightness(star, palace_index):
    if not 0 <= palace_index <= 11:
        raise ValueError('亮度宫位索引须为0至11')
    row = BRIGHTNESS_RULES['table'].get(star)
    return row[palace_index] if row else '无等级'


def star_record(star, palace_index, category):
    return {
        '星曜': star, '类别': category, 'palace_index': palace_index,
        '宫位': palace_index + 1, '地支': BRANCHES[palace_index],
        '亮度': brightness(star, palace_index),
        'brightness_rule_version': BRIGHTNESS_RULES['version']
    }


def malefic_record(star, palace_index, year_stem, year_branch, hour_index):
    record = star_record(star, palace_index, '六煞')
    if star in {'擎羊', '陀罗'}:
        direction = '顺行一宫' if star == '擎羊' else '逆行一宫'
        trace = f"{year_stem}年禄存在{MALEFIC_RULES['lucun'][year_stem]}，{star}{direction}至{BRANCHES[palace_index]}"
    elif star in {'火星', '铃星'}:
        base = MALEFIC_RULES['huo_ling_base'][year_branch][0 if star == '火星' else 1]
        trace = f"{year_branch}年{star}子时起{base}，顺数{hour_index}宫至{BRANCHES[palace_index]}"
    else:
        direction = '逆数' if star == '地空' else '顺数'
        trace = f"{star}从亥宫起子时，{direction}{hour_index}宫至{BRANCHES[palace_index]}"
    return {
        **record,
        'input': {'生年天干': year_stem, '生年地支': year_branch,
                  '时辰索引': hour_index, '时支': '子丑寅卯辰巳午未申酉戌亥'[hour_index]},
        'calculation_trace': trace,
        'malefic_rule_version': MALEFIC_RULES['version']
    }
