"""六煞、本命吉杂星（魁钺禄马鸾喜）定位与固定版本星曜亮度。"""
import json
from pathlib import Path

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'
ZODIAC = '子丑寅卯辰巳午未申酉戌亥'

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / 'rules' / 'malefic_stars.json').open(encoding='utf-8') as stream:
    MALEFIC_RULES = json.load(stream)
with (ROOT / 'rules' / 'brightness.json').open(encoding='utf-8') as stream:
    BRIGHTNESS_RULES = json.load(stream)
with (ROOT / 'rules' / 'limits.json').open(encoding='utf-8') as stream:
    LIMIT_RULES = json.load(stream)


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


def natal_kui_yue(year_stem):
    if year_stem not in LIMIT_RULES['kui_yue']:
        raise ValueError('魁钺定位需要有效的生年天干')
    kui, yue = LIMIT_RULES['kui_yue'][year_stem]
    return {'天魁': BRANCHES.index(kui), '天钺': BRANCHES.index(yue)}


def natal_lu_ma_luan_xi(year_stem, year_branch):
    if year_stem not in LIMIT_RULES['lucun'] or year_branch not in LIMIT_RULES['tianma']:
        raise ValueError('禄马鸾喜定位需要有效的生年干支')
    hongluan = (BRANCHES.index('卯') - ZODIAC.index(year_branch)) % 12
    return {
        '禄存': BRANCHES.index(LIMIT_RULES['lucun'][year_stem]),
        '天马': BRANCHES.index(LIMIT_RULES['tianma'][year_branch]),
        '红鸾': hongluan,
        '天喜': (hongluan + 6) % 12,
    }


def brightness(star, palace_index):
    if not 0 <= palace_index <= 11:
        raise ValueError('亮度宫位索引须为0至11')
    row = BRIGHTNESS_RULES['table'].get(star)
    return row[palace_index] if row else None


def star_record(star, palace_index):
    record = {'地支': BRANCHES[palace_index]}
    level = brightness(star, palace_index)
    if level is not None:
        record['亮度'] = level
    return record
