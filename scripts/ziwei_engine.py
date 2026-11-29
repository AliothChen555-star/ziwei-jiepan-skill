"""紫微斗数纯排盘引擎（v1.1.0）：宫位坐标寅=0，时辰坐标子=0，二者不可混用。"""
import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from lunar_python import Solar

from ziwei_extended_stars import (brightness, malefic_positions, natal_kui_yue,
                                  natal_lu_ma_luan_xi, star_record)
from ziwei_limits import calculate_limits
from ziwei_transformations import auxiliary_positions, calculate_transformations

VERSION = '1.1.0'
BRANCHES = '寅卯辰巳午未申酉戌亥子丑'
HOURS = '子丑寅卯辰巳午未申酉戌亥'
STEMS = '甲乙丙丁戊己庚辛壬癸'
ELEMENTS = {2: '水二局', 3: '木三局', 4: '金四局', 5: '土五局', 6: '火六局'}

with (Path(__file__).resolve().parents[1] / 'rules' / 'major_stars.json').open(encoding='utf-8') as stream:
    RULES = json.load(stream)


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
    return {**{s: (ziwei + n) % 12 for s, n in RULES['ziwei_offsets'].items()},
            **{s: (tianfu + n) % 12 for s, n in RULES['tianfu_offsets'].items()}}


@dataclass
class Chart:
    版本: str
    公历时间: str
    农历日期: str
    生年干支: str
    时辰: str
    性别: str
    命宫地支: str
    身宫地支: str
    五行局: str
    历法口径: dict
    十二宫: list
    四化: dict
    岁运: dict
    警告: list


def build_chart(dt: datetime, gender='男', lunar=False, *, timezone_name=None,
                day_boundary='midnight', leap_month='same', as_of=None,
                age_boundary='lunar_new_year', year_boundary='lunar_new_year',
                include_flying=False):
    if lunar:
        raise ValueError('输入只接受公历时间；不支持将 datetime 当作农历日期')
    if gender not in ('男', '女'):
        raise ValueError('性别须为男或女')
    if day_boundary not in ('midnight', 'zi') or leap_month not in ('same', 'split'):
        raise ValueError('未知的换日或闰月规则')
    warnings = []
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
    calendar_dt = dt + timedelta(days=1) if day_boundary == 'zi' and dt.hour == 23 else dt
    lun = Solar.fromYmdHms(calendar_dt.year, calendar_dt.month, calendar_dt.day,
                           calendar_dt.hour, calendar_dt.minute, calendar_dt.second).getLunar()
    raw_month, day = lun.getMonth(), lun.getDay()
    month = abs(raw_month)
    if raw_month < 0:
        if leap_month == 'split' and day > 15:
            month = month % 12 + 1
        warnings.append('闰月盘：已按所选闰月口径确定安星月；安紫微仍使用原农历日。')
    if dt.hour in (23, 0):
        warnings.append('子时边界：午夜与子初换日可能产生不同盘面，请核对所选口径。')

    year_stem, year_branch = lun.getYearGan(), lun.getYearZhi()
    ming, shen = (month - 1 - hour_index) % 12, (month - 1 + hour_index) % 12
    stems = palace_stems(year_stem)
    bureau = five_elements_bureau(stems[ming], BRANCHES[ming])

    majors = major_stars(day, bureau)
    aux_four = auxiliary_positions(month, hour_index)
    kui_yue = natal_kui_yue(year_stem)
    six_auspicious = {**aux_four, **kui_yue}
    malefics = malefic_positions(year_stem, year_branch, hour_index)
    extras = natal_lu_ma_luan_xi(year_stem, year_branch)

    names = RULES['palace_names']
    name_by_index = {(ming - i) % 12: name for i, name in enumerate(names)}
    palaces = []
    for i, name in enumerate(names):
        idx = (ming - i) % 12
        palace = {
            '宫名': name,
            '宫干': stems[idx],
            '地支': BRANCHES[idx],
            '身宫': idx == shen,
            '主星': [f"{s}({brightness(s, idx)})" for s, pos in majors.items() if pos == idx],
            '六吉': [
                f"{s}({brightness(s, idx)})" if brightness(s, idx) else s
                for s, pos in six_auspicious.items() if pos == idx
            ],
            '六煞': [
                f"{s}({brightness(s, idx)})" if brightness(s, idx) else s
                for s, pos in malefics.items() if pos == idx
            ],
            '禄马鸾喜': [s for s, pos in extras.items() if pos == idx],
            '对宫': name_by_index[(idx + 6) % 12],
            '三合': [name_by_index[(idx + n) % 12] for n in (4, 8)],
            '夹宫': [name_by_index[(idx + n) % 12] for n in (-1, 1)],
        }
        palaces.append(palace)

    target_dt = as_of or calendar_dt
    limits = calculate_limits(
        calendar_dt, target_dt, gender, ming, bureau, stems,
        birth_lunar_month=month, birth_hour_index=hour_index,
        age_boundary=age_boundary, year_boundary=year_boundary,
    )
    transformations = calculate_transformations(
        year_stem, {**majors, **aux_four}, limits, palaces, include_flying=include_flying,
    )

    # 将四层四化与自化按宫汇总，便于直接扫描各宫
    self_by_branch = {}
    for item in transformations['自化']:
        self_by_branch.setdefault(item['地支'], []).append(f"{item['原星']}自化{item['四化']}")
    layer_tags = [('生年', '生年四化'), ('大限', '大限四化'), ('小限', '小限四化'), ('流年', '流年四化')]
    mutagen_by_branch = {}
    for tag, key in layer_tags:
        for item in transformations[key]['项']:
            mutagen_by_branch.setdefault(item['地支'], []).append(f"{tag}{item['原星']}化{item['四化']}")
    for palace in palaces:
        branch = palace['地支']
        if branch in mutagen_by_branch:
            palace['四化'] = mutagen_by_branch[branch]
        if branch in self_by_branch:
            palace['自化'] = self_by_branch[branch]

    cal_meta = {
        '时区': timezone_name or str(dt.tzinfo),
        '农历年': lun.getYear(),
        '农历月': abs(raw_month),
        '闰月': raw_month < 0,
        '农历日': day,
        '安星月': month,
        '年界': '正月初一' if year_boundary == 'lunar_new_year' else '立春',
        '日界': '午夜换日' if day_boundary == 'midnight' else '子初换日',
        '闰月口径': '按本月' if leap_month == 'same' else '十五前按本月、十六起按下月',
        '历法库': 'lunar-python ' + version('lunar-python'),
    }

    return Chart(
        版本=VERSION,
        公历时间=dt.isoformat(),
        农历日期=lun.toString(),
        生年干支=lun.getYearInGanZhi(),
        时辰=HOURS[hour_index],
        性别=gender,
        命宫地支=BRANCHES[ming],
        身宫地支=BRANCHES[shen],
        五行局=ELEMENTS[bureau],
        历法口径=cal_meta,
        十二宫=palaces,
        四化=transformations,
        岁运=limits,
        警告=warnings,
    )


