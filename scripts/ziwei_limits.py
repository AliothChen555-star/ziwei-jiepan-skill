"""大限、小限、流年与流曜。宫位坐标固定为寅=0，顺地支递增。"""
import json
from datetime import datetime
from pathlib import Path

from lunar_python import Solar

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'
STEMS = '甲乙丙丁戊己庚辛壬癸'
PALACE_NAMES = ['命宫', '兄弟', '夫妻', '子女', '财帛', '疾厄',
                '迁移', '仆役', '官禄', '田宅', '福德', '父母']

with (Path(__file__).resolve().parents[1] / 'rules' / 'limits.json').open(encoding='utf-8') as stream:
    LIMIT_RULES = json.load(stream)


def _lunar(dt):
    return Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second).getLunar()


def _overlay(origin_index):
    names = {(origin_index - offset) % 12: name for offset, name in enumerate(PALACE_NAMES)}
    return [{'palace_index': index, '宫位': index + 1, '地支': BRANCHES[index],
             '宫名': names[index]} for index in range(12)]


def _natal_name_map(ming_index):
    return {(ming_index - offset) % 12: name for offset, name in enumerate(PALACE_NAMES)}


def _normalize_target(birth_dt, target_dt):
    if target_dt.tzinfo is None:
        target_dt = target_dt.replace(tzinfo=birth_dt.tzinfo)
    elif birth_dt.tzinfo is not None:
        target_dt = target_dt.astimezone(birth_dt.tzinfo)
    if target_dt < birth_dt:
        raise ValueError('目标时间不得早于出生时间')
    return target_dt


def nominal_age(birth_dt, target_dt, boundary='lunar_new_year'):
    if boundary not in ('lunar_new_year', 'lunar_birthday'):
        raise ValueError('年龄边界须为 lunar_new_year 或 lunar_birthday')
    birth_lunar, target_lunar = _lunar(birth_dt), _lunar(target_dt)
    difference = target_lunar.getYear() - birth_lunar.getYear()
    if boundary == 'lunar_new_year':
        return difference + 1
    birthday = (abs(birth_lunar.getMonth()), birth_lunar.getDay())
    target_day = (abs(target_lunar.getMonth()), target_lunar.getDay())
    return difference + (1 if target_day >= birthday else 0)


def _year_ganzhi(target_dt, boundary):
    lunar = _lunar(target_dt)
    if boundary == 'lunar_new_year':
        return lunar.getYearGan(), lunar.getYearZhi()
    if boundary == 'lichun':
        return lunar.getYearGanByLiChun(), lunar.getYearZhiByLiChun()
    raise ValueError('流年边界须为 lunar_new_year 或 lichun')


def _flow_stars(stem, branch, scope):
    prefix = '流' if scope == 'yearly' else '运'
    kui, yue = LIMIT_RULES['kui_yue'][stem]
    chang, qu = LIMIT_RULES['chang_qu'][stem]
    lu = LIMIT_RULES['lucun'][stem]
    lu_index = BRANCHES.index(lu)
    locations = {
        prefix + '魁': kui, prefix + '钺': yue, prefix + '昌': chang, prefix + '曲': qu,
        prefix + '禄': lu, prefix + '羊': BRANCHES[(lu_index + 1) % 12],
        prefix + '陀': BRANCHES[(lu_index - 1) % 12], prefix + '马': LIMIT_RULES['tianma'][branch]
    }
    zodiac = '子丑寅卯辰巳午未申酉戌亥'
    hongluan = BRANCHES[(BRANCHES.index('卯') - zodiac.index(branch)) % 12]
    locations[prefix + '鸾'] = hongluan
    locations[prefix + '喜'] = BRANCHES[(BRANCHES.index(hongluan) + 6) % 12]
    if scope == 'yearly':
        locations['年解'] = LIMIT_RULES['nianjie'][branch]
    return [{'星曜': name, '地支': position, 'palace_index': BRANCHES.index(position),
             '宫位': BRANCHES.index(position) + 1, 'scope': scope}
            for name, position in locations.items()]


