# TC-SLA-024 — Ревью без строки SLA

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_REVIEW_MISSING (FR-8)
- Scenario: Ревью без строки SLA
- **Трассировка:** FR-8, NFR-2 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo`: пакет в SLA-условии (impact.md упоминает `api` из budgets.json), design.md с полным блоком `## SLA`, существует `review-001-architecture.md` БЕЗ строки `SLA:`.

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_REVIEW_MISSING" "$T/fc.out"`.
3. Убедиться, что ошибка называет файл ревью `review-001-architecture.md` и допустимые значения строки (`проверено | n/a | конфликт — <решение>`).
4. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_REVIEW_MISSING` >= 1.
- Шаг 3: строка вида
  `SLA_REVIEW_MISSING: openspec/changes/sla-demo: в test-model/reviews/sla-demo/review-001-architecture.md (актуальная итерация) нет строки SLA: проверено | n/a | конфликт — <решение>`.
- Шаг 4: вывод идентичен шагу 2.

## Тестовые данные

```bash
T=$(mktemp -d)
R="$T/repo"; P="$R/openspec/changes/sla-demo"
mkdir -p "$P" "$R/ops/sla" "$R/test-model/reviews/sla-demo"
printf '# ТЗ\n\n- R1: что-то\n' > "$P/requirements.md"
printf '# Предложение\n' > "$P/proposal.md"
printf -- '- [ ] 1.1 [code][tests] задача\n' > "$P/tasks.md"
printf '# SDD\n' > "$P/sdd.md"
printf 'Затрагивает api: обработчик запросов.\n' > "$P/impact.md"
printf '# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n- api/latency_p99_ms — соблюдается\n' > "$P/design.md"
cat > "$R/test-model/reviews/sla-demo/review-001-architecture.md" <<'EOF'
# Архитектурное ревью

## Вердикт: approve

Замечаний нет.
EOF
cat > "$R/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"},
        {"metric": "latency_p99_ms", "target": {"ms": 300}, "tier": "probe"}
      ],
      "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
    }
  ]
}
JSON
```
Примечание: блок `## SLA` полный — чтобы стрелял только гейт SLA_REVIEW_MISSING, а не SLA_SECTION_MISSING.
