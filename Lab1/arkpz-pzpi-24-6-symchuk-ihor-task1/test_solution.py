"""Модульні тести перевірки та рендерингу документа Vision & Scope."""

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from document_variant14 import DOCUMENT
from main import (
    Issue,
    QualityReport,
    VisionScopeValidator,
    collect_metrics,
    load_document,
    main as cli_main,
    render_markdown,
    render_table,
)


class ValidatorBase(unittest.TestCase):
    def setUp(self):
        self.document = copy.deepcopy(DOCUMENT)
        self.validator = VisionScopeValidator(self.document)
        self.errors, self.warnings = self.validator.validate()

    def codes(self):
        return {issue.code for issue in self.errors}

    def revalidate(self):
        self.validator = VisionScopeValidator(self.document)
        self.errors, self.warnings = self.validator.validate()
        return self.codes()

    def assert_code(self, code):
        self.revalidate()
        self.assertIn(code, self.codes())


class TestDocumentIntegrity(ValidatorBase):
    def test_document_is_valid(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(self.warnings, [])
        self.assertEqual(self.validator.quality().score, 100.0)

    def test_structure_detects_missing_section(self):
        del self.document['business_requirements']
        self.assert_code('E101')
        self.assertIn('E101', {issue.code for issue in self.errors})

    def test_structure_detects_missing_subsection(self):
        del self.document['vision']['stakeholders']
        self.assert_code('E102')

    def test_structure_detects_empty_subsection(self):
        self.document['scope']['limitations'] = []
        self.assert_code('E104')

    def test_nested_type_is_rejected(self):
        self.document['context'] = 'текст'
        self.assert_code('E102')


class TestBusinessRequirements(ValidatorBase):
    def test_objective_count_lower_bound(self):
        self.document['business_requirements']['objectives'] = \
            self.document['business_requirements']['objectives'][:2]
        self.assert_code('E110')

    def test_objective_count_upper_bound(self):
        extra = copy.deepcopy(self.document['business_requirements']['objectives'][0])
        extra['id'] = 'BO-9'
        self.document['business_requirements']['objectives'].append(extra)
        self.document['business_requirements']['objectives'].append(copy.deepcopy(extra))
        self.assert_code('E110')

    def test_duplicate_objective_identifier(self):
        self.document['business_requirements']['objectives'][1]['id'] = 'BO-1'
        self.assert_code('E111')

    def test_invalid_identifier_pattern(self):
        self.document['business_requirements']['objectives'][0]['id'] = 'BO-01'
        self.assert_code('E112')

    def test_target_must_be_numeric(self):
        self.document['business_requirements']['objectives'][0]['target'] = 'суттєво швидше'
        self.assert_code('E120')

    def test_baseline_must_be_numeric(self):
        self.document['business_requirements']['objectives'][2]['baseline'] = 'невідомо'
        self.assert_code('E121')

    def test_deadline_format(self):
        self.document['business_requirements']['objectives'][0]['deadline'] = '2027'
        self.assert_code('E113')

    def test_criterion_references_unknown_objective(self):
        self.document['business_requirements']['success_criteria'][0]['objective'] = 'BO-99'
        self.assert_code('E130')

    def test_objective_without_criterion(self):
        self.document['business_requirements']['success_criteria'].pop()
        self.assert_code('E131')

    def test_criterion_count_lower_bound(self):
        self.document['business_requirements']['success_criteria'] = \
            self.document['business_requirements']['success_criteria'][:3]
        self.assert_code('E132')

    def test_business_risk_scale(self):
        self.document['business_requirements']['risks'][0]['probability'] = 9
        self.assert_code('E160')

    def test_business_risk_requires_response(self):
        self.document['business_requirements']['risks'][1]['response'] = ''
        self.assert_code('E103')

    def test_business_risk_count(self):
        self.document['business_requirements']['risks'] = \
            self.document['business_requirements']['risks'][:2]
        self.assert_code('E162')


class TestVisionAndFeatures(ValidatorBase):
    def test_feature_count_upper_bound(self):
        template = copy.deepcopy(self.document['vision']['features'][0])
        for index in range(3):
            clone = copy.deepcopy(template)
            clone['id'] = 'MF-' + str(20 + index)
            self.document['vision']['features'].append(clone)
        self.assert_code('E140')

    def test_feature_count_lower_bound(self):
        self.document['vision']['features'] = self.document['vision']['features'][:5]
        self.assert_code('E140')

    def test_invalid_moscow_priority(self):
        self.document['vision']['features'][0]['priority'] = 'Critical'
        self.assert_code('E141')

    def test_invalid_release_number(self):
        self.document['vision']['features'][0]['release'] = 5
        self.assert_code('E143')

    def test_stakeholder_scales(self):
        self.document['vision']['stakeholders'][0]['influence'] = 0
        self.assert_code('E170')

    def test_duplicate_stakeholder_role(self):
        self.document['vision']['stakeholders'][1]['role'] = \
            self.document['vision']['stakeholders'][0]['role']
        self.assert_code('E172')

    def test_stakeholder_count(self):
        self.document['vision']['stakeholders'] = self.document['vision']['stakeholders'][:3]
        self.assert_code('E171')

    def test_unknown_scenario_actor(self):
        self.document['vision']['scenarios'][0]['actor'] = 'UP-99'
        self.assert_code('E180')

    def test_scenario_requires_two_steps(self):
        self.document['vision']['scenarios'][0]['flow'] = ['Єдиний крок']
        self.assert_code('E181')

    def test_scenario_count(self):
        self.document['vision']['scenarios'] = self.document['vision']['scenarios'][:2]
        self.assert_code('E182')

    def test_user_profile_count(self):
        self.document['vision']['user_profiles'] = self.document['vision']['user_profiles'][:1]
        self.assert_code('E173')


class TestScope(ValidatorBase):
    def test_release_one_mismatch(self):
        self.document['scope']['release_1'][0]['feature'] = 'MF-9'
        self.assert_code('E150')

    def test_feature_of_release_one_missing_in_table(self):
        self.document['scope']['release_1'].pop()
        self.assert_code('E150')

    def test_later_release_mismatch(self):
        self.document['scope']['later_releases'][0]['release'] = 3
        self.assert_code('E151')

    def test_feature_priority_must_match_registry(self):
        self.document['scope']['release_1'][0]['priority'] = 'Could'
        self.assert_code('E145')

    def test_out_of_scope_conflict(self):
        self.document['scope']['out_of_scope'].append({
            'item': 'Панель добового профілю',
            'feature': 'MF-4',
            'reason': 'Виключено через бюджетні обмеження замовника',
        })
        self.assert_code('E153')

    def test_wont_feature_must_be_excluded(self):
        self.document['scope']['out_of_scope'] = [
            item for item in self.document['scope']['out_of_scope']
            if item.get('feature') != 'MF-13'
        ]
        self.assert_code('E154')

    def test_out_of_scope_minimum(self):
        self.document['scope']['out_of_scope'] = self.document['scope']['out_of_scope'][:1]
        self.assert_code('E152')

    def test_priorities_mechanism_required(self):
        self.document['scope']['priorities']['mechanism'] = ''
        self.assert_code('E155')


class TestContextAndHygiene(ValidatorBase):
    def test_success_metric_unknown_criterion(self):
        self.document['context']['success_metrics'][0]['criterion'] = 'SC-77'
        self.assert_code('E184')

    def test_project_risk_count(self):
        self.document['context']['project_risks'] = self.document['context']['project_risks'][:2]
        self.assert_code('E185')

    def test_stakeholder_matrix_incomplete(self):
        self.document['context']['stakeholder_matrix'] = \
            self.document['context']['stakeholder_matrix'][:3]
        self.assert_code('E186')

    def test_glossary_duplicate(self):
        clone = copy.deepcopy(self.document['context']['glossary'][0])
        self.document['context']['glossary'].append(clone)
        self.assert_code('E191')

    def test_glossary_minimum(self):
        self.document['context']['glossary'] = self.document['context']['glossary'][:4]
        self.assert_code('E190')

    def test_traceability_missing_objective(self):
        self.document['context']['traceability'].pop()
        self.assert_code('E193')

    def test_traceability_unknown_feature(self):
        self.document['context']['traceability'][0]['features'] = 'MF-1, MF-99'
        self.assert_code('E192')

    def test_traceability_criterion_mismatch(self):
        self.document['context']['traceability'][0]['criterion'] = 'SC-2'
        self.assert_code('E192')

    def test_long_dash_is_rejected(self):
        self.document['business_requirements']['background'] += ' ' + chr(8212) + ' приклад'
        self.assert_code('E200')

    def test_middle_dash_is_rejected(self):
        self.document['scope']['limitations'][0] += ' ' + chr(8211) + ' уточнення'
        self.assert_code('E200')

    def test_double_space_warning(self):
        self.document['scope']['limitations'][1] += '  зайвий пробіл'
        self.revalidate()
        self.assertIn('W201', {issue.code for issue in self.warnings})


class TestMetricsAndQuality(ValidatorBase):
    def test_metrics_counts(self):
        metrics = collect_metrics(self.document)
        self.assertEqual(metrics['objectives'], 5)
        self.assertEqual(metrics['success_criteria'], 5)
        self.assertEqual(metrics['features'], 13)
        self.assertEqual(metrics['must_features'], 6)
        self.assertEqual(metrics['release_one'], 8)
        self.assertEqual(metrics['later_features'], 4)
        self.assertEqual(metrics['out_of_scope'], 3)
        self.assertEqual(metrics['traceability'], 100.0)

    def test_risk_exposure(self):
        metrics = collect_metrics(self.document)
        self.assertEqual(metrics['max_exposure'], 16)
        self.assertEqual(metrics['risk_count'], 8)
        self.assertAlmostEqual(metrics['avg_exposure'], 10.62, places=2)

    def test_exposure_formula(self):
        self.assertEqual(VisionScopeValidator.exposure({'probability': 4, 'impact': 5}), 20)
        self.assertEqual(VisionScopeValidator.exposure({'probability': 0, 'impact': 5}), 0)
        self.assertEqual(VisionScopeValidator.exposure({}), 0)

    def test_quality_drops_after_error(self):
        baseline = VisionScopeValidator(copy.deepcopy(DOCUMENT))
        baseline.validate()
        self.document['business_requirements']['objectives'][0]['target'] = 'швидко'
        self.revalidate()
        self.assertLess(self.validator.quality().score, baseline.quality().score)

    def test_quality_components_sum(self):
        report = self.validator.quality()
        self.assertAlmostEqual(sum(report.components.values()), 100.0, places=1)
        self.assertEqual(report.grade, 'відмінно')

    def test_quality_report_type(self):
        self.assertIsInstance(self.validator.quality(), QualityReport)

    def test_issue_row_format(self):
        issue = Issue('ERROR', 'E100', 'meta', 'Тестове зауваження')
        self.assertEqual(issue.as_row(), 'ERROR | E100 | meta | Тестове зауваження')


class TestRendering(ValidatorBase):
    def test_render_contains_all_sections(self):
        text = render_markdown(self.document)
        for heading in ('## 1. Business Requirements', '## 2. Vision of the Solution',
                        '## 3. Scope and Limitations', '## 4. Business Context'):
            self.assertIn(heading, text)

    def test_render_has_no_banned_dashes(self):
        text = render_markdown(self.document)
        self.assertNotIn(chr(8212), text)
        self.assertNotIn(chr(8211), text)

    def test_render_contains_identifiers(self):
        text = render_markdown(self.document)
        for identifier in ('BO-1', 'SC-5', 'MF-13', 'BR-2', 'UC-3'):
            self.assertIn(identifier, text)

    def test_render_lists_all_features(self):
        text = render_markdown(self.document)
        for index in range(1, 14):
            self.assertIn('MF-' + str(index), text)

    def test_render_table_structure(self):
        table = render_table(['A', 'B'], [['1', '2']])
        self.assertEqual(len(table.split(chr(10))), 3)
        self.assertIn('| A | B |', table)

    def test_render_is_deterministic(self):
        self.assertEqual(render_markdown(self.document), render_markdown(self.document))


class TestCli(ValidatorBase):
    def test_validate_returns_zero(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli_main(['validate'])
        self.assertEqual(code, 0)
        self.assertIn('ГОТОВО ДО ПОДАННЯ', buffer.getvalue())

    def test_metrics_command(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli_main(['metrics'])
        self.assertEqual(code, 0)
        self.assertIn('traceability = 100.0', buffer.getvalue())

    def test_missing_document_returns_two(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli_main(['validate', '--document', '/tmp/відсутній_документ.json'])
        self.assertEqual(code, 2)

    def test_render_writes_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'vision.md'
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cli_main(['render', '--output', str(target)])
            self.assertEqual(code, 0)
            self.assertTrue(target.exists())
            self.assertGreater(len(target.read_text(encoding='utf-8')), 5000)

    def test_render_blocked_by_errors(self):
        broken = copy.deepcopy(self.document)
        broken['business_requirements']['objectives'][0]['target'] = 'швидко'
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'broken.json'
            target = Path(folder) / 'out.md'
            source.write_text(json.dumps(broken, ensure_ascii=False), encoding='utf-8')
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cli_main(['render', '--document', str(source), '--output', str(target)])
            self.assertEqual(code, 1)
            self.assertFalse(target.exists())


class TestLoading(unittest.TestCase):
    def test_loads_external_json(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'doc.json'
            source.write_text(json.dumps(DOCUMENT, ensure_ascii=False), encoding='utf-8')
            loaded = load_document(str(source))
        self.assertEqual(loaded['meta']['variant'], '14')

    def test_loader_returns_default_document(self):
        self.assertIs(load_document(), DOCUMENT)


if __name__ == '__main__':
    unittest.main()
