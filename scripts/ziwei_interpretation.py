"""把已计算盘面转为可追溯的结构化格局与岁运解读。"""
import json
from pathlib import Path

BRANCHES = '寅卯辰巳午未申酉戌亥子丑'

with (Path(__file__).resolve().parents[1] / 'rules' / 'interpretation.json').open(encoding='utf-8') as stream:
    INTERPRETATION_RULES = json.load(stream)


def _palace_by_name(chart, name):
    return next(p for p in chart['十二宫'] if p['宫名'] == name)


def _palace_by_index(chart, index):
    return next(p for p in chart['十二宫'] if BRANCHES.index(p['地支']) == index)


def _ming_indices(chart):
    ming = chart['命宫']
    return {ming, (ming + 4) % 12, (ming + 8) % 12, (ming + 6) % 12}


def _stars_at_indices(chart, indices, include_aux=True):
    stars = set()
    for index in indices:
        palace = _palace_by_index(chart, index)
        stars.update(palace['主星'])
        if include_aux:
            stars.update(palace['辅星'])
    return stars


def _evidence(kind, text, **fields):
    return {'type': kind, 'text': text, **fields}


def _assess_patterns(chart):
    ming_indices = _ming_indices(chart)
    ming_stars = _stars_at_indices(chart, ming_indices)
    natal_trans = chart['四化']['natal']['items']
    natal_transformations = {item['四化'] for item in natal_trans
                             if item['palace_index'] in ming_indices}
    ming = chart['命宫']
    shen = chart['身宫']
    aux_positions = {name: BRANCHES.index(item['地支']) for name, item in chart['辅星'].items()}
    main_positions = {name: BRANCHES.index(item['地支']) for name, item in chart['主星'].items()}
    malefic_positions = {name: BRANCHES.index(item['地支']) for name, item in chart['煞曜'].items()}
    all_positions = {**main_positions, **aux_positions, **malefic_positions}
    malefics_in_ming = {star for star, index in malefic_positions.items() if index in ming_indices}

    def located(stars):
        return [{'星曜': star, '地支': BRANCHES[all_positions[star]],
                 '宫名': _palace_by_index(chart, all_positions[star])['宫名']}
                for star in stars if star in all_positions]
    matched, not_matched = [], []
    for rule in INTERPRETATION_RULES['patterns']:
        required = set(rule['required'])
        kind = rule['kind']
        ok = False
        evidence = []
        if kind == 'sanfang_stars':
            ok = required <= ming_stars
            evidence = located(sorted(required & ming_stars))
        elif kind == 'sanfang_transformations':
            ok = required <= natal_transformations
            evidence = [{'四化': item['四化'], '原星': item['原星'], '地支': item['地支'],
                         '宫名': _palace_by_index(chart, item['palace_index'])['宫名']}
                        for item in natal_trans if item['四化'] in required and item['palace_index'] in ming_indices]
        elif kind == 'flank_ming':
            ok = {aux_positions.get('左辅'), aux_positions.get('右弼')} == {(ming - 1) % 12, (ming + 1) % 12}
            evidence = located(['左辅', '右弼'])
        elif kind == 'assist_ziwei':
            ziwei_at_ming = main_positions.get('紫微') == ming
            assist = {'左辅', '右弼'} <= ming_stars or (
                {aux_positions.get('左辅'), aux_positions.get('右弼')} == {(ming - 1) % 12, (ming + 1) % 12})
            ok = ziwei_at_ming and assist
            evidence = located(['紫微', '左辅', '右弼']) if ziwei_at_ming else located(['左辅', '右弼'])
        elif kind == 'same_palace_aux':
            positions = {aux_positions.get(star) for star in required}
            same = len(positions) == 1 and None not in positions
            target_index = next(iter(positions)) if same else None
            targets = rule.get('targets', [])
            target_ok = (target_index in (ming, shen) or
                         ('三方四正' in targets and target_index in ming_indices))
            ok = same and target_ok
            evidence = located(sorted(required)) if ok else []
        elif kind == 'same_palace_main':
            positions = {main_positions.get(star) for star in required}
            same = len(positions) == 1 and None not in positions
            target_index = next(iter(positions)) if same else None
            ok = same and target_index in ming_indices
            evidence = located(sorted(required)) if ok else []
        elif kind == 'ziwei_wu_no_malefics':
            natal_ji_in_ming = any(item['四化'] == '忌' and item['palace_index'] in ming_indices
                                   for item in natal_trans)
            ok = main_positions.get('紫微') == ming and BRANCHES[ming] == '午' and not malefics_in_ming and not natal_ji_in_ming
            evidence = located(['紫微'])
            if malefics_in_ming:
                evidence += located(sorted(malefics_in_ming))
        elif kind in {'sun_moon_bright', 'sun_moon_dim'}:
            both_in_axis = {main_positions.get('太阳'), main_positions.get('太阴')} <= ming_indices
            levels = {star: chart['主星'][star]['亮度'] for star in ('太阳', '太阴')}
            allowed = {'庙', '旺'} if kind == 'sun_moon_bright' else {'不', '陷'}
            ok = both_in_axis and all(level in allowed for level in levels.values())
            evidence = [{**item, '亮度': levels[item['星曜']]} for item in located(['太阳', '太阴'])]
        elif kind == 'flank_malefics':
            pair_positions = {malefic_positions.get(star) for star in required}
            ok = pair_positions == {(ming - 1) % 12, (ming + 1) % 12}
            evidence = located(sorted(required)) if ok else []
        item = {'格局': rule['name'], 'status': 'matched' if ok else 'not_matched',
                '说明': rule['meaning'], '证据': evidence}
        (matched if ok else not_matched).append(item)
    not_evaluable = [{'格局': name, 'status': 'not_evaluable', '原因': reason}
                     for name, reason in INTERPRETATION_RULES['not_evaluable_patterns'].items()]
    return {'matched': matched, 'not_matched': not_matched, 'not_evaluable': not_evaluable}


