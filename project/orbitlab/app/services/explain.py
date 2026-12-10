"""Пояснення дефіциту енергобалансу.

Якщо задані LLM_BASE_URL та LLM_API_KEY, запит іде до сумісного з OpenAI API
провайдера. Без них (або якщо виклик не вдався) - детермінований розбір за
правилами, тож демонстрація ніколи не падає через мережу.
"""
from __future__ import annotations

import datetime as dt
import json
import logging

import httpx
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import LLM_CANDIDATES, LLM_TIMEOUT_SECONDS
from app.services import analytics

log = logging.getLogger("orbitlab.explain")


def rule_based(experiment: models.Experiment, report: schemas.BalanceReport, totals: dict) -> schemas.ExplainOut:
    factors: list[str] = []
    factors.append(
        f"Генерація профілю за сценарій: {report.generation_wh:.2f} Вт·год, "
        f"споживання LED-навантаження: {report.consumption_wh:.2f} Вт·год."
    )
    if report.max_deficit_pct > experiment.limit_deficit_pct:
        factors.append(
            f"Піковий дефіцит {report.max_deficit_pct:.1f}% перевищує ліміт {experiment.limit_deficit_pct:.0f}%: "
            "джерело не покриває навантаження у найслабшій частині профілю."
        )
    else:
        factors.append(
            f"Піковий дефіцит {report.max_deficit_pct:.1f}% у межах ліміту {experiment.limit_deficit_pct:.0f}%: "
            "баланс сценарію витримано."
        )
    if totals.get("samples"):
        factors.append(
            f"Середній струм {totals['avg_current_a']:.2f} А проти ліміту "
            f"{experiment.limit_current_a:.2f} А, максимальна температура "
            f"{totals['max_temp_c']:.1f} °C проти ліміту {experiment.limit_temp_c:.0f} °C."
        )
    weak = [p for p in report.points if p.deficit_pct > 0]
    if weak:
        worst = max(weak, key=lambda p: p.deficit_pct)
        factors.append(
            f"Найглибший провал у періоді {worst.period}: генерація "
            f"{worst.generation_w:.2f} Вт, споживання {worst.consumption_w:.2f} Вт."
        )
    summary = (
        f"За сценарієм «{experiment.title}» середній дефіцит енергобалансу становить "
        f"{report.deficit_pct:.1f}%. "
        + (
            "Рекомендовано зменшити LED-навантаження у провалі профілю або підвищити "
            "пікову потужність джерела."
            if report.max_deficit_pct > experiment.limit_deficit_pct
            else "Сценарій збалансований, втручання не потрібне."
        )
    )
    return schemas.ExplainOut(
        experiment_id=experiment.id,
        deficit_pct=report.deficit_pct,
        provider="rule-based",
        summary=summary,
        factors=factors,
    )


def _clean(text: str) -> str:
    """Прибирає довгі тире й сервісні символи моделі: у проєкті лише дефіс."""
    for bad in ("\u2014", "\u2013", "\u2012", "\u2015"):
        text = text.replace(bad, "-")
    return text.strip().strip("`").strip()


def explain(db: Session, experiment: models.Experiment) -> schemas.ExplainOut:
    report = analytics.balance_report(db, experiment, experiment.profile, period="5min")
    totals = analytics.experiment_totals(db, experiment.id)
    fallback = rule_based(experiment, report, totals)
    if not LLM_CANDIDATES:
        return fallback

    deficit_points = [p for p in report.points if p.deficit_pct > 0]
    worst = max(deficit_points, key=lambda p: p.deficit_pct) if deficit_points else None

    def minute_of(point: schemas.BalancePoint) -> str:
        if not experiment.started_at:
            return point.period
        try:
            moment = dt.datetime.strptime(point.period, "%Y-%m-%d %H:%M")
        except ValueError:
            return point.period
        return f"{int((moment - experiment.started_at).total_seconds() // 60)}"

    timeline = [
        {
            "хвилина": minute_of(p),
            "генерація_вт": p.generation_w,
            "споживання_вт": p.consumption_w,
            "дефіцит_відсотків": p.deficit_pct,
        }
        for p in deficit_points
    ]
    prompt = (
        "Ти інженер системи моніторингу енергобалансу навчального космічного макета. "
        "Поясни українською, чому виник дефіцит енергії, у 3-4 реченнях. "
        "Використовуй лише числа з цього запиту, не додавай власних значень, дат, часу й припущень. "
        "Час описуй лише номером хвилини від старту серії. Без markdown, списків і заголовків.\n"
        f"Сценарій: {experiment.title}\n"
        f"Середній дефіцит: {report.deficit_pct}%, піковий: {report.max_deficit_pct}%\n"
        f"Генерація: {report.generation_wh} Вт·год; споживання: {report.consumption_wh} Вт·год\n"
        f"Середній струм: {totals.get('avg_current_a')} А; макс. температура: {totals.get('max_temp_c')} °C\n"
        f"Найгірша точка: {json.dumps({'хвилина': minute_of(worst), 'дефіцит_відсотків': worst.deficit_pct}, ensure_ascii=False) if worst else 'дефіциту немає'}\n"
        f"Точки з дефіцитом: {json.dumps(timeline, ensure_ascii=False)[:1000]}"
    )
    for candidate in LLM_CANDIDATES:
        try:
            response = httpx.post(
                f"{candidate['base_url'].rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {candidate['api_key']}",
                    "HTTP-Referer": "https://orbitlab.local",
                    "X-Title": "OrbitLab",
                },
                json={
                    "model": candidate["model"],
                    "messages": [
                        {
                            "role": "system",
                            "content": "Відповідай стисло, діловою українською мовою, лише пояснення без списків.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                },
                timeout=LLM_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            text = _clean((response.json()["choices"][0]["message"]["content"] or ""))
            if not text:
                log.warning("LLM %s повернула порожню відповідь", candidate["model"])
                continue
            return schemas.ExplainOut(
                experiment_id=experiment.id,
                deficit_pct=report.deficit_pct,
                provider="llm",
                summary=text,
                factors=fallback.factors,
                llm_model=candidate["model"],
            )
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
            log.warning(
                "LLM %s недоступна (%s), пробую наступну конфігурацію",
                candidate["model"],
                type(error).__name__,
            )
    return fallback
