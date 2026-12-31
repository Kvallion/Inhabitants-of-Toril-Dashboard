# Кодекс персонажей Торила — портативная версия

Каталог-дашборд персонажей вселенной Forgotten Realms. Работает офлайн, для
запуска нужен только node **или** python3 — ничего устанавливать не надо.

## Структура

    data/Inhabitants-of-Toril.json   исходные данные — редактируйте этот файл
    data/i18n/prose.ru.json          русские переводы биографий (тоже исходник)
    scripts/build.mjs, build.py      генераторы dist/data (дают одинаковый вывод)
    scripts/map-data.*, scripts/ids.*  привязка мест/персонажей и разбор id (нужны генераторам)
    scripts/build-ui.json            словари интерфейса EN/RU
    build.sh                         пересборка данных (node или python3)
    dist/                            готовый сайт (dist/data генерируется build.sh)
    start.sh                         запуск сервера

## Цикл обновления данных

    1. Отредактируйте data/Inhabitants-of-Toril.json
       (для попадания в каталог нужен "processing_status": "processed";
        новые записи добавляются как элементы массива characters)
    2. ./build.sh
    3. ./start.sh           # http://localhost:3000

Формат записи — все поля как в исходном JSON (id_name, name, aliases, race,
subrace, entity_type, nationality, gender, entity_description, birth_date,
death_date, locations, homeland, important_locations, active_regions,
planes_visited, deities, class_level, abilities, signature_items, factions,
affiliations, relationships, personality, narrative_role, notable_actions,
social_influence, military_influence, magical_influence, knowledge_domains,
campaign_hooks, dm_utility, processing_status, birth_year_min, birth_year_max,
max_estimated_lifespan, status, last_confirmed_alive_dr, active_period, classes,
professions, is_spellcaster, actual_alignment, stated_alignment,
afterlife_destination, motivations, potential_quest_giver, potential_antagonist,
potential_ally, power_tier, domination_level, wealth_level, story_summary,
source_type, avg_estimated_lifespan, actual_alignment_confidence,
spellplague_outcome, spellplague_outcome_confidence, wiki_paragraph_count,
wiki_link).

id_name — «wiki-стиль»: латиница, слова через `_`, апострофы и спецсимволы —
в виде `%27` (как в URL). Пример: `Al%27chaia`, `Aasim_(Sword_Coast)`.
Чтобы русский текст попадал в поиск и отображался в досье — впишите перевод
в data/i18n/prose.ru.json под ключом id_name (поля name, narrative_role,
entity_description, story_summary, homeland и т.п.).

## Запуск

    ./start.sh               # http://localhost:3000 (PORT=... для другого порта)

или напрямую:

    PORT=3000 node server.mjs
    PORT=3000 python3 server.py

Прямые ссылки на досье `/c/Имя` работают на обоих серверах.
Смена языка — кнопка EN/RU (сохраняется в localStorage).

## Привязка персонажей к местам (карта)

Генератор собирает карту из полей мест (most_likely_location →
personal_base_location → homeland → important_locations → active_regions →
locations; первое место, у которого есть геометрия в data/gis) и пишет:

    dist/data/map/places.json       места (id, name, kind, lon/lat, charIds, method)
    dist/data/map/characters.json   {id_name: id места} — ровно одно место на персонажа
    dist/data/index.json            в каждой строке поле boundPlace (id места или null)

Учитываются только персонажи в статусах confirmed_alive, presumed_alive,
undead, imprisoned. `boundPlace` питает фильтр «Привязка к месту» в каталоге,
изумрудную подсветку места в досье и мини-карту.

## Без сервера

Откройте dist/index.html в браузере напрямую — но тогда без сервера не
работают прямые ссылки и загрузка данных (браузер запрещает fetch локальных
файлов); для полного режима используйте start.sh.
