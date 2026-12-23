# Сквозные сценарии CI

Ниже — сборка бота из CI: создать проект, загрузить настройки и код,
обновить интенты, проверить бота в тестовом виджете, опубликовать в канал и
прочитать логи. Все значения приходят из переменных окружения и секретов CI;
в репозиторий они не попадают.

## Скрипт публикации

```python
import asyncio
import os
from jaicp_api_client import (
    BearerAuth,
    ChannelCreate,
    DeployRequest,
    JaicpConfig,
    NlpDirectClient,
    NotFoundError,
    ProjectCreate,
    PublicClient,
    Secret,
    WebClient,
    WebSessionAuth,
)

MAIN_SC = """theme: /

    state: Hello
        q!: hello
        a: hello-ok
"""

async def main() -> None:
    config = JaicpConfig.from_env()
    web_auth = WebSessionAuth(
        os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"]
    )
    async with (
        PublicClient(
            config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"])
        ) as public,
        WebClient(config=config, auth=web_auth) as web,
    ):
        short = "ci-demo"
        try:
            project = await public.projects.get_by_short_name(short)
        except NotFoundError:
            project = await public.projects.create(ProjectCreate(name=short))

        await web.envvars.create(
            short, "API_URL", Secret("https://example.invalid/api"), is_exported=True
        )
        await web.envvars.apply(short)
        await web.secrets.create(short, "API_KEY", Secret("<secret>"))

        nlp_token = await web.nlp_token.get(short)
        async with NlpDirectClient(config=config, token=nlp_token) as nlp:
            await nlp.training.train(incremental=True)
            await nlp.training.wait_for_training(timeout=120, poll_interval=1.0)

        await web.content.write_file(short, "/src/main.sc", MAIN_SC, force=True)
        await web.content.push(short, "ci update")

        widget = await web.test_widget.publish(short, skip_tests=True)
        async with web.test_widget.open_chat(widget) as chat:
            answer = await chat.ask("hello", timeout=30)
            print("Тест-виджет ответил, длина:", len(answer.text))

        channel = await public.channels.create(
            project.id, ChannelCreate(channel_type="CHAT_API", channel_name="ci")
        )
        handle = await public.deploy.deploy(
            DeployRequest(
                project_short_name=short,
                bot_id=channel.bot_id,
                skip_tests=True,
            )
        )
        result = await public.deploy.wait_for_deploy(handle.request_id, timeout=300)
        print("Публикация:", result.status)

        stream = await web.logs.watch(short)
        async with web.logs.iter_logs(stream, idle_timeout=30.0) as logs:
            async for entry in logs:
                print(entry.timestamp.isoformat())

asyncio.run(main())
```

## Запуск в CI

Скрипт запускается шагом после установки пакета:

```bash
pip install "git+https://github.com/Ainvain/jaicp_api_client"
python ci_publish.py
```

Переменные `JAICP_BASE_URL`, `JAICP_EMAIL`, `JAICP_PASSWORD`, `JAICP_TOKEN`
и `JAICP_CHAT_BASE_URL` (если используется Chat API) хранятся в секретах
или защищённых переменных CI. Для on-prem добавьте `JAICP_CA_BUNDLE`.

Пример шага GitHub Actions:

```yaml
- name: Publish bot
  env:
    JAICP_BASE_URL: ${{ vars.JAICP_BASE_URL }}
    JAICP_EMAIL: ${{ secrets.JAICP_EMAIL }}
    JAICP_PASSWORD: ${{ secrets.JAICP_PASSWORD }}
    JAICP_TOKEN: ${{ secrets.JAICP_TOKEN }}
  run: python ci_publish.py
```

## Чек-лист

- Для автоматизации выделена отдельная учётная запись: веб-сессия привязана
  к последнему использованному аккаунту, а `WebClient.accounts.switch()` не
  должен пересекаться с ручной работой.
- Токены и пароли передаются только через секреты CI; вывод скрипта не
  печатает значения переменных, дампы моделей и текст диалогов.
- `nlp_token.get` переиспользует токен, а не ротирует его на каждом запуске:
  `create` и `delete` ломают параллельные сборки.
- Публикация с `skip_tests=False` даёт типизированные
  `DeploySyntaxError` и `DeployTestsFailedError`; в режиме с фоновыми тестами
  ошибка тестов может не успеть прийти.
- При работе с Chat API расходуется лимит уникальных пользователей тарифа;
  для проверки бота в CI без этого расхода используйте тестовый виджет (на
  проверенном облачном тарифе счётчики лицензии не менялись; другие тарифы и
  on-prem не проверялись).
- Логи и файлы отчётов могут содержать персональные данные; выгружайте их
  как артефакты с ограниченным доступом и не печатайте в журнал сборки.
