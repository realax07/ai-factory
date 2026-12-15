# TC-SLA-014 — Невалидный budgets.json — exit 2 без проб

- **Change:** sla-budgets-1
- Requirement: Prober: сбор проб и отчетность (FR-5)
- Scenario: Невалидный budgets.json — exit 2 без проб
- **Трассировка:** FR-5, FR-9, NFR-1 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/sla_prober.py`), Python 3.11+; порт 8765 на 127.0.0.1 свободен.
- Фикстура из раздела «Тестовые данные»: НЕВАЛИДНЫЙ budgets.json (throughput с tier=probe), хранилище с одной записью, локальный http.server поднят.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Выполнить: `python3 scripts/sla_prober.py run --budgets "$T/ops/sla/budgets.json" --store "$T/ops/sla/history.db" 2> "$T/err.out"; echo "exit=$?"`.
3. Проверить хранилище: `python3 "$T/store_check.py" "$T/ops/sla/history.db"`.
4. Прочитать `"$T/err.out"`.

## Ожидаемый результат

- Шаг 2: `exit=2` — run не стартует пробы; в stderr сообщение вида
  `sla_prober: <путь>/budgets.json не по схеме sla-budgets/1:` с перечнем проблем (в т.ч. `не сочетается с tier probe`).
- Шаг 3: вывод `total=1` — новых записей в хранилище нет (пробы не стартовали, несмотря на поднятый http.server).
- Шаг 4: сообщение об невалидном budgets.json присутствует (pre-run валидация до проб).

## Тестовые данные

```bash
T=$(mktemp -d)
mkdir -p "$T/ops/sla" "$T/docroot"
echo ok > "$T/docroot/health.txt"
cat > "$T/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "budgets": [
        {"metric": "throughput", "target": {"rps": 100}, "tier": "probe"}
      ]
    }
  ]
}
JSON
cat > "$T/seed_one.py" <<'PY'
import sqlite3, sys, time
c = sqlite3.connect(sys.argv[1])
c.execute("CREATE TABLE IF NOT EXISTS probes (ts INTEGER, service TEXT, ok INTEGER, latency_ms INTEGER)")
c.execute("INSERT INTO probes VALUES (?,?,?,?)", (int(time.time()), "api", 1, 50))
c.commit(); c.close()
PY
python3 "$T/seed_one.py" "$T/ops/sla/history.db"
cat > "$T/store_check.py" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
print(f"total={c.execute('SELECT COUNT(*) FROM probes').fetchone()[0]}")
PY
python3 -m http.server 8765 --directory "$T/docroot" >/dev/null 2>&1 &
echo $! > "$T/srv.pid"
sleep 1
```
После шагов 2–4 остановить сервер: `kill "$(cat "$T/srv.pid")"`.
