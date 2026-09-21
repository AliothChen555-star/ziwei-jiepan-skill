import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from ziwei_engine import (BRANCHES, HOURS, STEMS, RULES, chart_dict, build_chart,
                          five_elements_bureau, palace_stems, ziwei_index,
                          major_stars, format_text)
from ziwei_transformations import (TRANSFORMATION_RULES, auxiliary_positions,
                                   palace_flying_transformations,
                                   transformations_for_stem)
from ziwei_extended_stars import (BRIGHTNESS_RULES, MALEFIC_RULES, brightness,
                                  malefic_positions)


def chart(value, **kwargs):
    return chart_dict(datetime.fromisoformat(value), **kwargs)


class ChartTests(unittest.TestCase):
    def test_five_tiger_all_stems(self):
        for year, start in zip(STEMS, '丙戊庚壬甲丙戊庚壬甲'):
            row = palace_stems(year)
            self.assertEqual(row[0], start)
            self.assertEqual(len(row), 12)
            for i, stem in enumerate(row):
                self.assertEqual(stem, STEMS[(STEMS.index(start) + i) % 10])

    def test_nayin_all_sixty_against_independent_sum_method(self):
        # 与实现的纳音表不同：干支取数法独立核验六十甲子。
        elements = {'木':3, '金':4, '水':2, '火':6, '土':5}
        for n in range(60):
            stem, branch = STEMS[n % 10], HOURS[n % 12]
            stem_value = (n % 10) // 2 + 1
            branch_value = ((n % 12) // 2) % 3 + 1
            expected = elements['木金水火土'[(stem_value + branch_value - 1) % 5]]
            self.assertEqual(five_elements_bureau(stem, branch), expected, stem + branch)

    def test_ziwei_all_150_days_against_remainder_anchors(self):
        # 独立余数起点表：每满一局数前进一宫，不重复借日算法。
        anchors = {2:'丑寅', 3:'辰丑寅', 4:'亥辰丑寅', 5:'午亥辰丑寅', 6:'酉午亥辰丑寅'}
        for bureau, first_cycle in anchors.items():
            for day in range(1, 31):
                expected = (BRANCHES.index(first_cycle[(day - 1) % bureau]) + (day - 1) // bureau) % 12
                self.assertEqual(ziwei_index(day, bureau), expected, (day, bureau))
                self.assertEqual(RULES['ziwei_table'][str(bureau)][day - 1], BRANCHES[expected])
                stars = major_stars(day, bureau)
                self.assertEqual(len(stars), 14)
                self.assertTrue(all(0 <= pos < 12 for pos in stars.values()))

    def test_published_arithmetic_examples(self):
        for day, bureau, branch in [(27,3,'戌'), (13,6,'亥'), (6,5,'未')]:
            self.assertEqual(BRANCHES[ziwei_index(day, bureau)], branch)

    def test_major_star_layout_at_yin(self):
        expected = dict(zip(
            ['紫微','天机','太阳','武曲','天同','廉贞','天府','太阴','贪狼','巨门','天相','天梁','七杀','破军'],
            '寅丑亥戌酉午寅卯辰巳午未申子'))
        self.assertEqual({s:BRANCHES[p] for s,p in major_stars(2,2).items()}, expected)

    def test_task_example_full_chart(self):
        c = chart('2007-05-05T13:57:00+08:00')
        self.assertEqual((c['命宫地支'],c['身宫地支'],c['五行局']), ('酉','亥','土五局'))
        self.assertEqual(c['计算轨迹']['命宫干支'], '己酉')
        self.assertEqual((c['历法']['农历月'],c['历法']['农历日']), (3,19))
        expected = dict(zip(
            ['紫微','天机','太阳','武曲','天同','廉贞','天府','太阴','贪狼','巨门','天相','天梁','七杀','破军'],
            '辰卯丑子亥申子丑寅卯辰巳午戌'))
        self.assertEqual({s:p['地支'] for s,p in c['主星'].items()}, expected)
        self.assertEqual(''.join(p['地支'] for p in c['十二宫']), '酉申未午巳辰卯寅丑子亥戌')
        self.assertEqual(sum(len(p['主星']) for p in c['十二宫']), 14)
        self.assertEqual(c['十二宫'][0]['对宫'], '迁移')
        self.assertEqual(set(c['十二宫'][0]['三合宫']), {'财帛','官禄'})

    def test_hour_coordinates_and_boundaries(self):
        for hour, branch in [(0,'子'),(1,'丑'),(3,'寅'),(5,'卯'),(7,'辰'),(9,'巳'),
                             (11,'午'),(13,'未'),(15,'申'),(17,'酉'),(19,'戌'),(21,'亥'),(23,'子')]:
            c = chart(f'2024-02-10T{hour:02}:00:00+08:00')
            n = HOURS.index(branch)
            self.assertEqual(c['命宫地支'], BRANCHES[-n % 12])
            self.assertEqual(c['身宫地支'], BRANCHES[n % 12])
        self.assertEqual(chart('2024-02-10T00:59:59+08:00')['历法']['时辰'], '子')
        self.assertEqual(chart('2024-02-10T22:59:59+08:00')['历法']['时辰'], '亥')

    def test_new_year_midnight_and_zi_boundary(self):
        before = chart('2024-02-09T23:30:00+08:00')
        zi = chart('2024-02-09T23:30:00+08:00', day_boundary='zi')
        after = chart('2024-02-10T00:00:00+08:00')
        self.assertEqual(before['历法']['生年干支'], '癸卯')
        self.assertEqual(zi['历法']['生年干支'], '甲辰')
        self.assertEqual(zi['历法']['农历月'], 1)
        self.assertEqual(zi['历法']['农历日'], 1)
        self.assertEqual(zi['主星'], after['主星'])
        self.assertEqual(zi['十二宫'], after['十二宫'])
        self.assertEqual(chart('2024-02-05T12:00:00+08:00')['历法']['生年干支'], '癸卯')

    def test_leap_month(self):
        for date, day in [('2023-04-05',15), ('2023-04-06',16)]:
            same = chart(date + 'T12:00:00+08:00')
            split = chart(date + 'T12:00:00+08:00', leap_month='split')
            self.assertTrue(same['历法']['闰月'])
            self.assertEqual(same['历法']['安星月'], 2)
            self.assertEqual(split['历法']['安星月'], 2 if day == 15 else 3)
            self.assertEqual(split['历法']['安星日'], day)

    def test_timezone_and_invalid_local_times(self):
        local = chart('2007-05-05T13:57:00+08:00')
        utc = chart('2007-05-05T05:57:00+00:00', timezone_name='Asia/Shanghai')
        self.assertEqual(local['十二宫'], utc['十二宫'])
        self.assertEqual(local['主星'], utc['主星'])
        self.assertEqual(local['主星'], chart('2007-05-05T13:57:00')['主星'])
        for date in ['2024-03-10T02:30:00','2024-11-03T01:30:00']:
            with self.assertRaises(ValueError):
                chart(date, timezone_name='America/New_York')

    def test_invalid_options(self):
        for kwargs in [{'gender':'未知'}, {'lunar':True}, {'leap_month':'unknown'}, {'day_boundary':'unknown'}]:
            with self.assertRaises(ValueError):
                build_chart(datetime(2007,5,5,13,57), **kwargs)

    def test_text_and_cli(self):
        c = chart('2007-05-05T13:57:00+08:00')
        text = format_text(c)
        self.assertNotIn('None', text)
        self.assertNotIn('null', text)
        self.assertIn('未启用', text)
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
        output = subprocess.check_output([sys.executable, str(ROOT / 'scripts/ziwei_cli.py'),
                                         '2007-05-05T13:57:00+08:00',
                                         '--as-of', '2007-05-05T13:57:00+08:00'], env=env)
        self.assertEqual(json.loads(output), c)

    def test_decadal_minor_and_yearly_active_layers(self):
        c = chart('2007-05-05T13:57:00+08:00',
                  as_of=datetime.fromisoformat('2026-08-01T12:00:00+08:00'))
        limits = c['limits']
        self.assertEqual(limits['nominal_age'], 20)
        self.assertEqual(limits['decadal']['方向'], '逆行')
        self.assertEqual(limits['decadal']['列表'][0]['虚岁范围'], [5, 14])
        self.assertEqual(limits['decadal']['列表'][0]['地支'], '酉')
        self.assertEqual(limits['decadal']['active']['虚岁范围'], [15, 24])
        self.assertEqual(limits['decadal']['active']['地支'], '申')
        self.assertEqual((limits['minor_limit']['地支'], limits['minor_limit']['方向']), ('申', '顺行'))
        self.assertEqual((limits['yearly']['干支'], limits['yearly']['palace_index']), ('丙午', 4))
        self.assertEqual(limits['yearly']['宫位'], 5)
        self.assertEqual(len(limits['yearly']['流曜']), 11)
        self.assertTrue(all(star['scope'] == 'yearly' for star in limits['yearly']['流曜']))

    def test_decadal_direction_all_gender_yinyang_combinations(self):
        cases = [
            ('2004-08-01T12:00:00+08:00', '男', 1),
            ('2004-08-01T12:00:00+08:00', '女', -1),
            ('2005-08-01T12:00:00+08:00', '男', -1),
            ('2005-08-01T12:00:00+08:00', '女', 1),
        ]
        for birth, gender, direction in cases:
            c = chart(birth, gender=gender)
            first, second = c['limits']['decadal']['列表'][:2]
            self.assertEqual(second['palace_index'], (first['palace_index'] + direction) % 12)

    def test_minor_limit_cycle_and_age_boundaries(self):
        birth = '2007-05-05T13:57:00+08:00'
        first = chart(birth, as_of=datetime.fromisoformat(birth))['limits']['minor_limit']
        age13 = chart(birth, as_of=datetime.fromisoformat('2019-03-01T12:00:00+08:00'))['limits']['minor_limit']
        self.assertEqual(first['虚岁'], 1)
        self.assertEqual(first['地支'], '丑')
        self.assertEqual(age13['虚岁'], 13)
        self.assertEqual(age13['地支'], first['地支'])
        before = chart('2000-06-01T12:00:00+08:00',
                       as_of=datetime.fromisoformat('2024-02-09T23:59:59+08:00'))
        after = chart('2000-06-01T12:00:00+08:00',
                      as_of=datetime.fromisoformat('2024-02-10T00:00:00+08:00'))
        self.assertEqual(after['limits']['nominal_age'], before['limits']['nominal_age'] + 1)

    def test_year_boundary_and_childhood(self):
        childhood = chart('2024-03-01T12:00:00+08:00',
                          as_of=datetime.fromisoformat('2024-03-01T12:00:00+08:00'))
        self.assertEqual(childhood['limits']['decadal']['active']['status'], 'childhood')
        lunar_year = chart('2000-01-01T12:00:00+08:00',
                           as_of=datetime.fromisoformat('2024-02-05T12:00:00+08:00'))
        lichun_year = chart('2000-01-01T12:00:00+08:00',
                            as_of=datetime.fromisoformat('2024-02-05T12:00:00+08:00'),
                            year_boundary='lichun')
        self.assertEqual(lunar_year['limits']['yearly']['干支'], '癸卯')
        self.assertEqual(lichun_year['limits']['yearly']['干支'], '甲辰')

    def test_auxiliary_stars_needed_by_transformations(self):
        c = chart('2007-05-05T13:57:00+08:00')
        self.assertEqual({star: item['地支'] for star, item in c['辅星'].items()},
                         {'左辅': '午', '右弼': '申', '文昌': '卯', '文曲': '亥'})
        self.assertEqual(auxiliary_positions(3, HOURS.index('未')),
                         {'左辅': 4, '右弼': 6, '文昌': 1, '文曲': 9})

    def test_all_ten_stem_transformation_tables_resolve(self):
        positions = {star: index % 12 for index, star in enumerate(
            sorted({star for row in TRANSFORMATION_RULES['table'].values() for star in row}))}
        for stem, expected in TRANSFORMATION_RULES['table'].items():
            items = transformations_for_stem(stem, positions, 'natal')
            self.assertEqual([item['原星'] for item in items], expected)
            self.assertEqual([item['四化'] for item in items], ['禄', '权', '科', '忌'])
            self.assertTrue(all(item['scope'] == 'natal' for item in items))

    def test_transformations_are_layered_and_located(self):
        c = chart('2007-05-05T13:57:00+08:00',
                  as_of=datetime.fromisoformat('2026-08-01T12:00:00+08:00'))
        layers = c['四化']
        self.assertEqual([x['原星'] for x in layers['natal']['items']], ['太阴', '天同', '天机', '巨门'])
        self.assertEqual([x['scope'] for x in layers['natal']['items']], ['natal'] * 4)
        for key in ('natal', 'decadal', 'minor_limit', 'yearly'):
            self.assertEqual(len(layers[key]['items']), 4)
            self.assertEqual({x['四化'] for x in layers[key]['items']}, {'禄', '权', '科', '忌'})
            self.assertTrue(all(0 <= x['palace_index'] < 12 for x in layers[key]['items']))
        palace_transformations = sum((p['四化'] for p in c['十二宫']), [])
        self.assertEqual(len(palace_transformations), 16)

    def test_transformation_boundaries_and_failures(self):
        for month in range(1, 13):
            for hour in range(12):
                positions = auxiliary_positions(month, hour)
                self.assertEqual(set(positions), {'左辅', '右弼', '文昌', '文曲'})
                self.assertTrue(all(0 <= index < 12 for index in positions.values()))
        with self.assertRaises(ValueError):
            auxiliary_positions(0, 0)
        with self.assertRaises(ValueError):
            transformations_for_stem('甲', {'廉贞': 0}, 'natal')
        with self.assertRaises(ValueError):
            transformations_for_stem('甲', {}, 'unknown')
        child = chart('2024-03-01T12:00:00+08:00',
                      as_of=datetime.fromisoformat('2024-03-01T12:00:00+08:00'))
        self.assertEqual(child['四化']['decadal']['status'], 'childhood')
        self.assertEqual(child['四化']['decadal']['items'], [])

    def test_rule_metadata_reflects_lichun_year_boundary(self):
        c = chart('2000-01-01T12:00:00+08:00',
                  as_of=datetime.fromisoformat('2024-02-05T12:00:00+08:00'),
                  year_boundary='lichun')
        self.assertEqual(c['规则']['流年年界'], '立春')
        self.assertEqual(c['四化']['yearly']['天干'], '甲')

    def test_complete_interpretation_structure_and_question_routing(self):
        c = chart('2007-05-05T13:57:00+08:00',
                  as_of=datetime.fromisoformat('2026-08-01T12:00:00+08:00'),
                  question='今年事业和财运怎样')
        reading = c['解读']
        self.assertEqual(reading['status'], 'available')
        self.assertEqual(len(reading['十二宫解读']), 12)
        self.assertEqual([x['层级'] for x in reading['岁运解读']['layers']], ['大限', '小限', '流年'])
        self.assertEqual(reading['问题聚焦']['宫位'], ['官禄', '命宫', '财帛', '迁移', '田宅', '福德'])
        self.assertTrue(reading['evidence'])
        transformation_evidence = next(item for item in reading['evidence']
                                       if item['type'] == 'transformations')
        self.assertEqual(transformation_evidence['yearly'][0]['scope'], 'yearly')
        self.assertIn('palace_index', transformation_evidence['yearly'][0])
        statuses = set(reading['格局评估'])
        self.assertEqual(statuses, {'matched', 'not_matched', 'not_evaluable'})
        self.assertTrue(all(item['summary'] for item in reading['十二宫解读']))
        for layer in reading['岁运解读']['layers']:
            self.assertEqual(layer['evidence']['target_date'], c['limits']['target_date'])
            self.assertIn('四化', layer['evidence'])
            self.assertIn('流曜', layer['evidence'])
            self.assertTrue(layer['inference'])
            self.assertTrue(layer['uncertainty'])
            self.assertTrue(layer['reality_advice'])
        self.assertTrue(all(len(item['三方四正']) == 4 for item in reading['十二宫解读']))

    def test_interpretation_empty_palaces_borrow_opposite_and_limit_boundaries(self):
        c = chart('2007-05-05T13:57:00+08:00')
        empties = [item for item in c['解读']['十二宫解读'] if not item['主星']]
        self.assertTrue(empties)
        self.assertTrue(all(item['借对宫'] for item in empties))
        child = chart('2024-03-01T12:00:00+08:00',
                      as_of=datetime.fromisoformat('2024-03-01T12:00:00+08:00'))
        decade = child['解读']['岁运解读']['layers'][0]
        self.assertEqual(decade['status'], 'childhood')
        self.assertNotIn('宫名', decade)

    def test_interpretation_can_be_disabled_and_text_is_auditable(self):
        no_reading = chart_dict(datetime.fromisoformat('2007-05-05T13:57:00+08:00'),
                                interpret=False)
        self.assertNotIn('解读', no_reading)
        c = chart('2007-05-05T13:57:00+08:00', question='感情')
        text = format_text(c)
        self.assertIn('【结构化解读】', text)
        self.assertIn('问题聚焦：夫妻、命宫、福德、迁移', text)
        self.assertIn('不替代医疗、法律、投资', text)

    def test_interpretation_pattern_evidence_and_unknown_question_fallback(self):
        c = chart('2007-05-05T13:57:00+08:00', question='我想看看近期变化')
        focus = c['解读']['问题聚焦']
        self.assertFalse(focus['matched'])
        self.assertEqual(focus['宫位'], [])
        self.assertIn('未命中预设主题', focus['说明'])
        assessed = c['解读']['格局评估']['matched'] + c['解读']['格局评估']['not_matched']
        for item in assessed:
            self.assertIsInstance(item['证据'], list)
            for evidence in item['证据']:
                self.assertIsInstance(evidence, dict)
                self.assertIn('地支', evidence)

    def test_six_malefics_sample_and_full_boundaries(self):
        positions = malefic_positions('丁', '亥', 7)
        self.assertEqual({star: BRANCHES[index] for star, index in positions.items()}, {
            '擎羊': '未', '陀罗': '巳', '火星': '辰', '铃星': '巳', '地空': '辰', '地劫': '午'
        })
        for stem, lucun_branch in MALEFIC_RULES['lucun'].items():
            row = malefic_positions(stem, '子', 0)
            lucun = BRANCHES.index(lucun_branch)
            self.assertEqual(row['擎羊'], (lucun + 1) % 12)
            self.assertEqual(row['陀罗'], (lucun - 1) % 12)
        for branch in BRANCHES:
            rows = [malefic_positions('甲', branch, hour) for hour in range(12)]
            self.assertTrue(all(0 <= index < 12 for row in rows for index in row.values()))
            for hour in range(1, 12):
                self.assertEqual(rows[hour]['火星'], (rows[hour - 1]['火星'] + 1) % 12)
                self.assertEqual(rows[hour]['铃星'], (rows[hour - 1]['铃星'] + 1) % 12)
                self.assertEqual(rows[hour]['地空'], (rows[hour - 1]['地空'] - 1) % 12)
                self.assertEqual(rows[hour]['地劫'], (rows[hour - 1]['地劫'] + 1) % 12)

    def test_brightness_table_and_chart_records(self):
        allowed = {'庙', '旺', '得', '利', '平', '不', '陷', '无等级'}
        self.assertTrue(all(len(row) == 12 for row in BRIGHTNESS_RULES['table'].values()))
        self.assertTrue(all(value in allowed for row in BRIGHTNESS_RULES['table'].values() for value in row))
        you = BRANCHES.index('酉')
        self.assertEqual((brightness('太阳', you), brightness('太阴', you), brightness('七杀', you)),
                         ('平', '旺', '旺'))
        self.assertEqual(brightness('左辅', 0), '无等级')
        c = chart('2007-05-05T13:57:00+08:00')
        self.assertTrue(all(item['亮度'] in allowed for item in c['主星'].values()))
        self.assertTrue(all(item['亮度'] in allowed for item in c['辅星'].values()))
        self.assertTrue(all(item['亮度'] in allowed for item in c['煞曜'].values()))
        self.assertTrue(all(item['calculation_trace'] for item in c['煞曜'].values()))
        self.assertTrue(all(item['input']['时支'] == '未' for item in c['煞曜'].values()))

    def test_palace_flying_edges_self_transform_and_ji_clash(self):
        c = chart('2007-05-05T13:57:00+08:00')
        flying = c['四化']['palace_flying']
        self.assertEqual(len(flying['edges']), 48)
        self.assertEqual(len([edge for edge in flying['edges'] if edge['四化'] == '忌']), 12)
        positions = {**{name: item['palace_index'] for name, item in c['主星'].items()},
                     **{name: item['palace_index'] for name, item in c['辅星'].items()}}
        for edge in flying['edges']:
            self.assertEqual(edge['target_palace']['palace_index'], positions[edge['原星']])
            self.assertEqual(edge['self_transform'],
                             edge['source_palace']['palace_index'] == edge['target_palace']['palace_index'])
            self.assertEqual('忌冲宫' in edge, edge['四化'] == '忌')
        self.assertEqual(flying['self_transformations'],
                         [edge for edge in flying['edges'] if edge['self_transform']])

    def test_extended_features_flow_into_interpretation(self):
        c = chart('2007-05-05T13:57:00+08:00',
                  as_of=datetime.fromisoformat('2026-08-01T12:00:00+08:00'))
        reading = c['解读']
        self.assertIn('六煞＋庙旺＋四化飞星', reading['scope'])
        evidence_types = {item['type'] for item in reading['evidence']}
        self.assertTrue({'malefics', 'brightness', 'palace_flying'} <= evidence_types)
        for item in reading['十二宫解读']:
            self.assertTrue({'煞曜', '亮度', '飞化发出', '飞化进入', '自化'} <= item.keys())
        not_evaluable = {item['格局'] for item in reading['格局评估']['not_evaluable']}
        self.assertFalse({'极向离明', '日月并明', '日月反背', '羊陀夹命', '火铃夹命', '空劫夹命'} & not_evaluable)


if __name__ == '__main__':
    unittest.main()