def chart_dict(dt, gender='男', **kwargs):
    return asdict(build_chart(dt, gender, **kwargs))


def _fmt_mutagen_line(label, block):
    if not block.get('项'):
        return f"{label}：无（童限/未入首限）"
    items = '、'.join(
        f"{x['原星']}化{x['四化']}@{x['地支']}({x['本命宫']})"
        + (f"[冲{x['忌冲']}]" if '忌冲' in x else '')
        for x in block['项']
    )
    return f"{label}（{block['天干']}干）：{items}"


def format_text(chart):
    cal = chart['历法口径']
    lines = [
        f"公历：{chart['公历时间']}　性别：{chart['性别']}",
        f"农历：{chart['农历日期']}（{chart['生年干支']}年）　{chart['时辰']}时",
        f"命宫：{chart['命宫地支']}　身宫：{chart['身宫地支']}　{chart['五行局']}",
        f"口径：v{chart['版本']}｜流年{cal['年界']}换年｜{cal['日界']}｜闰月{cal['闰月口径']}",
        "",
        "【本命十二宫】",
    ]
    for p in chart['十二宫']:
        parts = ['、'.join(p['主星']) or '空宫（借对宫' + p['对宫'] + '）']
        if p['六吉']:
            parts.append('六吉：' + '、'.join(p['六吉']))
        if p['六煞']:
            parts.append('六煞：' + '、'.join(p['六煞']))
        if p['禄马鸾喜']:
            parts.append('禄马鸾喜：' + '、'.join(p['禄马鸾喜']))
        if p.get('自化'):
            parts.append('自化：' + '、'.join(p['自化']))
        tag = '〔身宫〕' if p['身宫'] else ''
        lines.append(f"{p['宫名']}（{p['宫干']}{p['地支']}）{tag}：{'；'.join(parts)}")

    t = chart['四化']
    su = chart['岁运']
    dec = su['大限']['当前']
    minor = su['小限']
    yearly = su['流年']

    lines += [
        "",
        "【四化】",
        _fmt_mutagen_line('生年四化', t['生年四化']),
        _fmt_mutagen_line('大限四化', t['大限四化']),
        _fmt_mutagen_line('小限四化', t['小限四化']),
        _fmt_mutagen_line('流年四化', t['流年四化']),
        '宫干自化：' + ('、'.join(f"{x['宫名']}{x['原星']}化{x['四化']}@{x['地支']}" for x in t['自化']) or '无'),
        "",
        "【岁运叠宫】",
        f"目标时间：{su['目标时间']}　虚岁：{su['虚岁']}（大限{su['大限']['方向']}）",
    ]

    if dec.get('status') == 'available':
        lines.append(
            f"大限：第{dec['序号']}限 {dec['宫干']}{dec['地支']}（本命{dec['宫名']}，"
            f"虚岁{dec['虚岁范围'][0]}—{dec['虚岁范围'][1]}，公历约{dec['公历年参考'][0]}—{dec['公历年参考'][1]}）"
        )
        lines.append('大限十二宫：' + '、'.join(f"大{k}@{v}" for k, v in dec['十二宫'].items()))
        lines.append('大限流曜：' + '、'.join(f"{k}@{v}" for k, v in dec['流曜'].items()))
    else:
        lines.append(f"大限：{dec['说明']}")

    lines.append(f"小限：{minor['宫干']}{minor['地支']}（本命{minor['本命宫']}，{minor['方向']}）")
    lines.append(f"流年：{yearly['干支']}，太岁入{yearly['地支']}宫（本命{yearly['本命宫']}）")
    lines.append('流年十二宫：' + '、'.join(f"流{k}@{v}" for k, v in yearly['十二宫'].items()))
    lines.append('流年流曜：' + '、'.join(f"{k}@{v}" for k, v in yearly['流曜'].items()))
    if '斗君' in yearly:
        lines.append(
            f"流年斗君：{yearly['斗君']}｜流月："
            + '、'.join(f"{m['农历月']}月@{m['地支']}({m['本命宫']})" for m in yearly['流月'])
        )

    if t.get('宫干飞化'):
        lines += [
            "",
            "【十二宫宫干飞化】",
            *[
                f"{e['发出宫']} → {e['原星']}化{e['四化']} → {e['落宫']}"
                + ('（自化）' if e['自化'] else '')
                + (f" [冲{e['忌冲']}]" if '忌冲' in e else '')
                for e in t['宫干飞化']
            ],
        ]

    if chart['警告']:
        lines += ["", *[f"提示：{w}" for w in chart['警告']]]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='紫微斗数纯排盘 CLI（公历输入，默认 JSON）')
    parser.add_argument('datetime', nargs='?', help='ISO 公历出生时间，如 2007-05-05T13:57:00+08:00')
    parser.add_argument('--now', action='store_true', help='以当前北京时间排盘')
    parser.add_argument('--gender', choices=['男', '女'], default='男')
    parser.add_argument('--timezone', dest='timezone_name', help='IANA 时区名，如 Asia/Shanghai')
    parser.add_argument('--day-boundary', choices=['midnight', 'zi'], default='midnight')
    parser.add_argument('--leap-month', choices=['same', 'split'], default='same')
    parser.add_argument('--as-of', help='岁运目标时间；省略时使用当前时间')
    parser.add_argument('--age-boundary', choices=['lunar_new_year', 'lunar_birthday'], default='lunar_new_year')
    parser.add_argument('--year-boundary', choices=['lunar_new_year', 'lichun'], default='lunar_new_year')
    parser.add_argument('--with-flying', action='store_true', help='附加输出全部48条十二宫宫干飞化')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--text', action='store_true', help='输出紧凑中文文本盘')
    output.add_argument('--json', action='store_true', help='输出紧凑 JSON（默认）')
    args = parser.parse_args()

    if bool(args.datetime) == args.now:
        parser.error('请提供公历时间或 --now，二者必须且只能选择一个')
    try:
        dt = (datetime.now(timezone(timedelta(hours=8))) if args.now
              else datetime.fromisoformat(args.datetime))
        as_of = (datetime.fromisoformat(args.as_of) if args.as_of
                 else datetime.now(dt.tzinfo or timezone(timedelta(hours=8))))
        chart = chart_dict(
            dt, args.gender, timezone_name=args.timezone_name,
            day_boundary=args.day_boundary, leap_month=args.leap_month,
            as_of=as_of, age_boundary=args.age_boundary,
            year_boundary=args.year_boundary, include_flying=args.with_flying,
        )
    except (ValueError, ZoneInfoNotFoundError) as exc:
        parser.error(str(exc))

    print(format_text(chart) if args.text else json.dumps(chart, ensure_ascii=False, indent=2))
    return 0
