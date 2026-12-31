Промпт:
Добавить статус presumed_reborn и presumed_amnesiac_reborn ?
Запретить уродам пытаться открыть оригиналы статей в интренете


Нужно обновить промпт, чтобы было удобнее определять план посмертия
Нужно заставить его писать confirem_alive если у персонажа упоминание в +-30 от лет 1495 последнее и срдений срок жизни позволяет жить в 1495
Обработать потеряшку Alvagaerus_Firlthond


Добавить фильр в виде промежутка по попадает ли выбранный промежуток в lifespan персонажа с min_birthdate до конца avg_lifespan
[] сделать максимальный зум 6
[] наезжание камеры при поиске на маркер не работает 
[] когда закрывает на карте боковое меню, то выделение и увлечиение шрифта маркера не уменьшается
[] фильтр богатства отсортировать по возрастанию
[] сделать серые маркеры всегда точками, только если не навестись или не кликнуть (или не результат поиска)
[] если нажать на точку вне зависимости от зума она должна развернутся в маркер (и вернется обратно с закрытием панели)
[] фильты по afterlife_plane и planes_visited
[] фильтр на needs_review
в данный момент поиск не показывает свободающий на 100% или максимально совпадающий результат именно в самом верху
добавить возможность прямо в досье переключать к какой локации привязан персонаж
переделать иконку кулака на карте
иконки на свдоенной точке могут быть не на своем месте (допустим череп справа, а серая полуточка смерти слева)

Промпт для chatgpt для запуска scheduled работы
GitHub 
Используй Размышление / Reasoning режим для грамотного анализа
Используй интеграцию с Github
Текущая версия Промпта Обработки (по которому тебе следует работать, прочитай его перед внесением хоть каких либо изменений на гитхабе): https://github.com/Kvallion/Inhabitants-of-Toril-Dashboard/blob/main/prompt.md
Текущая версия json бд: https://github.com/Kvallion/Inhabitants-of-Toril-Dashboard/blob/main/Toril-Codex-portable/data/Inhabitants-of-Toril.json
А вот партия статей, с которой мы пока работаем: https://github.com/Kvallion/Inhabitants-of-Toril-Dashboard/blob/main/Articles/CharacterArticles1.md

Твоя задача обработать следующий еще не обработанный batch с нечетным batch_id (например 57)  (
Батч это 30 последовательных записей, то есть место где
начинаются заглушки вида
  {
            "wiki_link": "https://forgottenrealms.fandom.com/wiki/Khamathogh",
            "id_name": "Khamathogh",
            "processing_status": "unprocessed"
        },
        {
            "wiki_link": "https://forgottenrealms.fandom.com/wiki/Khamlautas_Iriphar",
            "id_name": "Khamlautas_Iriphar",
            "processing_status": "unprocessed"
        },

и таких хотя бы 30 подряд

Внимательно читай новую версию промпта, там есть изменения с прошлого раза. К слову многие существующие processed записи чем-то могут немного не соответствовать промпту. В твою задачу не входит эти записи править, это сделает другой агент. Используй интернет для уточнения своих выводов по персонажам, которые ты фиксируешь как поля [Inhabitants-of-Toril.json](https://github.com/Kvallion/Inhabitants-of-Toril-Dashboard/blob/main/Toril-Codex-portable/data/Inhabitants-of-Toril.json) .

Если вдруг все записи, статьи на которые есть в [CharacterArticles1.md](https://github.com/Kvallion/Inhabitants-of-Toril-Dashboard/blob/main/Articles/CharacterArticles1.md) уже имеют статус processed, а unprocessed заглушки остались, но о этих персонажах нет статей в [CharacterArticles1.md](https://github.com/Kvallion/Inhabitants-of-Toril-Dashboard/blob/main/Articles/CharacterArticles1.md) попробуй в папке Articles на гитхаб поискать другие md файлы со статьями, если их нет, то твоя работа завершается.  

Да, к слову, если встретишь какую-то пропушенную запись потеряшку вроде Alvagaerus_Firlthond то ее тоже обработай, batch_id ей дай тот же, что у обработанной записи выше (но это только для небольшого количества потеряшек которые затесались между двумя батчами)

в конце работы нужно сделать коммит по [Toril-Codex-portable/data/Inhabitants-of-Toril.json](https://github.com/Kvallion/Inhabitants-of-Toril-Dashboard/blob/main/Toril-Codex-portable/data/Inhabitants-of-Toril.json)  и также тебе не следует менять другие файлы.  

Над файлом на гитхабе ведется работа другими агентами и мной, так что если возникнет проблема с мерджем, если она несерьезная и потенциально не приводит к потере контента, то реши ее сам, сделай новую ветку и коммить результат своей работы туда

