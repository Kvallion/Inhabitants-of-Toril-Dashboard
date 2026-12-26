---
name: commit-large-json-through-github-actions
description: Safely update and commit oversized JSON files to a GitHub repository when the GitHub connector cannot upload the full file because of request payload limits. Uses a temporary GitHub Actions workflow to edit the file on a runner, validates the result, removes the temporary workflow from the final branch state, and merges a one-file PR.
---

# Skill: коммит больших JSON-файлов в GitHub через Actions Runner

## 1. Назначение

**Перед выполнением задачи прочитай корневой файл `AGENT-EXPERIENCE-BOARD.md`.** Сверься с уже описанными новыми проблемами и проверенными решениями. При обнаружении нового повторно полезного опыта добавь короткую заметку по формату доски. Не изменяй её начальный защищённый блок правил без прямого разрешения пользователя.

Используй этот метод, если одновременно выполняются условия:

- JSON-файл слишком большой для надёжной отправки через GitHub-коннектор.
- Операции вроде `update_file`, `create_blob` или создания commit с полным содержимым файла завершаются ошибкой размера запроса, payload limit, HTTP 413 или аналогичной ошибкой.
- Нужно внести изменения в большой JSON, проверить их и доставить результат в `main`.
- Итоговый PR должен содержать только целевой JSON-файл, без временных скриптов и workflow.

**Основной принцип:** не передавай содержимое большого JSON через коннектор. Используй коннектор для GitHub-операций с небольшими объектами — ветки, временного workflow, PR и merge. Сам JSON читай и изменяй непосредственно на GitHub Actions Runner, где файл доступен в обычной файловой системе после `checkout`.

Метод рассчитан на обычный GitHub-репозиторий. Он не требует локального клонирования репозитория в среде агента.

## 2. Жёсткие правила безопасности

1. **Не обновляй `main` напрямую.** Все изменения выполняй в отдельной временной ветке.
2. **Не отправляй полный JSON через GitHub-коннектор.** Не повторяй заведомо неудачные попытки `update_file`, `create_blob`, base64-передачи или создания commit с полным телом файла.
3. **Зафиксируй исходный SHA `main`.** Все изменения должны быть построены поверх конкретного commit SHA.
4. **Не работай с устаревшей копией JSON.** Источником истины является файл, полученный через `checkout` на свежесозданной ветке.
5. **Не выбирай записи только по идентификатору, если в массиве возможны дубликаты.** Всегда проверяй статус и другие критерии отбора на каждой отдельной записи.
6. **Не ослабляй проверки, чтобы заставить workflow завершиться.** Несовпадение ожидаемого количества записей, неверная структура или конфликт должны останавливать выполнение.
7. **Не включай в итоговый PR временные workflow, Python-скрипты, отчёты, артефакты и посторонние файлы.**
8. **Не используй `force push` в `main`.** Не обходи защиту ветки.
9. **Не помещай токены и секреты в исходный код workflow, Python-файл или логи.**
10. **Не считай успешный запуск Actions доказательством успешного merge.** После merge отдельно проверь `main`.

## 3. Когда применять этот метод

Применяй его, если полный JSON не помещается в запрос GitHub-коннектора или обновление файла через коннектор нестабильно.

Не применяй его автоматически для небольших файлов. Для небольшого JSON обычный механизм обновления файла через GitHub API предпочтительнее.

Не используй метод, если:
- нет разрешения на создание веток или PR;
- GitHub Actions отключён политикой репозитория или организации;
- невозможно выдать Runner право записи в отдельную ветку;
- нет способа проверить итоговый JSON;
- ветка `main` уже изменилась после подготовки исходной версии, а безопасно пересобрать изменения с нового baseline невозможно.

## 4. Подготовка: получить актуальный baseline

Перед созданием ветки:

1. Получи актуальное состояние репозитория.
2. Определи точное имя целевого JSON-файла.
3. Получи текущий HEAD `main`.
4. Сохрани SHA этого commit как `BASE_SHA`.
5. Зафиксируй текущий blob SHA целевого JSON.
6. Установи размер файла.
7. Прочитай инструкции проекта и структуру данных, прежде чем писать преобразование.

Для репозитория `Kvallion/Inhabitants-of-Toril-Dashboard` целевой путь:

