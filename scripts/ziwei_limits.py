"""大限、小限、流年、流曜与流年斗君流月。宫位坐标固定为寅=0，顺地支递增。"""
import json
from pathlib import Path

from lunar_python import Solar

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'
ZODIAC = '子丑寅卯辰巳午未申酉戌亥'
PALACE_NAMES = ['命宫', '兄弟', '夫妻', '子女', '财帛', '疾厄',
                '迁移', '仆役', '官禄', '田宅', '福德', '父母']

with (Path(__file__).resolve().parents[1] / 'rules' / 'limits.json').open(encoding='utf-8') as stream:
    LIMIT_RULES = json.load(stream)


def _lunar(dt):
    return Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second).getLunar()


def _overlay_map(origin_index):
    """返回 {宫名: 地支} 的紧凑叠宫映射。"""
    return {name: BRANCHES[(origin_index - offset) % 12] for offset, name in enumerate(PALACE_NAMES)}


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
    hongluan = BRANCHES[(BRANCHES.index('卯') - ZODIAC.index(branch)) % 12]
    locations[prefix + '鸾'] = hongluan
    locations[prefix + '喜'] = BRANCHES[(BRANCHES.index(hongluan) + 6) % 12]
    if scope == 'yearly':
        locations['年解'] = LIMIT_RULES['nianjie'][branch]
    return locations


def yearly_months(yearly_index, birth_lunar_month, birth_hour_index, name_by_index):
    """以流年太岁宫逆数生月、顺数生时定斗君（正月），顺排十二流月。"""
    doujun_index = (yearly_index - (birth_lunar_month - 1) + birth_hour_index) % 12
    months = []
    for month in range(1, 13):
        idx = (doujun_index + month - 1) % 12
        months.append({'农历月': month, '地支': BRANCHES[idx], '本命宫': name_by_index[idx]})
    return BRANCHES[doujun_index], months


def calculate_limits(birth_dt, target_dt, gender, ming_index, bureau_number, palace_stems,
                     *, birth_lunar_month=None, birth_hour_index=None,
                     age_boundary='lunar_new_year', year_boundary='lunar_new_year'):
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
        decades.append({
            '序号': sequence + 1,
            '宫名': name_by_index[index],
            '宫干': palace_stems[index],
            '地支': BRANCHES[index],
            '虚岁范围': [start, start + 9],
            '公历年参考': [birth_lunar.getYear() + start - 1, birth_lunar.getYear() + start + 8],
        })

    current_decade = next((item for item in decades if item['虚岁范围'][0] <= age <= item['虚岁范围'][1]), None)
    if current_decade is None:
        active_decadal = {
            'status': 'childhood' if age < bureau_number else 'out_of_range',
            '说明': '童限/未入首限' if age < bureau_number else '超出十二限范围',
            '虚岁': age,
        }
    else:
        idx = BRANCHES.index(current_decade['地支'])
        active_decadal = {
            **current_decade,
            'status': 'available',
            '十二宫': _overlay_map(idx),
            '流曜': _flow_stars(current_decade['宫干'], current_decade['地支'], 'decadal'),
        }

    minor_start = BRANCHES.index(LIMIT_RULES['minor_start'][birth_branch])
    minor_direction = 1 if gender == '男' else -1
    minor_index = (minor_start + minor_direction * (age - 1)) % 12
    minor = {
        '虚岁': age,
        '方向': '顺行' if minor_direction == 1 else '逆行',
        '宫干': palace_stems[minor_index],
        '地支': BRANCHES[minor_index],
        '本命宫': name_by_index[minor_index],
    }

    year_stem, year_branch = _year_ganzhi(target_dt, year_boundary)
    yearly_index = BRANCHES.index(year_branch)
    yearly = {
        '干支': year_stem + year_branch,
        '天干': year_stem,
        '地支': year_branch,
        '本命宫': name_by_index[yearly_index],
        '十二宫': _overlay_map(yearly_index),
        '流曜': _flow_stars(year_stem, year_branch, 'yearly'),
    }
    if birth_lunar_month is not None and birth_hour_index is not None:
        doujun, months = yearly_months(yearly_index, birth_lunar_month, birth_hour_index, name_by_index)
        yearly['斗君'] = doujun
        yearly['流月'] = months

    return {
        '目标时间': target_dt.isoformat(),
        '虚岁': age,
        '大限': {
            '方向': '顺行' if direction == 1 else '逆行',
            '当前': active_decadal,
            '全部': decades,
        },
        '小限': minor,
        '流年': yearly,
    }
