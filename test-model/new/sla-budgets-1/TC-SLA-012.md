# TC-SLA-012 — run пишет пробы и ротирует хранилище

- **Change:** sla-budgets-1
- Requirement: Prober: сбор проб и отчетность (FR-5)
- Scenario: run пишет пробы и ротирует хранилище
- **Трассировка:** FR-5, NFR-1 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** позитивный + граничный (неуспешная проба)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/sla_prober.py`), Python 3.11+; порт 8765 на 127.0.0.1 свободен.
- Фикстура из раздела «Тестовые данные»: budgets.json с http-пробой на локальный http.server, хранилище с записью старше 90 дней.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные» — создаются `$T/ops/sla/budgets.json`, docroot с `health.txt`, хранилище `$T/ops/sla/history.db` с одной записью возрастом 91 день; запускается локальный http.server на 127.0.0.1:8765.
2. Выполнить цикл проб:
   `python3 scripts/sla_prober.py run --budgets "$T/ops/sla/budgets.json" --store "$T/ops/sla/history.db"; echo "exit=$?"`.
3. Проверить хранилище: `python3 "$T/store_check.py" "$T/ops/sla/history.db"`.
4. Остановить сервер: `kill "$(cat "$T/srv.pid")"`.
5. Повторить цикл проб при недоступном сервисе (шаг 2) — неуспешная проба.
6. Снова проверить хранилище (шаг 3).

## Ожидаемый результат

- Шаг 2: `exit=0`; stdout содержит строку `api: ок <N>ms` и итог `проб: 1; хранилище: ...` — результат пробы (ok, latency_ms) дописан в хранилище.
- Шаг 3: вывод `total=1 stale=0 last=('api', 1)` — запись старше 90 дней удалена ротацией, новая проба записана.
- Шаг 5: `exit=0` — неуспешная проба это данные, а не ошибка; stdout содержит `api: НЕУСПЕХ ...`.
- Шаг 6: вывод `total=2 stale=0 last=('api', 0)` — неуспешная проба тоже записана в хранилище.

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
      "probe": {"type": "http", "url": "http://127.0.0.1:8765/health.txt", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.0, "window_days": 30}, "tier": "probe"}
      ]
    }
  ]
}
JSON
cat > "$T/seed_old.py" <<'PY'
import sqlite3, sys, time
c = sqlite3.connect(sys.argv[1])
c.execute("CREATE TABLE IF NOT EXISTS probes (ts INTEGER, service TEXT, ok INTEGER, latency_ms INTEGER)")
c.execute("INSERT INTO probes VALUES (?,?,?,?)", (int(time.time()) - 91*86400, "api", 1, 50))
c.commit(); c.close()
PY
python3 "$T/seed_old.py" "$T/ops/sla/history.db"
cat > "$T/store_check.py" <<'PY'
import sqlite3, sys, time
c = sqlite3.connect(sys.argv[1])
total = c.execute("SELECT COUNT(*) FROM probes").fetchone()[0]
stale = c.execute("SELECT COUNT(*) FROM probes WHERE ts < ?", (int(time.time()) - 90*86400,)).fetchone()[0]
last = c.execute("SELECT service, ok FROM probes ORDER BY ts DESC, rowid DESC LIMIT 1").fetchone()
print(f"total={total} stale={stale} last={last}")
PY
python3 -m http.server 8765 --directory "$T/docroot" >/dev/null 2>&1 &
echo $! > "$T/srv.pid"
sleep 1
```
Примечание: если порт 8765 занят, заменить на любой свободный в budgets.json и команде запуска сервера.