`Toril-Codex-portable/data/Inhabitants-of-Toril.json`

Запиши параметры операции в рабочий план:

```text
REPOSITORY = Kvallion/Inhabitants-of-Toril-Dashboard
BASE_BRANCH = main
BASE_SHA = <полный SHA текущего main>
JSON_PATH = Toril-Codex-portable/data/Inhabitants-of-Toril.json
JSON_BASE_BLOB_SHA = <blob SHA исходного JSON>
WORK_BRANCH = <уникальное имя временной ветки>
WORKFLOW_PATH = .github/workflows/temporary-large-json-update.yml
```

### Обязательные проверки baseline

До начала изменений проверь:

- файл существует в `BASE_SHA`;
- размер соответствует ожидаемому файлу, а не случайно выбранной копии;
- JSON читается и разбирается;
- структура соответствует ожидаемой схеме;
- исходная ветка действительно `main`;
- рабочая ветка ещё не содержит чужих изменений;
- исходный commit SHA записан без сокращения.

**Не создавай ветку от локально запомненного или ранее использованного SHA, не проверив текущий `main`.**

Если `main` изменился между чтением JSON и созданием ветки, перечитай актуальный файл и повтори подготовку.

## 5. Спланировать изменения до запуска Runner

До создания workflow агент должен точно определить, что именно будет изменено.

Для задач с массивом записей составь явный план:

```text
Target batch A:
  expected count: <N>
  array positions: <start..end>
  allowed statuses: processed

Target batch B:
  expected count: <N>
  array positions: <start..end>
  allowed statuses: processed

Target batch C:
  expected count: <N>
  array positions: <start..end>
  allowed statuses: processed
```

Значения выше — шаблон, их необходимо заново определить по текущему JSON. Не переносить индексы из старой версии файла без проверки.

### Безопасный отбор записей

Если в массиве встречаются одинаковые `id_name`, не делай так:

```python
target_ids = {record["id_name"] for record in selected_records}

for record in all_records:
    if record.get("id_name") in target_ids:
        process(record)
```

Такой код может обработать и другую запись с тем же идентификатором, включая `unprocessed` placeholder.

Используй проверку непосредственно на каждой записи:

```python
selected = []

for index, record in enumerate(records):
    if (
        record.get("processing_status") == "processed"
        and record.get("batch_id") in target_batch_ids
    ):
        selected.append((index, record))
```

Затем обязательно проверь:

- количество выбранных записей по каждому batch;
- ожидаемые позиции в массиве;
- отсутствие `needs_review` среди выбранных;
- отсутствие `unprocessed` среди выбранных;
- отсутствие повторной обработки записи из-за дублирующегося `id_name`.

Если задача требует строго определённого диапазона индексов, проверь и диапазон, и статус. Само совпадение индекса недостаточно.

### Разделение отбора и изменения

Сначала сформируй и проверь список выбранных записей. Только после успешных проверок запускай преобразование.

Не объединяй в одном условии неявную логику выбора, изменения и добавления новых записей: это затрудняет поиск ошибки и повышает риск затронуть лишние элементы.

## 6. Создать отдельную ветку

Создай уникальную ветку от актуального `main`.

Рекомендуемый формат:

```text
large-json-update-<scope>-<YYYYMMDD>
```

Например:

```text
places-enrichment-53-55-20261226
```

Ветка должна быть создана именно от зафиксированного `BASE_SHA`.

После создания проверь:

- branch существует;
- её начальный commit совпадает с `BASE_SHA`;
- она не содержит изменений из старой незавершённой операции;
- имя ветки используется во всех следующих шагах без расхождений.

Не переиспользуй ветку после неудачной попытки, если не можешь однозначно определить её состояние. При сомнении создай новую ветку от свежего `main`.

## 7. Подготовить временный GitHub Actions workflow

Добавь небольшой файл:

```text
.github/workflows/temporary-large-json-update.yml
```

Это небольшой YAML-файл, поэтому его можно создать через GitHub-коннектор. Сам JSON через коннектор не передавай.

### Важное ограничение `workflow_dispatch`

GitHub требует, чтобы workflow с `workflow_dispatch` существовал в default branch, чтобы событие могло быть запущено первоначально. После того как workflow хотя бы один раз выполнился, его можно запускать через API или GitHub CLI на другой ветке.

