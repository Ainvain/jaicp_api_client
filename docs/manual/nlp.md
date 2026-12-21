# NLP Direct API

`NlpDirectClient` работает с NLP Direct API проекта: интенты, сущности,
словарь опечаток, обучение, разбор фраз и импорт/экспорт NLU-данных. Токен
передаётся в пути запроса (`/cailapub/api/caila/p/{token}/...`) и не
смешивается с Bearer-токеном публичного API.

Токен — UUID. Его можно получить через веб-сессию (`WebClient.nlp_token`) или
задать вручную. Базовый URL берётся из `config.base_url`; для нестандартной
маршрутизации используйте
`NlpDirectClient.from_transport(transport, token=token)`.

```python
import asyncio
import logging
import os
from jaicp_api_client import (
    EntityRecordInput,
    IntentCreate,
    IntentUpdate,
    JaicpConfig,
    NamedEntityCreate,
    NlpDirectClient,
    PhraseMarkup,
    WebClient,
    WebSessionAuth,
)

# httpx на уровне INFO пишет полный URL с токеном — поднимите логгер.
logging.getLogger("httpx").setLevel(logging.WARNING)

async def main() -> None:
    config = JaicpConfig.from_env()
    web_auth = WebSessionAuth(
        os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"]
    )
    async with WebClient(config=config, auth=web_auth) as web:
        # get читает или выпускает токен; create ротирует, delete отзывает.
        token = await web.nlp_token.get("demo-project")

    async with NlpDirectClient(config=config, token=token) as nlp:
        entity = await nlp.entities.create(
            NamedEntityCreate(name="menu", type="dictionary")
        )
        await nlp.entities.create_record(
            entity.id,
            EntityRecordInput(type="synonyms", rule=["пицца", "пиццы"], value="pizza"),
        )
        intent = await nlp.intents.create(
            IntentCreate(
                path="/order",
                phrases=[PhraseMarkup(text="заказать пиццу")],
                answer="Готовим заказ",
            )
        )
        await nlp.intents.update(intent.id, IntentUpdate(answer="Заказ принят"))
        await nlp.training.train(incremental=False)
        await nlp.training.wait_for_training(timeout=60, poll_interval=1.0)
        result = await nlp.inference.simple_inference("заказать пиццу")
        assert result.intent is not None and result.intent.path == "/order"

asyncio.run(main())
```

## Сервисы

- `intents`: `list`, `get`, `get_by_paths`, `search`, `create`, `update`,
  `delete`, `delete_by_paths`, `export_file`, `import_file`. Интент задаётся
  `IntentCreate` (обязателен `path`) с фразами `PhraseMarkup`, паттернами,
  слотами, ответом и правилами классификации. `import_file` принимает байты
  файла или список интентов; стратегия (`overwrite`, `merge`, `unresolved`,
  `cleanwrite`, `skipwrite`) зависит от задачи импорта.
- `entities`: `list`, `get`, `get_by_name`, `get_by_names`, `all_names`,
  `create`, `update`, `delete`, `delete_by_names`; записи словарей —
  `list_records`, `create_record`, `update_record`, `delete_records`,
  `replace_records`, `upload_records_csv` и варианты `*_by_name`. Тип
  сущности — `dictionary` или `annotation`; запись словаря — `pattern` или
  `synonyms`. Системные сущности (`NluSystemEntity`) приходят в
  `NluProjectData.system_entities` при экспорте; методами `EntitiesService`
  они не управляются.
- `training`: `train(incremental=...)`, `status()` и
  `wait_for_training(timeout=..., poll_interval=...)`. Ожидание не встроено в
  `train()`. `wait_for_training` опрашивает статус, возвращает `READY` или
  `NONE` и поднимает `NlpTrainingError` при `FAILED` или таймауте;
  `exc.last_error` содержит ошибку, но не попадает в `str(exc)`.
- `inference`: `markup`, `inference`, `simple_inference`,
  `inference_multiple`, `analyze`, `entities_lookup`, `conform`, `inflect`,
  `detect_language`. `client_id` передаётся туда, где его ждёт платформа: в
  query у `entities_lookup`, `simple_inference`, `list_records*` и
  `delete_records*`; в теле у `InferenceRequest`, `create_record`,
  `update_record`, `replace_records` и их `*_by_name`-вариантов, а у `analyze`
  — внутри `data.client_id`. У `inference_multiple` поля `clientId` нет.
- `speller`: `get()` и `upload(entries)` — словарь исправления опечаток.
- `project`: `export()` возвращает `NluProjectData`, `import_data(data)`
  заменяет NLU-данные проекта.

## Обновление и конкурентность

`intents.update` и `entities.update` работают по схеме read-merge-write:
читают объект, накладывают переданные поля и отправляют полное тело с `id`.
Read-only поля ответа (`shared`, `hidden`, `itemsCount`) и неизвестные поля
не отправляются. Между чтением и записью возможна гонка «последний пишущий
побеждает»; если объект успели удалить, поднимается `NotFoundError`.
Рекурсивное обновление интента на платформе — полная замена, поэтому
непереданные поля клиент сохраняет из прочитанного объекта.

## Токен и секреты

Токен хранится в `Secret` и маскируется в `repr`/`str`, в URL и текстах
ошибок библиотеки (`TransportError`, `ApiError`, `ResponseDecodeError`).
`httpx` на уровне `INFO` логирует URL запроса, поэтому поднимайте логгер
`httpx` до `WARNING` или выше.

`NlpTokenService` использует недокументированный веб-endpoint
`/cailapub/api/caila/accounts/{accountId}/projects/{shortName}/...`
(проверен на облаке). Ротация `create` и отзыв `delete` ломают параллельные
CI-задачи со старым токеном.

## Разрушительные операции

- `project.import_data` заменяет NLU-данные проекта.
- `speller.upload` заменяет словарь опечаток целиком.
- `entities.replace_records([])` очищает словарь сущности.
- `nlp_token.create` и `nlp_token.delete` отзывают действующий токен.
- `intents.import_file` зависит от стратегии импорта.

Перед такими действиями делайте резервную копию проекта через
`WebClient.backup.export_project` или предупреждайте пользователя.
