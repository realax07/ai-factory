# TC-SLA-025 — Ревью со строкой SLA проходит

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_REVIEW_MISSING (FR-8)
- Scenario: Ревью со строкой SLA проходит
- **Трассировка:** FR-8 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** позитивный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo`: пакет в SLA-условии, design.md с полным блоком `## SLA`, актуальное architecture-ревью содержит `SLA: проверено`.

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_" "$T/fc.out"`.
3. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=0`; счетчик `SLA_` равен `0` — ошибки нет: строка `SLA: проверено` в актуальной итерации ревью закрывает ворота SLA_REVIEW_MISSING.
- Шаг 3: вывод идентичен шагу 2.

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

SLA: проверено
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
Примечание: значение строки регистро-чувствительно (design D6): `SLA: ПРОВЕРЕНО` вердиктом НЕ считается — эта граница покрыта fixture-тестами dev (review-impl-001 #2) и не входит в данный сценарий.