Поэтому для workflow, который впервые создаётся только во временной ветке, **не полагайся исключительно на кнопку `Run workflow` или `workflow_dispatch`**.

Для временного workflow используй `push`, ограниченный точным именем рабочей ветки. Commit, добавляющий YAML-файл в эту ветку, запустит workflow. При необходимости добавь `workflow_dispatch` для повторных ручных запусков после того, как workflow уже доступен для dispatch.

Пример:

```yaml
name: temporary-large-json-update

on:
  push:
    branches:
      - places-enrichment-53-55-20261226
    paths:
      - .github/workflows/temporary-large-json-update.yml

  workflow_dispatch:

permissions:
  contents: write

jobs:
  update:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout working branch
        uses: actions/checkout@v7
        with:
          ref: ${{ github.ref }}
          fetch-depth: 0

      - name: Set up Python
        uses: actions/setup-python@v7
        with:
          python-version: "3.12"

      - name: Verify branch and baseline
        env:
          BASE_SHA: "<FULL_BASE_SHA>"
          JSON_PATH: "Toril-Codex-portable/data/Inhabitants-of-Toril.json"
        run: |
          set -euo pipefail

          test "$GITHUB_REF_TYPE" = "branch"
          test "$(git branch --show-current)" = "$GITHUB_REF_NAME"

          git cat-file -e "$BASE_SHA^{commit}"
          test -f "$JSON_PATH"

          echo "Branch: $GITHUB_REF_NAME"
          echo "Base: $BASE_SHA"
          wc -c "$JSON_PATH"

      - name: Enrich JSON
        env:
          BASE_SHA: "<FULL_BASE_SHA>"
          JSON_PATH: "Toril-Codex-portable/data/Inhabitants-of-Toril.json"
        run: |
          set -euo pipefail

          python - <<'PY'
          import json
          import os
          import pathlib
          import subprocess

          json_path = pathlib.Path(os.environ["JSON_PATH"])
          base_sha = os.environ["BASE_SHA"]

          baseline_bytes = subprocess.run(
              ["git", "show", f"{base_sha}:{json_path.as_posix()}"],
              check=True,
              capture_output=True,
          ).stdout

          baseline = json.loads(baseline_bytes.decode("utf-8"))

          original_text = json_path.read_text(encoding="utf-8")
          document = json.loads(original_text)

          # ----------------------------------------------------
          # TASK-SPECIFIC TRANSFORMATION
          #
          # 1. Check the exact target records.
          # 2. Verify status and batch membership.
          # 3. Apply only explicitly authorized changes.
          # 4. Make the transformation deterministic/idempotent.
          # 5. Validate all references and related records.
          # 6. Compare against baseline to detect out-of-scope edits.
          # ----------------------------------------------------

          # Replace this section with the actual transformation.
          # Do not silently skip failed assertions.

          # Example:
          # assert isinstance(document, dict)
          # assert isinstance(document.get("characters"), list)

          # Use the actual formatting conventions of the source file.
          serialized = json.dumps(
              document,
              ensure_ascii=False,
              indent=2,
          ) + "\n"

          # Verify that the result remains valid JSON before writing.
          json.loads(serialized)

          json_path.write_text(serialized, encoding="utf-8")

          print(f"JSON validated: {json_path}")
          print(f"Baseline loaded from: {base_sha}")
          PY

      - name: Validate, remove temporary workflow, commit and push
        env:
          BASE_SHA: "<FULL_BASE_SHA>"
          JSON_PATH: "Toril-Codex-portable/data/Inhabitants-of-Toril.json"
          WORKFLOW_PATH: ".github/workflows/temporary-large-json-update.yml"
        run: |
          set -euo pipefail

          python - "$JSON_PATH" <<'PY'
          import json
          import pathlib
          import sys

          path = pathlib.Path(sys.argv[1])
          with path.open("r", encoding="utf-8") as file:
              json.load(file)

          print("JSON syntax validation passed.")
          PY

          git diff --check

          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

          # Delete the temporary workflow from the final branch tree.
          git rm -f -- "$WORKFLOW_PATH"

          # Stage only the target JSON.
          git add -- "$JSON_PATH"

          git diff --cached --check

          git commit -m "Update large JSON data"

          # The net branch diff against BASE_SHA must contain
          # exactly one path: the target JSON file.
          changed_files="$(git diff --name-only "$BASE_SHA"...HEAD)"
          printf '%s\n' "$changed_files"

          test "$changed_files" = "$JSON_PATH"

          git diff --check "$BASE_SHA"...HEAD

          # Push only to the temporary branch.
          git push origin "HEAD:${GITHUB_REF_NAME}"
```

