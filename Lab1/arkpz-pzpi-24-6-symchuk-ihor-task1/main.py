"""Перевірка, оцінювання якості та рендеринг документа Vision & Scope."""

import argparse
import json
import re
import sys
from pathlib import Path

NL = chr(10)
BANNED = (chr(8212), chr(8211))
MOSCOW = ('Must', 'Should', 'Could', 'Wont')
ID = re.compile('^(BO|SC|MF|BR|PR|ST|UP|UC|GL|FIG)-[1-9][0-9]*$')
DATE = re.compile('^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
DIGIT = re.compile('[0-9]')
MF_REF = re.compile('MF-[1-9][0-9]*')

SECTIONS = {
    'meta': (),
    'business_requirements': ('background', 'opportunity', 'objectives',
                              'success_criteria', 'needs', 'risks'),
    'vision': ('statement', 'features', 'assumptions', 'dependencies', 'user_environment',
               'stakeholders', 'user_profiles', 'scenarios'),
    'scope': ('release_1', 'later_releases', 'out_of_scope', 'limitations',
              'constraints', 'priorities'),
    'context': ('stakeholder_matrix', 'project_priorities', 'deployment', 'success_metrics',
                'project_risks', 'glossary', 'traceability'),
}

WEIGHTS = {
    'Структурна повнота': 20,
    'Простежуваність BO-SC': 20,
    'Вимірюваність цілей': 15,
    'Дисципліна обсягу': 20,
    'Управління ризиками': 15,
    'Мовна гігієна': 10,
}


class Issue:
    """Одиничне зауваження перевірки."""

    def __init__(self, level, code, path, message):
        self.level = level
        self.code = code
        self.path = path
        self.message = message

    def as_row(self):
        return ' | '.join((self.level, self.code, self.path, self.message))

    def __repr__(self):
        return 'Issue(' + self.code + ', ' + self.path + ')'


def as_list(value):
    return value if isinstance(value, list) else []


def as_map(value):
    return value if isinstance(value, dict) else {}


def as_text(value):
    return value if isinstance(value, str) else ''


def plain(value):
    return '' if value is None else str(value)


def as_int(value, default=0):
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value


def grade(score):
    if score >= 90.0:
        return 'відмінно'
    if score >= 75.0:
        return 'добре'
    if score >= 60.0:
        return 'задовільно'
    return 'незадовільно'


def check_document(document):
    """Перевіряє модель і повертає зауваження, метрики та бальну оцінку."""
    document = as_map(document)
    errors, warnings = [], []

    def fail(code, path, message):
        errors.append(Issue('ERROR', code, path, message))

    def warn(code, path, message):
        warnings.append(Issue('WARNING', code, path, message))

    def text(value, path, minimum=20):
        if not isinstance(value, str) or len(value.strip()) < minimum:
            fail('E103', path, 'Текст відсутній або коротший за ' + str(minimum) + ' символів')

    def identifier(item, path, prefix):
        value = as_text(item.get('id'))
        if not ID.match(value) or not value.startswith(prefix + '-'):
            fail('E112', path + '.id', 'Ідентифікатор має відповідати шаблону ' + prefix + '-n')
        return value

    def measure(item, path):
        if not DIGIT.search(as_text(item.get('target'))):
            fail('E120', path + '.target', 'Цільове значення має містити число')
        if 'baseline' in item and not DIGIT.search(as_text(item.get('baseline'))):
            fail('E121', path + '.baseline', 'Базове значення має містити число')

    def scale(item, path, fields, code):
        for name in fields:
            value = item.get(name)
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
                fail(code, path + '.' + name, 'Оцінка має бути цілим числом від 1 до 5')

    for name, subs in SECTIONS.items():
        if name not in document:
            fail('E101', name, 'Відсутній потрібний розділ')
            continue
        if not isinstance(document[name], dict):
            fail('E102', name, "Розділ має бути об'єктом")
            continue
        for sub in subs:
            if sub not in document[name]:
                fail('E102', name + '.' + sub, 'Відсутній потрібний підрозділ')
            elif document[name][sub] in (None, '', [], {}):
                fail('E104', name + '.' + sub, 'Підрозділ не заповнений')

    def walk(node, path=''):
        if isinstance(node, str):
            yield path, node
        elif isinstance(node, dict):
            for key, value in node.items():
                yield from walk(value, path + '.' + str(key) if path else str(key))
        elif isinstance(node, list):
            for index, value in enumerate(node):
                yield from walk(value, path + '[' + str(index) + ']')

    for path, value in walk(document):
        if any(symbol in value for symbol in BANNED):
            fail('E200', path, 'Заборонений довгий або середній дефіс')
        if '  ' in value and not path.endswith('.dot'):
            warn('W201', path, 'Подвійний пробіл у тексті')

    business = as_map(document.get('business_requirements'))
    objectives = [item for item in as_list(business.get('objectives')) if isinstance(item, dict)]
    if not 4 <= len(objectives) <= 6:
        fail('E110', 'business_requirements.objectives', 'Очікується від 4 до 6 цілей')
    bo = {}
    for index, item in enumerate(objectives):
        path = 'business_requirements.objectives[' + str(index) + ']'
        key = identifier(item, path, 'BO')
        if key in bo:
            fail('E111', path + '.id', 'Дубльований ідентифікатор ' + key)
        bo[key] = item
        text(item.get('statement'), path + '.statement', 30)
        measure(item, path)
        if not DATE.match(as_text(item.get('deadline'))):
            fail('E113', path + '.deadline', 'Термін має бути у форматі YYYY-MM-DD')

    criteria = [item for item in as_list(business.get('success_criteria')) if isinstance(item, dict)]
    if not 4 <= len(criteria) <= 6:
        fail('E132', 'business_requirements.success_criteria', 'Очікується від 4 до 6 критеріїв успіху')
    covered, sc = set(), {}
    for index, item in enumerate(criteria):
        path = 'business_requirements.success_criteria[' + str(index) + ']'
        key = identifier(item, path, 'SC')
        if key in sc:
            fail('E111', path + '.id', 'Дубльований ідентифікатор ' + key)
        sc[key] = item
        reference = as_text(item.get('objective'))
        if reference not in bo:
            fail('E130', path + '.objective', 'Посилання на невідому ціль ' + reference)
        else:
            covered.add(reference)
        text(item.get('criterion'), path + '.criterion')
        text(item.get('measure'), path + '.measure', 5)
        measure(item, path)
    for key in bo:
        if key not in covered:
            fail('E131', 'business_requirements.objectives', 'Ціль без критерію успіху: ' + key)

    risks = [item for item in as_list(business.get('risks')) if isinstance(item, dict)]
    if len(risks) < 3:
        fail('E162', 'business_requirements.risks', 'Потрібно щонайменше три ризики')
    for index, item in enumerate(risks):
        path = 'business_requirements.risks[' + str(index) + ']'
        identifier(item, path, 'BR')
        scale(item, path, ('probability', 'impact'), 'E160')
        text(item.get('response'), path + '.response', 15)

    vision = as_map(document.get('vision'))
    text(vision.get('statement'), 'vision.statement', 100)
    features = [item for item in as_list(vision.get('features')) if isinstance(item, dict)]
    if not 8 <= len(features) <= 15:
        fail('E140', 'vision.features', 'Очікується від 8 до 15 можливостей')
    mf = {}
    for index, item in enumerate(features):
        path = 'vision.features[' + str(index) + ']'
        key = identifier(item, path, 'MF')
        if key in mf:
            fail('E111', path + '.id', 'Дубльований ідентифікатор ' + key)
        mf[key] = item
        text(item.get('name'), path + '.name', 5)
        text(item.get('value'), path + '.value', 20)
        if as_text(item.get('priority')) not in MOSCOW:
            fail('E141', path + '.priority', 'Пріоритет має належати MoSCoW')
        release = item.get('release')
        if isinstance(release, bool) or not isinstance(release, int) or release not in (1, 2, 3):
            fail('E143', path + '.release', 'Номер релізу має бути 1, 2 або 3')

    scope = as_map(document.get('scope'))
    planned = set()
    for index, item in enumerate(as_list(scope.get('release_1'))):
        path = 'scope.release_1[' + str(index) + ']'
        if not isinstance(item, dict):
            fail('E105', path, "Елемент має бути об'єктом")
            continue
        reference = as_text(item.get('feature'))
        feature = mf.get(reference)
        if feature is None:
            fail('E144', path + '.feature', 'Невідома можливість ' + reference)
            continue
        if feature.get('release') != 1:
            fail('E150', path, 'Можливість не належить релізу 1')
        planned.add(reference)
        if as_text(item.get('priority')) != as_text(feature.get('priority')):
            fail('E145', path + '.priority', 'Пріоритет не узгоджений з реєстром')
        text(item.get('rationale'), path + '.rationale', 15)
    for key, feature in mf.items():
        if feature.get('release') == 1 and key not in planned:
            fail('E150', 'scope.release_1', 'Можливість релізу 1 відсутня у таблиці: ' + key)

    later = set()
    for index, item in enumerate(as_list(scope.get('later_releases'))):
        path = 'scope.later_releases[' + str(index) + ']'
        if not isinstance(item, dict):
            fail('E105', path, "Елемент має бути об'єктом")
            continue
        reference = as_text(item.get('feature'))
        feature = mf.get(reference)
        if feature is None:
            fail('E144', path + '.feature', 'Невідома можливість ' + reference)
            continue
        if feature.get('release') != item.get('release'):
            fail('E151', path + '.release', 'Номер релізу не збігається з реєстром')
        later.add(reference)
        text(item.get('reason'), path + '.reason', 15)
    for key, feature in mf.items():
        if feature.get('release') in (2, 3) and feature.get('priority') != 'Wont' and key not in later:
            fail('E151', 'scope.later_releases', 'Відкладена можливість відсутня у плані: ' + key)

    excluded = set()
    out_of_scope = as_list(scope.get('out_of_scope'))
    if len(out_of_scope) < 2:
        fail('E152', 'scope.out_of_scope', 'Потрібно виключити щонайменше дві позиції')
    for index, item in enumerate(out_of_scope):
        path = 'scope.out_of_scope[' + str(index) + ']'
        if not isinstance(item, dict):
            fail('E105', path, "Елемент має бути об'єктом")
            continue
        text(item.get('item'), path + '.item', 5)
        text(item.get('reason'), path + '.reason', 15)
        reference = as_text(item.get('feature'))
        if reference:
            excluded.add(reference)
            feature = mf.get(reference)
            if feature is not None and feature.get('priority') != 'Wont':
                fail('E153', path, 'Можливість одночасно входить до обсягу і виключена')
    for key, feature in mf.items():
        if feature.get('priority') == 'Wont' and key not in excluded:
            fail('E154', 'vision.features', 'Можливість Wont не виключена явно: ' + key)
    if not as_map(scope.get('priorities')).get('mechanism'):
        fail('E155', 'scope.priorities.mechanism', 'Не описано механізм пріоритизації')

    stakeholders = [item for item in as_list(vision.get('stakeholders')) if isinstance(item, dict)]
    if not 4 <= len(stakeholders) <= 8:
        fail('E171', 'vision.stakeholders', 'Очікується від 4 до 8 зацікавлених сторін')
    roles = set()
    for index, item in enumerate(stakeholders):
        path = 'vision.stakeholders[' + str(index) + ']'
        role = as_text(item.get('role'))
        text(role, path + '.role', 3)
        if role in roles:
            fail('E172', path + '.role', 'Дубльована роль зацікавленої сторони')
        roles.add(role)
        scale(item, path, ('influence', 'interest_level'), 'E170')
        text(item.get('expectations'), path + '.expectations', 20)

    profiles = [item for item in as_list(vision.get('user_profiles')) if isinstance(item, dict)]
    if not 2 <= len(profiles) <= 5:
        fail('E173', 'vision.user_profiles', 'Очікується від 2 до 5 профілів користувачів')
    actors = set(roles)
    actors |= {as_text(item.get('id')) for item in profiles}
    actors |= {as_text(item.get('name')) for item in profiles}
    actors |= {as_text(item.get('id')) for item in stakeholders}
    scenarios = [item for item in as_list(vision.get('scenarios')) if isinstance(item, dict)]
    if not 3 <= len(scenarios) <= 6:
        fail('E182', 'vision.scenarios', 'Очікується від 3 до 6 ключових сценаріїв')
    for index, item in enumerate(as_list(vision.get('scenarios'))):
        path = 'vision.scenarios[' + str(index) + ']'
        if not isinstance(item, dict):
            fail('E105', path, "Елемент має бути об'єктом")
            continue
        if as_text(item.get('actor')) not in actors:
            fail('E180', path + '.actor', 'Невідомий актор сценарію')
        if len(as_list(item.get('flow'))) < 2:
            fail('E181', path + '.flow', 'Сценарій має містити два кроки')

    context = as_map(document.get('context'))
    matrix = [item for item in as_list(context.get('stakeholder_matrix')) if isinstance(item, dict)]
    if len(matrix) < 4:
        fail('E186', 'context.stakeholder_matrix', 'Матриця має охоплювати щонайменше чотири сторони')
    project_risks = [item for item in as_list(context.get('project_risks')) if isinstance(item, dict)]
    if len(project_risks) < 3:
        fail('E185', 'context.project_risks', 'Потрібно щонайменше три проєктні ризики')
    for index, item in enumerate(as_list(context.get('success_metrics'))):
        if isinstance(item, dict) and as_text(item.get('criterion')) not in sc:
            fail('E184', 'context.success_metrics[' + str(index) + ']', 'Невідомий критерій успіху')
    for index, item in enumerate(project_risks):
        scale(item, 'context.project_risks[' + str(index) + ']', ('probability', 'impact'), 'E160')
    glossary = [item for item in as_list(context.get('glossary')) if isinstance(item, dict)]
    if len(glossary) < 5:
        fail('E190', 'context.glossary', "Потрібно щонайменше п'ять термінів глосарію")
    terms = set()
    for index, item in enumerate(glossary):
        term = as_text(item.get('term')).strip().lower()
        if term in terms:
            fail('E191', 'context.glossary[' + str(index) + ']', 'Дубльований термін глосарію')
        terms.add(term)

    traced = set()
    for index, item in enumerate(as_list(context.get('traceability'))):
        if not isinstance(item, dict):
            continue
        path = 'context.traceability[' + str(index) + ']'
        objective = as_text(item.get('objective'))
        criterion = as_text(item.get('criterion'))
        if objective not in bo:
            fail('E192', path + '.objective', 'Невідома бізнес-ціль у матриці простежуваності')
        else:
            traced.add(objective)
        if criterion not in sc:
            fail('E192', path + '.criterion', 'Невідомий критерій у матриці простежуваності')
        elif objective in bo and as_text(sc[criterion].get('objective')) != objective:
            fail('E192', path + '.criterion', 'Критерій не відповідає заявленій цілі')
        references = MF_REF.findall(as_text(item.get('features')))
        if not references:
            fail('E192', path + '.features', 'Не вказано жодної можливості')
        for reference in references:
            if reference not in mf:
                fail('E192', path + '.features', 'Невідома можливість ' + reference)
    for key in bo:
        if key not in traced:
            fail('E193', 'context.traceability', 'Ціль відсутня у матриці простежуваності: ' + key)

    must = sum(1 for item in mf.values() if item.get('priority') == 'Must')
    if must < 3:
        warn('W310', 'vision.features', "Замало обов'язкових можливостей")
    if must > 8:
        warn('W312', 'vision.features', 'Надмірна кількість Must')

    exposures = [as_int(item.get('probability')) * as_int(item.get('impact'))
                 for item in risks + project_risks]
    metrics = {
        'objectives': len(objectives),
        'success_criteria': len(criteria),
        'features': len(features),
        'must_features': must,
        'release_one': len(as_list(scope.get('release_1'))),
        'later_features': len(as_list(scope.get('later_releases'))),
        'out_of_scope': len(out_of_scope),
        'business_risks': len(risks),
        'project_risks': len(project_risks),
        'stakeholders': len(stakeholders),
        'scenarios': len(as_list(vision.get('scenarios'))),
        'glossary': len(glossary),
        'traceability': round(100.0 * len(covered & set(bo)) / len(bo), 1) if bo else 0.0,
        'max_exposure': max(exposures, default=0),
        'avg_exposure': round(sum(exposures) / len(exposures), 2) if exposures else 0.0,
        'risk_count': len(exposures),
    }
    structural_defects = sum(1 for issue in errors if issue.code in ('E101', 'E102', 'E104'))
    slots = len(SECTIONS) + sum(len(value) for value in SECTIONS.values())
    components = {
        'Структурна повнота': round(20.0 * (1 - structural_defects / slots), 1),
        'Простежуваність BO-SC': round(20.0 * metrics['traceability'] / 100.0, 1),
        'Вимірюваність цілей': 15.0 if objectives and all(
            DIGIT.search(as_text(item.get('target'))) for item in objectives + criteria) else 8.0,
        'Дисципліна обсягу': 20.0 if not any(
            issue.code in ('E150', 'E151', 'E152', 'E153', 'E154') for issue in errors) else 10.0,
        'Управління ризиками': 15.0 if len(risks) >= 3 and all(
            len(as_text(item.get('response'))) >= 15 for item in risks) else 8.0,
        'Мовна гігієна': 10.0 if not any(issue.code == 'E200' for issue in errors) else 0.0,
    }
    score = max(0.0, sum(components.values()) - 2.0 * len(errors))
    return {'errors': errors, 'warnings': warnings, 'metrics': metrics,
            'components': components, 'score': round(score, 1), 'grade': grade(score)}


class QualityReport:
    """Підсумок оцінювання якості документа."""

    def __init__(self, score, grade_value, components):
        self.score = score
        self.grade = grade_value
        self.components = components


class VisionScopeValidator:
    """Об'єктна обгортка над перевіркою моделі Vision & Scope."""

    def __init__(self, document):
        self.document = document
        self._result = None

    def validate(self):
        self._result = check_document(self.document)
        return self._result['errors'], self._result['warnings']

    def quality(self):
        result = self._result or check_document(self.document)
        return QualityReport(result['score'], result['grade'], result['components'])

    @staticmethod
    def exposure(risk):
        if not isinstance(risk, dict):
            return 0
        probability, impact = risk.get('probability'), risk.get('impact')
        if isinstance(probability, bool) or isinstance(impact, bool):
            return 0
        if not isinstance(probability, int) or not isinstance(impact, int):
            return 0
        return probability * impact


def collect_metrics(document):
    """Повертає кількісні метрики документа."""
    return check_document(document)['metrics']


def render_table(headers, rows):
    lines = ['| ' + ' | '.join(headers) + ' |',
             '|' + '|'.join([' --- '] * len(headers)) + '|']
    lines.extend('| ' + ' | '.join(str(cell) for cell in row) + ' |' for row in rows)
    return NL.join(lines)


def rows(items, fields):
    return [[plain(item.get(name)) for name in fields]
            for item in as_list(items) if isinstance(item, dict)]


def risk_rows(items, label):
    result = []
    for item in as_list(items):
        if isinstance(item, dict):
            result.append([as_text(item.get('id')), as_text(item.get(label)),
                           as_text(item.get('description')), plain(item.get('probability')),
                           plain(item.get('impact')),
                           as_int(item.get('probability')) * as_int(item.get('impact')),
                           as_text(item.get('response'))])
    return result


def render_markdown(document):
    """Формує повний документ Vision & Scope у форматі Markdown."""
    meta = as_map(document.get('meta'))
    business = as_map(document.get('business_requirements'))
    vision = as_map(document.get('vision'))
    scope = as_map(document.get('scope'))
    context = as_map(document.get('context'))
    project = as_map(context.get('project_priorities'))
    lines = ['# Vision & Scope: ' + as_text(meta.get('project_name')), '']
    add = lines.append
    add(render_table(['Параметр', 'Значення'], [
        ['Код проєкту', plain(meta.get('project_code'))],
        ['Варіант', plain(meta.get('variant'))],
        ['Версія документа', plain(meta.get('version'))],
        ['Автор', plain(meta.get('author'))],
        ['Дата', plain(meta.get('date'))],
        ['Шаблон', plain(meta.get('template'))]]))
    add('')
    add('## 1. Business Requirements')
    add('')
    add('### 1.1. Проблема та передумови')
    add('')
    add(as_text(business.get('background')))
    add('')
    add('### 1.2. Бізнес-можливість')
    add('')
    add(as_text(business.get('opportunity')))
    add('')
    add('### 1.3. Бізнес-цілі')
    add('')
    add(render_table(['ID', 'Ціль', 'Метрика', 'Базова', 'Цільова', 'Термін'],
                     rows(business.get('objectives'),
                          ('id', 'statement', 'metric', 'baseline', 'target', 'deadline'))))
    add('')
    add('### 1.4. Критерії успіху')
    add('')
    add(render_table(['ID', 'Ціль', 'Критерій', 'Метод вимірювання', 'Цільове значення'],
                     rows(business.get('success_criteria'),
                          ('id', 'objective', 'criterion', 'measure', 'target'))))
    add('')
    add('### 1.5. Потреби замовника та ринку')
    add('')
    lines.extend('- ' + as_text(item) for item in as_list(business.get('needs')))
    add('')
    add('### 1.6. Бізнес-ризики')
    add('')
    add(render_table(['ID', 'Категорія', 'Опис', 'Ймовірність', 'Вплив', 'Експозиція', 'Стратегія'],
                     risk_rows(business.get('risks'), 'category')))
    add('')
    add('## 2. Vision of the Solution')
    add('')
    add('### 2.1. Формулювання бачення')
    add('')
    add(as_text(vision.get('statement')))
    add('')
    add('### 2.2. Основні можливості')
    add('')
    add(render_table(['ID', 'Можливість', 'Цінність для користувача', 'Пріоритет', 'Реліз'],
                     rows(vision.get('features'), ('id', 'name', 'value', 'priority', 'release'))))
    add('')
    add('### 2.3. Припущення та залежності')
    add('')
    lines.extend('- Припущення: ' + as_text(item) for item in as_list(vision.get('assumptions')))
    lines.extend('- Залежність: ' + as_text(item) for item in as_list(vision.get('dependencies')))
    add('')
    add('### 2.4. Цільове середовище користувача')
    add('')
    lines.extend('- ' + as_text(item) for item in as_list(vision.get('user_environment')))
    add('')
    add('### 2.5. Профілі зацікавлених сторін')
    add('')
    add(render_table(['ID', 'Роль', 'Інтереси', 'Вплив', 'Інтерес', 'Очікування'],
                     rows(vision.get('stakeholders'),
                          ('id', 'role', 'interests', 'influence', 'interest_level', 'expectations'))))
    add('')
    add('### 2.6. Профілі користувачів')
    add('')
    add(render_table(['ID', 'Тип', 'Цілі', 'Підготовка', 'Частота'],
                     rows(vision.get('user_profiles'), ('id', 'name', 'goals', 'skills', 'frequency'))))
    add('')
    add('### 2.7. Ключові сценарії використання')
    add('')
    for item in as_list(vision.get('scenarios')):
        if isinstance(item, dict):
            add('**' + as_text(item.get('id')) + '. ' + as_text(item.get('goal')) + '**')
            add('')
            add('Актор: ' + as_text(item.get('actor')))
            add('')
            lines.extend('- ' + as_text(step) for step in as_list(item.get('flow')))
            add('')
    add('## 3. Scope and Limitations')
    add('')
    add('### 3.1. Обсяг релізу 1')
    add('')
    add(render_table(['Можливість', 'Пріоритет', 'Обґрунтування'],
                     rows(scope.get('release_1'), ('feature', 'priority', 'rationale'))))
    add('')
    add('### 3.2. Обсяг наступних релізів')
    add('')
    add(render_table(['Можливість', 'Реліз', 'Причина відкладення'],
                     rows(scope.get('later_releases'), ('feature', 'release', 'reason'))))
    add('')
    add('### 3.3. Поза межами проєкту')
    add('')
    add(render_table(['Позиція', 'Причина виключення'],
                     rows(scope.get('out_of_scope'), ('item', 'reason'))))
    add('')
    add('### 3.4. Обмеження та винятки')
    add('')
    lines.extend('- ' + as_text(item) for item in as_list(scope.get('limitations')))
    add('')
    add('### 3.5. Контракти та рамкові умови')
    add('')
    lines.extend('- ' + as_text(item) for item in as_list(scope.get('constraints')))
    add('')
    add('### 3.6. Пріоритизація')
    add('')
    add('Механізм: ' + as_text(as_map(scope.get('priorities')).get('mechanism')))
    add('')
    add('Обґрунтування: ' + as_text(as_map(scope.get('priorities')).get('justification')))
    add('')
    counts = {key: 0 for key in MOSCOW}
    for item in as_list(vision.get('features')):
        if isinstance(item, dict) and item.get('priority') in counts:
            counts[item['priority']] += 1
    add(render_table(['Категорія MoSCoW', 'Кількість', 'Правило обсягу'], [
        ['Must', counts['Must'], "Входить до релізу 1 і є обов'язковою для пілоту"],
        ['Should', counts['Should'], 'Входить до релізу 1 за наявності ресурсу'],
        ['Could', counts['Could'], 'Переноситься на реліз 2 або 3'],
        ['Wont', counts['Wont'], 'Явно виключається з поточного обсягу']]))
    add('')
    add('## 4. Business Context')
    add('')
    add('### 4.1. Матриця зацікавлених сторін')
    add('')
    add(render_table(['Сторона', 'Вплив', 'Інтерес', 'Стратегія залучення'],
                     rows(context.get('stakeholder_matrix'),
                          ('stakeholder', 'influence', 'interest', 'engagement'))))
    add('')
    add('### 4.2. Пріоритети проєкту')
    add('')
    for key, label in (('scope', 'Обсяг'), ('schedule', 'Час'),
                       ('cost', 'Вартість'), ('quality', 'Якість')):
        add('- ' + label + ': ' + as_text(project.get(key)))
    add('- Обґрунтування: ' + as_text(project.get('rationale')))
    add('')
    add('### 4.3. Умови впровадження')
    add('')
    lines.extend('- ' + as_text(item) for item in as_list(context.get('deployment')))
    add('')
    add('### 4.4. Метрики успіху')
    add('')
    add(render_table(['Критерій', 'Інструмент', 'Періодичність'],
                     rows(context.get('success_metrics'), ('criterion', 'instrument', 'frequency'))))
    add('')
    add('### 4.5. Реєстр проєктних ризиків')
    add('')
    add(render_table(['ID', 'Тип', 'Опис', 'Ймовірність', 'Вплив', 'Експозиція', 'Реакція'],
                     risk_rows(context.get('project_risks'), 'type')))
    add('')
    add('### 4.6. Глосарій')
    add('')
    add(render_table(['Термін', 'Визначення'], rows(context.get('glossary'), ('term', 'definition'))))
    add('')
    add('### 4.7. Матриця простежуваності BO - SC - MF')
    add('')
    add(render_table(['Бізнес-ціль', 'Критерій успіху', 'Основні можливості'],
                     rows(context.get('traceability'), ('objective', 'criterion', 'features'))))
    add('')
    add('## 5. Перелік рисунків')
    add('')
    for item in as_list(document.get('figures')):
        if isinstance(item, dict):
            add('- ' + as_text(item.get('id')) + ': ' + as_text(item.get('title'))
                + ' (' + as_text(item.get('notation')) + ')')
    add('')
    add('## 6. Діаграми')
    add('')
    for item in as_list(document.get('figures')):
        if isinstance(item, dict):
            add('### ' + as_text(item.get('id')) + '. ' + as_text(item.get('title')))
            add('')
            add('```dot')
            add(as_text(item.get('dot')).strip())
            add('```')
            add('')
    return NL.join(lines)


def load_document(path=None):
    if path is None:
        from document_variant14 import DOCUMENT
        return DOCUMENT
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


def report(document):
    result = check_document(document)
    meta = as_map(document.get('meta'))
    metrics = result['metrics']
    print('=' * 72)
    print('Vision & Scope: ' + as_text(meta.get('project_name')))
    print('Варіант: ' + plain(meta.get('variant')) + ' | Версія: ' + plain(meta.get('version')))
    print('=' * 72)
    print('Бізнес-цілі: ' + str(metrics['objectives']) + ' | Критерії успіху: '
          + str(metrics['success_criteria']) + ' | Простежуваність: ' + str(metrics['traceability']) + '%')
    print('Можливості: ' + str(metrics['features']) + ' | Must: ' + str(metrics['must_features'])
          + ' | Реліз 1: ' + str(metrics['release_one'])
          + ' | Наступні релізи: ' + str(metrics['later_features']))
    print('Поза обсягом: ' + str(metrics['out_of_scope']) + ' | Ризики: ' + str(metrics['risk_count'])
          + ' | Середня експозиція: ' + str(metrics['avg_exposure'])
          + ' | Максимальна: ' + str(metrics['max_exposure']))
    print('-' * 72)
    for title, issues in (('Помилки', result['errors']), ('Попередження', result['warnings'])):
        print(title + ': ' + str(len(issues)))
        for issue in issues:
            print('  ' + issue.as_row())
    print('-' * 72)
    for name, value in result['components'].items():
        print('  ' + name.ljust(26) + str(value).rjust(6) + ' / ' + str(WEIGHTS.get(name, 0)))
    print('Підсумкова оцінка якості: ' + str(result['score']) + ' / 100 (' + result['grade'] + ')')
    print('Статус: ' + ('ГОТОВО ДО ПОДАННЯ' if not result['errors'] else 'ПОТРЕБУЄ ВИПРАВЛЕНЬ'))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog='vision-scope',
                                     description='Перевірка та рендеринг Vision & Scope')
    parser.add_argument('command', nargs='?', default='validate',
                        choices=('validate', 'metrics', 'render'))
    parser.add_argument('--document', default=None, help='Шлях до JSON з моделлю документа')
    parser.add_argument('--output', default='build/vision_scope.md',
                        help='Шлях до згенерованого Markdown')
    args = parser.parse_args(argv)
    try:
        document = load_document(args.document)
    except FileNotFoundError:
        print('Помилка: файл не знайдено: ' + str(args.document))
        return 2
    except json.JSONDecodeError as error:
        print('Помилка: некоректний JSON: ' + str(error))
        return 2
    if not isinstance(document, dict):
        print("Помилка: кореневий елемент документа має бути об'єктом")
        return 2
    result = check_document(document)
    if args.command == 'metrics':
        for key, value in result['metrics'].items():
            print(key + ' = ' + str(value))
        return 0
    report(document)
    if args.command == 'render':
        if result['errors']:
            print('Рендеринг скасовано: документ містить помилки')
            return 1
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_markdown(document), encoding='utf-8')
        print('-' * 72)
        print('Згенеровано: ' + str(target) + ' ('
              + str(len(target.read_text(encoding='utf-8'))) + ' символів)')
    return 0 if not result['errors'] else 1


if __name__ == '__main__':
    sys.exit(main())