def _palace_reading(chart, palace):
    main = palace['主星']
    borrowed = False
    source = palace
    if not main:
        source = _palace_by_name(chart, palace['对宫'])
        main = source['主星']
        borrowed = True
    traits = []
    for star in main + palace['辅星'] + palace['煞曜']:
        traits.extend(INTERPRETATION_RULES['star_traits'].get(star, []))
    traits = list(dict.fromkeys(traits))
    natal_trans = [item for item in chart['四化']['natal']['items']
                   if item['地支'] == palace['地支']]
    evidence = [f"{star}@{source['地支']}" for star in main]
    evidence += [f"{star}@{palace['地支']}" for star in palace['辅星']]
    evidence += [f"{star}@{palace['地支']}" for star in palace['煞曜']]
    evidence += [f"{item['原星']}化{item['四化']}" for item in natal_trans]
    base = INTERPRETATION_RULES['palace_topics'][palace['宫名']]
    index = BRANCHES.index(palace['地支'])
    related_indices = [index, (index + 4) % 12, (index + 8) % 12, (index + 6) % 12]
    related = [{'关系': relation, '宫名': _palace_by_index(chart, related_index)['宫名'],
                '地支': BRANCHES[related_index],
                '主星': _palace_by_index(chart, related_index)['主星']}
               for relation, related_index in zip(['本宫', '三合', '三合', '对宫'], related_indices)]
    if traits:
        summary = f"{base}较容易通过{'、'.join(traits[:5])}来呈现。"
    else:
        summary = f"{base}需结合对宫和三方四正观察。"
    if borrowed:
        summary = f"本宫无十四主星，借对宫{source['宫名']}的{'、'.join(main) or '结构'}定调；" + summary
    if natal_trans:
        summary += ' 本宫生年四化为' + '、'.join(f"{x['原星']}化{x['四化']}" for x in natal_trans) + '。'
    if palace['煞曜']:
        summary += ' 六煞见' + '、'.join(palace['煞曜']) + '，提示相应主题更需要处理阻力、波动或边界。'
    if palace['自化']:
        summary += ' 宫干自化为' + '、'.join(f"{x['原星']}化{x['四化']}" for x in palace['自化']) + '。'
    return {
        '宫名': palace['宫名'], '地支': palace['地支'], '主题': base,
        '主星': palace['主星'], '借对宫': source['宫名'] if borrowed else None,
        '辅星': palace['辅星'], '煞曜': palace['煞曜'],
        '亮度': {**palace['主星亮度'], **palace['辅星亮度'], **palace['煞曜亮度']},
        '生年四化': natal_trans, '飞化发出': palace['飞化发出'],
        '飞化进入': palace['飞化进入'], '自化': palace['自化'],
        '三方四正': related, 'summary': summary, 'evidence': evidence,
        'inference': summary,
        'uncertainty': '庙旺、六煞和飞化是盘面结构证据；未纳入的其他星曜与现实环境仍可能改变表现。',
        'reality_advice': f"围绕{base}记录实际事件与选择，再核对盘面倾向是否成立。"
    }