### Важные замечания к шаблону

- Замени branch name на фактическое имя ветки.
- Замени `BASE_SHA` на полный SHA, от которого создана ветка.
- Проверь точный путь к JSON.
- Вставь реальное преобразование вместо блока `TASK-SPECIFIC TRANSFORMATION`.
- Проверь форматирование исходного JSON. `indent=2` — только пример. Если файл использует другой отступ или формат, сохрани именно его.
- Не добавляй в `git add` весь репозиторий.
- Не удаляй другие workflow-файлы.
- Если workflow-файл называется иначе, используй одно и то же имя во всех его упоминаниях.
- Не помещай полный JSON в YAML или в параметры запуска workflow.

`actions/checkout` должен сохранять учётные данные для последующего `git push`. Не отключай `persist-credentials`, если не настроен другой способ аутентификации.

## 8. Почему Python запускается именно через heredoc

Внутри YAML нужно передавать Python-код оболочке как содержимое here-document:

```bash
python - <<'PY'
# Python code
PY
```

Весь Python-код должен находиться между начальным и конечным маркерами.

Маркер `PY` в конце должен быть на корректном уровне отступа относительно shell-команд внутри YAML-блока. YAML сначала удаляет общий отступ блока, после чего shell должен получить корректный heredoc.

**Не допускай ситуации, когда Python-код случайно оказывается непосредственно в `run: |` без команды `python`.** Тогда Bash попытается интерпретировать Python-синтаксис как shell-команды.

Для сложной трансформации допустимо временно добавить отдельный `.py`-файл, выполнить его на Runner и удалить до финального commit. Но его отсутствие в итоговом PR обязательно проверить.

## 9. Требования к Python-преобразованию

Python-скрипт должен работать детерминированно. При одинаковом baseline и одинаковых параметрах он должен давать одинаковый результат.

### Чтение и запись

Используй UTF-8:

```python
document = json.loads(path.read_text(encoding="utf-8"))
```

Записывай JSON с сохранением Unicode:

```python
serialized = json.dumps(
    document,
    ensure_ascii=False,
    indent=2,
) + "\n"

json.loads(serialized)
path.write_text(serialized, encoding="utf-8")
```

Перед использованием этого шаблона проверь исходный формат файла. Не меняй форматирование, сортировку ключей, структуру верхнего уровня или порядок массивов без необходимости.

### Идемпотентность

Повторный запуск не должен:
- дублировать новые записи;
- повторно добавлять те же `place_refs`;
- создавать одинаковые place ID;
- повторно добавлять значения в массивы aliases/observed names;
- затирать уже заполненные поля новыми значениями;
- переобрабатывать записи, которые не относятся к целевой выборке.

Перед добавлением проверяй, существует ли уже соответствующая запись. Для ссылок проверяй комбинацию идентификатора места и типа связи, а не только название.

### Не перезаписывай существующие данные без причины

Если задача разрешает заполнить отсутствующее поле, используй проверку отсутствия или `null`, а не безусловную замену.

Например, для заполнения отсутствующего значения:

```python
if record.get("historical_period") is None:
    record["historical_period"] = inferred_value
```

Если исходное значение уже содержательно заполнено, не заменяй его только потому, что новая формулировка кажется лучше.

### Проверка выхода за scope

До записи сравни baseline и изменённый документ.

Проверь, что:
- изменены только целевые записи;
- изменены только разрешённые поля;
- не изменены нецелевые записи;
- не затронуты `unprocessed` placeholders;
- не затронуты записи со статусом `needs_review`, если они исключены из задания;
- не изменены посторонние разделы JSON;
- не изменены поля, явно исключённые заданием.

Для этого желательно реализовать отдельную функцию `validate_delta(baseline, updated)`, которая проверяет разрешённые пути изменений. Не ограничивайся проверкой количества изменённых строк в Git diff.

## 10. Доменные проверки для `Inhabitants-of-Toril.json`