def calculate_limits(birth_dt, target_dt, gender, ming_index, bureau_number, palace_stems,
                     *, age_boundary='lunar_new_year', year_boundary='lunar_new_year'):
    target_dt = _normalize_target(birth_dt, target_dt)
    birth_lunar = _lunar(birth_dt)
    age = nominal_age(birth_dt, target_dt, age_boundary)
    birth_stem, birth_branch = birth_lunar.getYearGan(), birth_lunar.getYearZhi()
    direction = 1 if ((birth_stem in LIMIT_RULES['yang_stems']) == (gender == '男')) else -1
    name_by_index = _natal_name_map(ming_index)
    decades = []
    for sequence in range(12):
        index = (ming_index + direction * sequence) % 12
        start = bureau_number + 10 * sequence
        stem, branch = palace_stems[index], BRANCHES[index]
        decades.append({
            '序号': sequence + 1, 'palace_index': index, '宫位': index + 1,
            '宫名': name_by_index[index],
            '宫干': stem, '地支': branch, '虚岁范围': [start, start + 9],
            '公历年近似参考范围': [birth_lunar.getYear() + start - 1,
                                  birth_lunar.getYear() + start + 8],
            '流曜': _flow_stars(stem, branch, 'decadal')
        })
    current_decade = next((item for item in decades if item['虚岁范围'][0] <= age <= item['虚岁范围'][1]), None)
    if current_decade is None:
        active_decadal = {
            'status': 'childhood' if age < bureau_number else 'out_of_range',
            '中文状态': '童限/未入首限' if age < bureau_number else '超出十二限范围',
            '虚岁': age
        }
    else:
        active_decadal = dict(current_decade, status='available',
                              十二宫=_overlay(current_decade['palace_index']))

    minor_start = BRANCHES.index(LIMIT_RULES['minor_start'][birth_branch])
    minor_direction = 1 if gender == '男' else -1
    minor_index = (minor_start + minor_direction * (age - 1)) % 12
    minor = {
        'status': 'available', '虚岁': age, '一岁起宫': BRANCHES[minor_start],
        '方向': '顺行' if minor_direction == 1 else '逆行',
        'palace_index': minor_index, '宫位': minor_index + 1,
        '地支': BRANCHES[minor_index], '宫名': name_by_index[minor_index],
        '宫干': palace_stems[minor_index], '十二宫': _overlay(minor_index),
        '流曜': [], '说明': '小限不另起流曜；宫干四化在四化层单列。'
    }

    year_stem, year_branch = _year_ganzhi(target_dt, year_boundary)
    yearly_index = BRANCHES.index(year_branch)
    yearly = {
        'status': 'available', '干支': year_stem + year_branch, '天干': year_stem,
        '地支': year_branch, 'palace_index': yearly_index, '宫位': yearly_index + 1,
        '本命宫名': name_by_index[yearly_index],
        '十二宫': _overlay(yearly_index), '流曜': _flow_stars(year_stem, year_branch, 'yearly')
    }

    return {
        'status': 'available', 'rule_version': LIMIT_RULES['version'],
        'target_date': target_dt.isoformat(), 'age_basis': '虚岁',
        'age_boundary': age_boundary, 'year_boundary': year_boundary, 'nominal_age': age,
        'decadal': {
            'status': 'available', '方向': '顺行' if direction == 1 else '逆行',
            '首限虚岁': bureau_number, '列表': decades, 'active': active_decadal
        },
        'minor_limit': minor,
        'yearly': yearly,
        'calculation_trace': {
            '生年干支': birth_stem + birth_branch, '大限方向步长': direction,
            '小限方向步长': minor_direction, '小限一岁起宫索引': minor_start,
            '目标流年干支': year_stem + year_branch
        },
        'sources': LIMIT_RULES['sources']
    }