def _layer_summary(name, layer, chart, transformations, target_date):
    if layer.get('status') != 'available':
        return {'层级': name, 'status': layer.get('status'),
                'summary': layer.get('中文状态', f'{name}不可用'), 'evidence': []}
    index = layer['palace_index']
    palace = _palace_by_index(chart, index)
    trigger = layer.get('干支') or ((layer.get('宫干') or '') + layer.get('地支', ''))
    flow_stars = layer.get('流曜', [])
    natal_malefics = palace.get('煞曜', [])
    evidence = {
        'target_date': target_date, '触发干支': trigger,
        '落宫': {'palace_index': index, '宫位': index + 1, '地支': layer['地支'], '本命宫名': palace['宫名']},
        '四化': transformations.get('items', []), '流曜': flow_stars,
        '本命六煞背景': natal_malefics,
        'scope': transformations.get('items', [{}])[0].get('scope') if transformations.get('items') else name
    }
    return {
        '层级': name, 'status': 'available', '宫名': palace['宫名'], '地支': layer['地支'],
        'summary': f"{name}落在本命{palace['宫名']}，本阶段优先观察{INTERPRETATION_RULES['palace_topics'][palace['宫名']]}。",
        'evidence': evidence,
        'inference': (f"{name}把注意力集中到{palace['宫名']}主题。" +
                      (f" 本命六煞见{'、'.join(natal_malefics)}，需同步管理阻力、波动与损耗。"
                       if natal_malefics else '')),
        'uncertainty': '单一岁运层不能独立推出具体事件，需与本命结构及现实条件交叉核对。',
        'reality_advice': f"优先复盘与{INTERPRETATION_RULES['palace_topics'][palace['宫名']]}有关的计划、资源和边界。"
    }


def _question_focus(question):
    if not question:
        return []
    focused = []
    for keyword, palaces in INTERPRETATION_RULES['question_routes'].items():
        if keyword in question:
            focused.extend(palaces)
    return list(dict.fromkeys(focused))