Если задача связана с обогащением мест и географии, применяй дополнительные проверки.

### Персонажи

Проверь:
- каждая выбранная запись имеет `processing_status == "processed"`;
- `batch_id` входит в заданный список;
- количество записей по каждому batch совпадает с ожидаемым;
- `needs_review` и `unprocessed` не затронуты;
- записи с одинаковым `id_name` не привели к обработке посторонних записей.

### Place records

Проверь:
- все новые `place_refs` указывают на существующие place ID;
- идентификаторы мест уникальны;
- нормализованные названия новых мест не дублируют существующие без обоснованного alias;
- связи не создаются для объектов, которые не являются местами;
- тип связи (`mentioned`, `homeland`, `personal_base`, `map_anchor` и другие) соответствует основанию;
- существующие данные места не теряются при обогащении.

### Геоданные

Если задание не разрешает geojson или geo-match:

- не меняй geojson;
- не запускай геосопоставление;
- не изменяй существующие geo-match без прямого указания;
- новые места оставляй в статусе `pending`, если именно это предписывает проект;
- проверяй, что действие не добавило случайные геометрии или координаты.

### Исторические и посмертные поля

Для `historical_period`, `afterlife_plane`, `personal_base_location` и `most_likely_location` проверяй основания заполнения отдельно.

- Не подставляй предположение как установленный факт.
- Не заполняй поле только ради отсутствия `null`.
- Не перезаписывай уже заполненные значения без предусмотренного scope.
- Если поле остаётся `null`, при необходимости сохрани объяснение в предусмотренном поле заметок.

## 11. Проверить результат на Runner до commit

Минимальные проверки перед фиксацией:

1. JSON успешно разбирается через `json.load`.
2. Верхнеуровневая структура соответствует ожидаемой.
3. Количество обработанных записей совпадает с планом.
4. Все новые ссылки разрешаются в существующие записи.
5. Нет новых повторяющихся ID.
6. Нет неожиданных повторяющихся нормализованных названий.
7. Нет изменений в исключённых статусах.
8. Нет изменений вне разрешённых полей.
9. `git diff --check` не сообщает об ошибках.
10. В итоговом сравнении с `BASE_SHA` изменён только целевой JSON.

Не выводи весь файл в Actions log. Для проверки используй Python-assertions, краткую статистику и перечень изменённых путей.

В лог достаточно вывести:

```text
JSON parse: PASS
Target records: PASS
Reference validation: PASS
Duplicate ID validation: PASS
Out-of-scope validation: PASS
Geo data untouched: PASS
Temporary workflow removal: PASS
Changed paths: Toril-Codex-portable/data/Inhabitants-of-Toril.json
```

Фактические числа выбранных записей, добавленных связей и новых places также полезно вывести, но не полный JSON и не полный diff.

## 12. Удаление временного workflow

Удаляй временный workflow **после того, как он использован для выполнения задачи, но до финального commit в рабочей ветке**.

В приведённом шаблоне это выполняется командой:

```bash
git rm -f -- "$WORKFLOW_PATH"
```

Сам workflow продолжит выполняться, даже если его файл удалён из рабочей копии во время текущего запуска.

После удаления проверь итоговое состояние ветки относительно `BASE_SHA`:

```bash
git diff --name-only "$BASE_SHA"...HEAD
```

Результат должен содержать только целевой JSON.

Это принципиально: временный workflow может присутствовать в промежуточном commit ветки, но его не должно быть в конечном дереве ветки и в net diff PR.

Не путай:
- список файлов в истории отдельных commits;
- список файлов в итоговом сравнении ветки с `main`.

Для требования «в PR только JSON» важен итоговый diff относительно базовой ветки.

## 13. Запуск и мониторинг GitHub Actions

После добавления временного workflow:

1. Проверь, что YAML находится в `.github/workflows/`.
2. Убедись, что commit с workflow попал в нужную временную ветку.
3. Проверь вкладку Actions.
4. Найди запуск по имени workflow и имени рабочей ветки.
5. Дождись завершения именно этого run.
6. Проверь итоговый статус всего workflow, а не только отдельного шага.
7. Если запуск неуспешен, прочитай логи конкретного упавшего job и шага.

Записывай идентификаторы:

