"""紫微基础盘：宫位坐标寅=0，时辰坐标子=0，二者不可混用。"""
import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from lunar_python import Solar
from ziwei_limits import calculate_limits
from ziwei_transformations import auxiliary_positions, calculate_transformations
from ziwei_interpretation import format_interpretation, interpret_chart
from ziwei_extended_stars import (BRIGHTNESS_RULES, MALEFIC_RULES, brightness,
                                  malefic_positions, malefic_record, star_record)

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'
HOURS = '子丑寅卯辰巳午未申酉戌亥'
STEMS = '甲乙丙丁戊己庚辛壬癸'
ELEMENTS = {2:'水二局', 3:'木三局', 4:'金四局', 5:'土五局', 6:'火六局'}
with (Path(__file__).resolve().parents[1] / 'rules' / 'major_stars.json').open(encoding='utf-8') as stream:
    RULES = json.load(stream)
STARS = list(RULES['ziwei_offsets']) + list(RULES['tianfu_offsets'])


def palace_stems(year_stem):
    start = STEMS.index(RULES['yin_stems'][year_stem])
    return [STEMS[(start + i) % 10] for i in range(12)]


def five_elements_bureau(stem, branch):
    for i in range(60):
        if STEMS[i % 10] == stem and HOURS[i % 12] == branch:
            return RULES['element_bureaus'][RULES['nayin_elements'][i // 2]]
    raise ValueError('命宫干支不是有效的六十甲子组合')


def ziwei_index(day, bureau):
    if bureau not in ELEMENTS or not 1 <= day <= 30:
        raise ValueError('局数须为二至六，农历日须为一至三十')
    borrow = (-day) % bureau
    steps = (day + borrow) // bureau - 1
    return (steps + (borrow if borrow % 2 == 0 else -borrow)) % 12


def major_stars(day, bureau):
    ziwei = ziwei_index(day, bureau)
    tianfu = (-ziwei) % 12
    return {**{s:(ziwei + n) % 12 for s,n in RULES['ziwei_offsets'].items()},
            **{s:(tianfu + n) % 12 for s,n in RULES['tianfu_offsets'].items()}}


@dataclass
class Chart:
    公历时间: str
    农历日期: str
    性别: str
    命宫: int
    身宫: int
    五行局: str
    命宫地支: str
    身宫地支: str
    主星: dict
    辅星: dict
    煞曜: dict
    十二宫: list
    limits: dict
    四化: dict
    历法: dict
    规则: dict
    计算轨迹: dict
    警告: list
    未启用: list


def build_chart(dt: datetime, gender='男', lunar=False, *, timezone_name=None,
                day_boundary='midnight', leap_month='same', as_of=None,
                age_boundary='lunar_new_year', year_boundary='lunar_new_year'):
    if lunar:
        raise ValueError('输入只接受公历时间；不支持将 datetime 当作农历日期')
    if gender not in ('男', '女'):
        raise ValueError('性别须为男或女')
    if day_boundary not in ('midnight', 'zi') or leap_month not in ('same', 'split'):
        raise ValueError('未知的换日或闰月规则')
    warnings = []
    original = dt.isoformat()
    if timezone_name:
        tz = ZoneInfo(timezone_name)
        if dt.tzinfo is None:
            possibilities = []
            for fold in (0, 1):
                candidate = dt.replace(tzinfo=tz, fold=fold)
                if candidate.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None) == dt:
                    possibilities.append(candidate)
            if not possibilities:
                raise ValueError('该本地时刻因夏令时跳时不存在')
            if len({p.utcoffset() for p in possibilities}) > 1:
                raise ValueError('该本地时刻因夏令时回拨重复，请提供带 UTC 偏移的时间')
            dt = possibilities[0]
        else:
            dt = dt.astimezone(tz)
    elif dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone(timedelta(hours=8)))
        warnings.append('输入无时区，按固定北京时间 UTC+08:00 处理；历史夏令时请指定时区。')
    hour_index = ((dt.hour + 1) // 2) % 12
    # 子初换日完整推进年月日；时辰取未推进的民用时刻。
    calendar_dt = dt + timedelta(days=1) if day_boundary == 'zi' and dt.hour == 23 else dt
    lun = Solar.fromYmdHms(calendar_dt.year, calendar_dt.month, calendar_dt.day,
                          calendar_dt.hour, calendar_dt.minute, calendar_dt.second).getLunar()
    raw_month, day = lun.getMonth(), lun.getDay()
    month = abs(raw_month)
    if raw_month < 0:
        if leap_month == 'split' and day > 15:
            month = month % 12 + 1
        warnings.append('闰月盘：已记录实际安星月；紫微仍使用原农历日，未减十五。')
    if dt.hour in (23, 0):
        warnings.append('子时边界：午夜与子初换日可能产生不同盘面，请核对所选规则。')
    ming, shen = (month - 1 - hour_index) % 12, (month - 1 + hour_index) % 12
    stems = palace_stems(lun.getYearGan())  # 正月初一换年，不用立春年干。
    bureau = five_elements_bureau(stems[ming], BRANCHES[ming])
    stars = major_stars(day, bureau)
    auxiliary = auxiliary_positions(month, hour_index)
    malefics = malefic_positions(lun.getYearGan(), lun.getYearZhi(), hour_index)
    names = RULES['palace_names']
    name_by_index = {(ming - i) % 12:name for i,name in enumerate(names)}
    palaces = []
    for i,name in enumerate(names):
        index = (ming - i) % 12
        palaces.append({'宫名':name, '宫位':index + 1, '地支':BRANCHES[index],
                        '宫干':stems[index], '主星':[s for s,pos in stars.items() if pos == index],
                        '主星亮度':{s:brightness(s, index) for s,pos in stars.items() if pos == index},
                        '辅星':[s for s,pos in auxiliary.items() if pos == index],
                        '辅星亮度':{s:brightness(s, index) for s,pos in auxiliary.items() if pos == index},
                        '煞曜':[s for s,pos in malefics.items() if pos == index],
                        '煞曜亮度':{s:brightness(s, index) for s,pos in malefics.items() if pos == index},
                        '身宫':index == shen, '对宫':name_by_index[(index + 6) % 12],
                        '三合宫':[name_by_index[(index + n) % 12] for n in (4,8)],
                        '夹宫':[name_by_index[(index + n) % 12] for n in (-1,1)]})
    # 岁运的出生历法年必须与本命盘采用同一换日口径。
    target_dt = as_of or calendar_dt
    limits = calculate_limits(calendar_dt, target_dt, gender, ming, bureau, stems,
                              age_boundary=age_boundary, year_boundary=year_boundary)
    transformations = calculate_transformations(lun.getYearGan(), {**stars, **auxiliary}, limits, palaces)
    all_transformations = (transformations['natal']['items'] + transformations['decadal']['items'] +
                           transformations['minor_limit']['items'] + transformations['yearly']['items'])
    for palace in palaces:
        index = BRANCHES.index(palace['地支'])
        palace['四化'] = [item for item in all_transformations if item['palace_index'] == index]
        palace['飞化发出'] = [edge for edge in transformations['palace_flying']['edges']
                             if edge['source_palace']['palace_index'] == index]
        palace['飞化进入'] = [edge for edge in transformations['palace_flying']['edges']
                             if edge['target_palace']['palace_index'] == index]
        palace['自化'] = [edge for edge in transformations['palace_flying']['self_transformations']
                         if edge['source_palace']['palace_index'] == index]
    return Chart(dt.isoformat(), lun.toString(), gender, ming, shen, ELEMENTS[bureau],
                 BRANCHES[ming], BRANCHES[shen], stars, auxiliary, malefics, palaces, limits, transformations,
                 {'原始输入':original, '时区':timezone_name or str(dt.tzinfo),
                  '取用公历日期':calendar_dt.date().isoformat(),
                  '农历年':lun.getYear(), '农历月':abs(raw_month), '闰月':raw_month < 0,
                  '农历日':day, '安星月':month, '安星日':day,
                  '生年干支':lun.getYearInGanZhi(), '时辰':HOURS[hour_index],
                  '时间模式':'民用时；未做太阳时修正'},
                 {'产品版本':'1.0.0', '版本':RULES['version'],
                  '岁运版本':limits['rule_version'], '四化版本':transformations['rule_version'],
                  '六煞版本':MALEFIC_RULES['version'], '亮度版本':BRIGHTNESS_RULES['version'],
                  '解读版本':'结构化解读-v1.0.0',
                  '历法库':'lunar-python ' + version('lunar-python'),
                  '本命年界':'正月初一',
                  '流年年界':'正月初一' if year_boundary == 'lunar_new_year' else '立春',
                  '日界':'午夜换日' if day_boundary == 'midnight' else '子初换日',
                  '闰月':'按本月' if leap_month == 'same' else '十五及以前按本月，十六起按下月；日数不变',
                  '宫位坐标':'寅为零，沿地支顺行；主星宫位字段为此坐标加一',
                  '来源':RULES['sources']},
                 {'时辰子起索引':hour_index, '生月宫':BRANCHES[(month - 1) % 12],
                  '寅宫起干':stems[0], '命宫干支':stems[ming] + BRANCHES[ming],
                  '五行局数':bureau, '紫微借日数':(-day) % bureau,
                  '紫微整除商':(day + (-day) % bureau) // bureau,
                  '紫微地支':BRANCHES[stars['紫微']], '天府地支':BRANCHES[stars['天府']],
                  '六煞地支':{star:BRANCHES[index] for star,index in malefics.items()}},
                 warnings, ['其他辅曜杂曜神煞','流月','流日',
                            '长生十二神','太阳时修正','节气边界提示'])


def chart_dict(dt, gender='男', *, interpret=True, question=None, **kwargs):
    result = asdict(build_chart(dt, gender, **kwargs))
    result['主星'] = {s:star_record(s, i, '主星')
                      for s,i in result['主星'].items()}
    result['辅星'] = {s:star_record(s, i, '辅星')
                      for s,i in result['辅星'].items()}
    birth_ganzhi = result['历法']['生年干支']
    hour_index = result['计算轨迹']['时辰子起索引']
    result['煞曜'] = {s:malefic_record(s, i, birth_ganzhi[0], birth_ganzhi[1], hour_index)
                      for s,i in result['煞曜'].items()}
    if interpret:
        result['解读'] = interpret_chart(result, question)
    return result


def format_text(chart):
    lines = [f"公历：{chart['公历时间']}　性别：{chart['性别']}",
             f"农历：{chart['农历日期']}　{chart['历法']['时辰']}时",
             f"命宫：{chart['命宫地支']}　身宫：{chart['身宫地支']}　{chart['五行局']}",
             f"版本：v{chart['规则']['产品版本']}；规则：{chart['规则']['版本']}；本命{chart['规则']['本命年界']}换年；"
             f"流年{chart['规则']['流年年界']}换年；{chart['规则']['日界']}；闰月{chart['规则']['闰月']}"]
    for p in chart['十二宫']:
        lines.append(f"{p['宫名']}（{p['宫干']}{p['地支']}）{'〔身宫〕' if p['身宫'] else ''}：" +
                     ('、'.join(f"{s}({p['主星亮度'][s]})" for s in p['主星']) or '无十四主星') +
                     (('；辅星：' + '、'.join(f"{s}({p['辅星亮度'][s]})" for s in p['辅星'])) if p['辅星'] else '') +
                     (('；六煞：' + '、'.join(f"{s}({p['煞曜亮度'][s]})" for s in p['煞曜'])) if p['煞曜'] else ''))
    active = chart['limits']['decadal']['active']
    decadal_text = (f"第{active['序号']}限 {active['宫干']}{active['地支']}"
                    f"（虚岁{active['虚岁范围'][0]}—{active['虚岁范围'][1]}）"
                    if active['status'] == 'available' else active['中文状态'])
    minor = chart['limits']['minor_limit']
    yearly = chart['limits']['yearly']
    lines += [f"目标：{chart['limits']['target_date']}　虚岁：{chart['limits']['nominal_age']}",
              f"大限：{decadal_text}",
              f"小限：{minor['宫干']}{minor['地支']}（本命{minor['宫名']}）",
              f"流年：{yearly['干支']}，太岁入{yearly['地支']}宫（本命{yearly['本命宫名']}）",
              '流曜：' + '、'.join(f"{s['星曜']}@{s['地支']}" for s in yearly['流曜']),
              '生年四化：' + '、'.join(f"{x['原星']}化{x['四化']}@{x['地支']}" for x in chart['四化']['natal']['items']),
              '流年四化：' + '、'.join(f"{x['原星']}化{x['四化']}@{x['地支']}" for x in chart['四化']['yearly']['items']),
              '自化：' + ('、'.join(f"{x['source_palace']['宫名']}{x['原星']}化{x['四化']}"
                                    for x in chart['四化']['palace_flying']['self_transformations']) or '无')]
    lines += ['提示：' + w for w in chart['警告']]
    lines.append('未启用：' + '、'.join(chart['未启用']))
    if chart.get('解读'):
        lines.append(format_interpretation(chart['解读']))
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='紫微基础盘（公历输入，默认 JSON）')
    parser.add_argument('datetime', nargs='?')
    parser.add_argument('--now', action='store_true')
    parser.add_argument('--gender', choices=['男','女'], default='男')
    parser.add_argument('--timezone', dest='timezone_name')
    parser.add_argument('--day-boundary', choices=['midnight','zi'], default='midnight')
    parser.add_argument('--leap-month', choices=['same','split'], default='same')
    parser.add_argument('--as-of', help='岁运目标时间；省略时使用当前时间')
    parser.add_argument('--age-boundary', choices=['lunar_new_year','lunar_birthday'],
                        default='lunar_new_year')
    parser.add_argument('--year-boundary', choices=['lunar_new_year','lichun'],
                        default='lunar_new_year')
    parser.add_argument('--question', help='需要聚焦的主题或问题')
    parser.add_argument('--no-interpret', action='store_true', help='只排盘，不生成结构化解读')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--text', action='store_true')
    output.add_argument('--json', action='store_true')
    args = parser.parse_args()
    if bool(args.datetime) == args.now:
        parser.error('请提供公历时间或 --now，二者必须且只能选择一个')
    try:
        dt = (datetime.now(timezone(timedelta(hours=8))) if args.now
              else datetime.fromisoformat(args.datetime))
        as_of = (datetime.fromisoformat(args.as_of) if args.as_of
                 else datetime.now(dt.tzinfo or timezone(timedelta(hours=8))))
        chart = chart_dict(dt, args.gender, timezone_name=args.timezone_name,
                           day_boundary=args.day_boundary, leap_month=args.leap_month,
                           as_of=as_of, age_boundary=args.age_boundary,
                           year_boundary=args.year_boundary, interpret=not args.no_interpret,
                           question=args.question)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        parser.error(str(exc))
    print(format_text(chart) if args.text else json.dumps(chart, ensure_ascii=False, indent=2))