def interpret_chart(chart, question=None):
    palace_readings = [_palace_reading(chart, palace) for palace in chart['十二宫']]
    limits = chart['limits']
    decadal = limits['decadal']['active']
    minor = limits['minor_limit']
    yearly = limits['yearly']
    target_date = limits['target_date']
    layers = [_layer_summary('大限', decadal, chart, chart['四化']['decadal'], target_date),
              _layer_summary('小限', minor, chart, chart['四化']['minor_limit'], target_date),
              _layer_summary('流年', yearly, chart, chart['四化']['yearly'], target_date)]
    active_indices = {name: layer.get('palace_index') for name, layer in
                      [('大限', decadal), ('小限', minor), ('流年', yearly)]
                      if layer.get('status') == 'available'}
    overlaps = []
    names = list(active_indices)
    for left_index, left in enumerate(names):
        for right in names[left_index + 1:]:
            if active_indices[left] == active_indices[right]:
                overlaps.append(f"{left}与{right}同落{BRANCHES[active_indices[left]]}宫")
    focus = _question_focus(question)
    focused_readings = [item for item in palace_readings if item['宫名'] in focus]
    evidence = [
        _evidence('natal', f"命宫{chart['命宫地支']}，身宫{chart['身宫地支']}，{chart['五行局']}"),
        _evidence('limits', f"目标虚岁{limits['nominal_age']}，流年{yearly['干支']}",
                  target_date=limits['target_date']),
        _evidence('transformations', '四化各层独立',
                  natal=chart['四化']['natal']['items'],
                  decadal=chart['四化']['decadal']['items'],
                  minor_limit=chart['四化']['minor_limit']['items'],
                  yearly=chart['四化']['yearly']['items']),
        _evidence('flow_stars', '流曜按层独立',
                  decadal=decadal.get('流曜', []), yearly=yearly.get('流曜', [])),
        _evidence('malefics', '羊陀火铃空劫六煞', items=chart['煞曜']),
        _evidence('brightness', '星曜庙旺亮度',
                  main=chart['主星'], auxiliary=chart['辅星'], malefics=chart['煞曜']),
        _evidence('palace_flying', '十二宫宫干四化飞星',
                  edges=chart['四化']['palace_flying']['edges'],
                  self_transformations=chart['四化']['palace_flying']['self_transformations'])
    ]
    return {
        'status': 'available', 'version': INTERPRETATION_RULES['version'],
        'question': question, 'scope': '十四主星＋辅弼昌曲＋六煞＋庙旺＋四化飞星＋大限小限流年',
        '命身主轴': {
            'summary': next(item['summary'] for item in palace_readings if item['宫名'] == '命宫'),
            '命宫': chart['命宫地支'], '身宫': chart['身宫地支'], '五行局': chart['五行局']
        },
        '格局评估': _assess_patterns(chart),
        '十二宫解读': palace_readings,
        '岁运解读': {
            'target_date': limits['target_date'], '虚岁': limits['nominal_age'],
            'layers': layers, '层叠重合': overlaps,
            '四化': {
                key: chart['四化'][key]['items'] for key in ('decadal', 'minor_limit', 'yearly')
            },
            '说明': '大限为十年背景、流年为年度触发、小限为个人年度辅助；同宫只代表主题叠加，不单独推出事件。'
        },
        '问题聚焦': {
            'matched': bool(focus), '宫位': focus, '解读': focused_readings,
            '说明': ('已按问题关键词聚焦相关宫位，同时保留全盘解读。' if focus else
                    ('未命中预设主题，保留全盘解读；可使用事业、财运、感情、健康、学业、家庭或合作等关键词。'
                     if question else '未提供问题，保留全盘解读。'))
        },
        'evidence': evidence,
        'limitations': [
            '煞曜范围为羊陀火铃空劫六煞；其他辅曜、杂曜和神煞未参与格局结论。',
            '格局名称是结构标签，不代表必然吉凶或确定事件。',
            INTERPRETATION_RULES['disclaimer']
        ],
        'sources': INTERPRETATION_RULES['sources']
    }


def format_interpretation(reading):
    lines = ['【结构化解读】', reading['命身主轴']['summary']]
    matched = reading['格局评估']['matched']
    lines.append('格局：' + ('；'.join(f"{x['格局']}（{x['说明']}）" for x in matched) if matched else '未检出当前规则可确认的命宫格局'))
    for layer in reading['岁运解读']['layers']:
        lines.append(layer['summary'])
    if reading['岁运解读']['层叠重合']:
        lines.append('层叠：' + '；'.join(reading['岁运解读']['层叠重合']))
    if reading['问题聚焦']['宫位']:
        lines.append('问题聚焦：' + '、'.join(reading['问题聚焦']['宫位']))
    lines.append('限制：' + reading['limitations'][-1])
    return '\n'.join(lines)