```text
WORK_BRANCH = <branch>
WORKFLOW_RUN_ID = <run id>
WORKFLOW_JOB_ID = <job id>
RUN_CONCLUSION = <success/failure>
```

Не считай наличие commit в ветке достаточным доказательством успешного выполнения всех проверок. Проверь отчёт workflow и итоговый Git diff.

### Если workflow не запустился

Проверь по порядку:

1. файл workflow действительно закоммичен;
2. путь находится внутри `.github/workflows/`;
3. синтаксис YAML валиден;
4. trigger соответствует способу запуска;
5. branch filter совпадает с именем ветки;
6. `paths` содержит путь самого workflow-файла;
7. GitHub Actions включён для репозитория;
8. commit, добавивший workflow, был создан не `GITHUB_TOKEN` другого workflow, если рассчитываешь на запуск через `push`.

События `push`, созданные с использованием `GITHUB_TOKEN` внутри workflow, обычно не запускают новый workflow run. Это защита от бесконечных циклов автоматизации. Не строй цепочку действий, которая зависит от автоматического повторного запуска после такого push.

## 14. Работа с ошибками

### Ошибка размера запроса / payload limit / HTTP 413

**Причина:** коннектор пытается передать слишком большой JSON в GitHub API.

**Действие:**
- прекрати попытки обновить файл через `update_file` или `create_blob`;
- не разбивай JSON на base64-блоки без необходимости;
- не передавай содержимое файла в аргументах другого connector-вызова;
- перенеси редактирование на Actions Runner;
- используй GitHub-коннектор только для небольших операций управления.

Повторять ту же неудачную передачу с незначительно изменённым payload не нужно.

### Python-код интерпретируется Bash

**Причина:** пропущена команда `python - <<'PY'` или нарушена структура heredoc.

**Действие:**
- проверь первую строку блока;
- убедись, что весь Python-код находится до закрывающего `PY`;
- проверь отступы YAML и shell-блока;
- не вставляй Python-команды непосредственно на уровень Bash.

### `IndentationError` в Python

**Причина:** нарушены отступы при вложении скрипта в YAML.

**Действие:**
- проверь блоки `if`, `for`, `def`, `try`;
- сохрани одинаковую ширину отступов;
- при сложном скрипте вынеси его во временный `.py`-файл;
- запускай `python -m py_compile` до выполнения преобразования;
- удаляй временный `.py`-файл до формирования итогового PR.

Не исправляй такую ошибку случайным изменением отступов в нескольких местах, не проверив структуру всего блока.

### Выбрано слишком много или слишком мало записей

**Причина:** неправильная выборка, устаревшие индексы или повторяющиеся идентификаторы.

**Действие:**
- останови workflow до записи файла;
- заново вычисли выборку из текущего JSON;
- проверяй `processing_status` на каждой записи;
- проверяй `batch_id`;
- сверь количество записей и позиции;
- не используй глобальный набор `id_name` для последующего изменения всех совпадений.

Не отключай assertion о количестве записей, чтобы продолжить обработку.

### Python завершился ошибкой после частичной обработки

**Причина:** ошибка в преобразовании или проверке.

**Действие:**
- изучи лог конкретного шага;
- проверь состояние ветки и её HEAD;
- выясни, был ли уже создан commit и отправлен ли он в remote;
- если JSON не был закоммичен, исправь скрипт и повтори запуск;
- если commit уже отправлен, сначала сравни ветку с baseline и убедись, что повторный запуск не создаст дубликаты.

Не считай повторный запуск безопасным автоматически. Он должен быть идемпотентным.

### В Git diff изменился почти весь JSON

**Возможные причины:**
- изменился отступ;
- изменился формат переносов строк;
- изменился порядок ключей;
- сериализация экранирует Unicode;
- изменена структура или порядок массива;
- исходный файл был отформатирован иначе.

**Действие:**
- сравни первые строки исходного и нового файла;
- проверь `git diff --numstat`;
- проверь `ensure_ascii=False`;
- проверь `indent`;
- проверь окончание файла и тип переносов строк;
- убедись, что не применяется `sort_keys=True`, если исходная структура сохраняла порядок ключей.

Большой diff сам по себе не доказывает ошибку, но его причина должна быть понятна до PR.

### `git push` отклонён

Проверь:

- `permissions: contents: write`;
- настройки GitHub Actions в репозитории и организации;
- право `GITHUB_TOKEN` на запись;
- отсутствие запрета на push в эту временную ветку;
- корректность branch name;
- корректность credentials, сохранённых `actions/checkout`;
- не была ли ветка удалена или изменена параллельно.

Если политика организации запрещает запись через `GITHUB_TOKEN`, не обходи её скрытым токеном в коде. Используй только одобренный владельцем репозитория способ аутентификации и храни секрет в GitHub Actions Secrets.

Не переключай push на `main`.

### `main` изменился после создания рабочей ветки

**Не продолжай автоматически от старого baseline.**

Сначала сравни актуальный `main` с `BASE_SHA`.

Если `main` изменился:
- останови публикацию PR;
- проверь, касается ли изменение того же JSON;
- если касается целевого файла, создай новую ветку от текущего `main`;
- заново примени преобразование к свежему JSON;
- повтори все проверки.

Не заменяй свежий файл содержимым старого baseline и не делай force push, чтобы «сохранить» старую ветку.

### Workflow завершился успешно, но в PR появился лишний файл

Не выполняй merge.

Сначала:
- проверь net diff ветки относительно `main`;
- удали лишний файл;
- убедись, что удалён временный workflow;
- повторно проверь список изменённых файлов;
- только затем создавай или обновляй PR.

## 15. Создать Pull Request

После успешного workflow:

1. Получи актуальный HEAD рабочей ветки.
2. Сравни рабочую ветку с исходным `BASE_SHA`.
3. Убедись, что файл workflow отсутствует в net diff.
4. Убедись, что изменён ровно один файл.
5. Проверь статистику diff и финальное содержимое JSON.
6. Создай PR из временной ветки в `main`.

Рекомендуемый формат PR:

```text
Title:
Enrich <scope> in large JSON dataset

Body:
## Scope
<что именно обработано>

## Validation
- JSON syntax: passed
- Selection counts: passed
- Reference integrity: passed
- Duplicate checks: passed
- Out-of-scope changes: none
- Temporary workflow removed: yes
- Changed files: 1

## Base
<BASE_SHA>

## Result
<commit SHA рабочей ветки>
```

### Критерии перед merge

PR должен соответствовать всем условиям:

- base branch — `main`;
- head branch — ожидаемая временная ветка;
- `changed_files == 1`;
- единственный изменённый путь — целевой JSON;
- `mergeable == true`;
- `mergeable_state` не указывает на конфликт;
- Actions завершились успешно;
- нет неожиданных изменений;
- нет workflow-файла или временного скрипта;
- нет непроверенных изменений в JSON.

Если PR показывает конфликт, не выполняй merge. Пересобери изменения поверх актуального `main` либо разреши конфликт с повторной полной проверкой JSON.

## 16. Merge

Используй **Squash Merge**, если задача должна войти в `main` как один логический commit с чистым итоговым diff.

Не выполняй merge, пока все критерии из предыдущего раздела не выполнены.

После успешной операции сохрани:

```text
PR_NUMBER = <number>
PR_MERGED = true
MERGE_COMMIT_SHA = <sha>
```

Не считай успешный HTTP-ответ достаточным: запроси состояние PR повторно и проверь, что:
- PR закрыт;
- `merged == true`;
- SHA merge commit соответствует ожидаемому.

## 17. Обязательная проверка после merge

После merge заново прочитай состояние `main`.

Проверь:

1. `main` указывает на ожидаемый merge commit.
2. Целевой JSON существует в `main`.
3. Файл разбирается как JSON.
4. Blob SHA в `main` совпадает с blob SHA проверенной версии из рабочей ветки.
5. Изменённый файл соответствует ожидаемому результату.
6. Количество обработанных записей и созданных ссылок совпадает с отчётом.
7. Новые ссылки разрешаются.
8. Нет дублирующихся идентификаторов.
9. Нет неожиданных изменений в нецелевых записях.
10. Сравнение baseline с итоговым `main` показывает только целевой JSON.

Для последнего пункта проверяй именно список изменённых путей относительно исходного baseline, а не только список файлов внутри последнего commit.

Ожидаемая форма результата:

```text
Main HEAD: <MERGE_COMMIT_SHA>
JSON blob: <EXPECTED_BLOB_SHA>
JSON parse: PASS
Target data checks: PASS
Reference checks: PASS
Duplicate checks: PASS
Out-of-scope checks: PASS
Changed files vs baseline: 1
Changed path: <JSON_PATH>
```

Если проверка после merge не проходит, не сообщай об успешном выполнении только на основании того, что PR был закрыт.

## 18. Очистка временных веток

Временный workflow должен быть удалён из итогового дерева PR до merge.

Удаление временной ветки после merge — отдельная необязательная операция. Выполняй её только при наличии соответствующего инструмента и если ветка больше не нужна для аудита.

Не заявляй, что ветка удалена, если это не было подтверждено отдельной проверкой.

Не удаляй `main`, не удаляй исходные файлы и не очищай чужие рабочие ветки.

## 19. Особенность `GITHUB_TOKEN`

Для push из workflow требуется:

```yaml
permissions:
  contents: write
```

GitHub позволяет ограничивать права `GITHUB_TOKEN` настройками репозитория и организации. Поэтому одного YAML-разрешения может быть недостаточно.

Проверь политику репозитория, если push получает отказ.

Не выдавай workflow дополнительные права без необходимости. Если PR создаётся отдельным GitHub-коннектором, workflow не нужны права `pull-requests: write`.

Также помни: push, сделанный самим workflow с помощью `GITHUB_TOKEN`, не следует использовать как способ запустить вторую автоматизацию. Для такого сценария нужен отдельный осознанно настроенный dispatch-механизм.

## 20. Критерий завершения задачи

Считай задачу завершённой только после подтверждения всех пунктов:

- [ ] Большой JSON изменён на GitHub Actions Runner, а не загружен через connector payload.
- [ ] Исходный `BASE_SHA` записан.
- [ ] Рабочая ветка создана от правильного baseline.
- [ ] Выборка записей прошла проверки количества, статуса и принадлежности к batch.
- [ ] Все разрешённые изменения внесены.
- [ ] JSON успешно разбирается.
- [ ] Проверки ссылок, ID и дубликатов пройдены.
- [ ] Изменения вне scope отсутствуют.
- [ ] Временный workflow удалён из итогового дерева ветки.
- [ ] Net diff PR содержит ровно один файл.
- [ ] PR направлен в `main`.
- [ ] PR проверен на конфликты и успешно прошёл mergeability check.
- [ ] Выполнен Squash Merge.
- [ ] PR повторно проверен: `closed` и `merged == true`.
- [ ] Итоговый JSON в `main` повторно проверен.
- [ ] Baseline-to-main diff содержит только целевой JSON.

Если хотя бы один обязательный пункт не подтверждён, задача остаётся незавершённой.

## 21. Практические выводы из предыдущего запуска

Следующие ошибки уже встречались при работе с большим JSON и должны учитываться при новых запусках:

1. **Python-код попал в Bash.** Исправление — запускать Python через полноценный heredoc `python - <<'PY'`.
2. **В выборку попали дублирующие placeholder-записи.** Причина — идентификатор персонажа использовался без проверки статуса каждой записи. Исправление — отбор по `processing_status == "processed"` и нужному `batch_id`, а затем проверка ожидаемого количества.
3. **Python получил `IndentationError`.** Исправление — проверить вложенные блоки и отступы до повторного запуска; сложный скрипт при необходимости вынести во временный файл.
4. **Большой JSON нельзя было надёжно отправить через GitHub-коннектор.** Исправление — редактировать файл в локальной файловой системе GitHub Actions Runner.
5. **Временный workflow не должен попасть в итоговый PR.** Исправление — удалить его до финального commit и проверить net diff относительно baseline.

## 22. Источники GitHub

При необходимости сверяй поведение и версии с официальной документацией:

- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [Events that trigger workflows — workflow_dispatch](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [Triggering a workflow](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)
- [actions/checkout releases](https://github.com/actions/checkout/releases)
- [actions/setup-python releases](https://github.com/actions/setup-python/releases)

**Итоговый принцип:** большой JSON обрабатывается на Runner, а не передаётся через GitHub-коннектор. Runner получает актуальную ветку, проверяет baseline, изменяет файл локально, валидирует результат, удаляет временные служебные файлы и отправляет commit только в рабочую ветку. В `main` изменения попадают через проверенный PR с одним целевым JSON-файлом.