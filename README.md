# Layero для агентов

**[English](#english)** · Русский

> **Layero** — облачная платформа для сайтов, API, ботов и приложений.
> Подключите репозиторий или загрузите папку с кодом. Приложение может
> засыпать при простое или работать круглосуточно в платном режиме
> «Всегда включено». Для данных есть PostgreSQL и Data API.

🌐 Сайт: <https://layero.ru> · 📚 Документация: <https://docs.layero.ru/agents/> · 📦 npm: <https://www.npmjs.com/package/layero>

Этот репозиторий — **канон** того, как AI-агенты работают с Layero: один
навык (`skills/layero`), одно описание подключения MCP (`mcp.json`) и одна
таблица команд установки (`agents-install.json`). Всё остальное — плагины
для Claude Code, Cursor и Codex, расширение Gemini CLI, запись в реестре MCP, блок установки ниже —
генерируется из канона скриптом и сверяется гейтом.

## Установка

<!-- install:start -->
MCP: `https://mcp.layero.ru/mcp` (сервер `layero`, транспорт http) · навык: `LayeroInfra/layero-agents`

| Клиент | Команда |
|---|---|
| **CLI** | `npx layero@latest deploy` |
| **Agent Skill** | `npx skills add LayeroInfra/layero-agents` |
| **Agent MCP** | `npx -y add-mcp https://mcp.layero.ru/mcp` |
| **Claude Code** | `claude plugin marketplace add LayeroInfra/layero-agents && claude plugin install layero@layero` |
| **Cursor** | `npx -y add-mcp https://mcp.layero.ru/mcp` · [одной кнопкой](https://cursor.com/en/install-mcp?name=layero&config=eyJ1cmwiOiJodHRwczovL21jcC5sYXllcm8ucnUvbWNwIn0%3D) |
| **Codex CLI** | `codex mcp add layero --url https://mcp.layero.ru/mcp` |
| **VS Code** | [Подключить MCP](https://vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522layero%2522%252C%2522type%2522%253A%2522http%2522%252C%2522url%2522%253A%2522https%253A%252F%252Fmcp.layero.ru%252Fmcp%2522%257D) |

CI и бездисплейные среды — токен в `LAYERO_TOKEN`:

```bash
LAYERO_TOKEN=… npx layero@latest deploy --project <slug> --json --yes
```
<!-- install:end -->

**Codex.** Если хотите установить MCP и навыки вместе, добавьте каталог
Layero вместо отдельной настройки сервера.

```bash
codex plugin marketplace add LayeroInfra/layero-agents
codex plugin add layero@layero
```

**Gemini CLI.** Команда `gemini extensions install https://github.com/LayeroInfra/layero-agents`
устанавливает расширение с MCP и навыками. Если вы уже настроили MCP вручную,
проверьте подключение командой `gemini mcp list` перед установкой.

Другие способы подключения:

1. **Навык** — `npx skills add LayeroInfra/layero-agents` ставит `skills/layero`
   в любой агент, понимающий стандарт Agent Skills (`.agents/skills`).
   Навык учит агента трём путям: push в подключённый репозиторий, деплой
   папки через `npx layero@latest deploy --json`, эксплуатация живого сайта.
2. **MCP-сервер** — `npx -y add-mcp https://mcp.layero.ru/mcp` подключает
   удалённый сервер (Streamable HTTP) во все установленные клиенты. Без входа
   доступны `search_docs`, `check_copy`, `refactor_site`; остальное — вход
   через OAuth (клиент откроет браузер при первом вызове инструмента
   аккаунта) или заголовок `Authorization: Bearer $LAYERO_TOKEN` для CI.
   Локально ничего не запускается.
3. **Плагины** — Claude Code (`claude plugin marketplace add LayeroInfra/layero-agents
   && claude plugin install layero@layero`) и Cursor (**Customize → Plugins →
   Add**, репозиторий `LayeroInfra/layero-agents`) ставят навык и MCP одной
   командой.

### CI и среды без браузера

Там, где некому пройти вход в браузере, используется токен `LAYERO_TOKEN`:
выпустите его на [app.layero.ru/settings/cli](https://app.layero.ru/settings/cli)
или командой `npx layero@latest token create ci`. CLI читает переменную сам;
для MCP плагин Claude Code подставляет её в заголовок
`Authorization: Bearer ${LAYERO_TOKEN}` (то же делает корневой `.mcp.json`
при клонировании репозитория). В плагине Cursor заголовка нет: Cursor не
раскрывает `${VAR}`, и нераскрытая строка ушла бы на сервер как неверный
токен.

## Как агент себя ведёт

Принципы — в [SOUL.md](./SOUL.md): не деплоить на прод молча, показывать
адрес сайта только из ответа платформы, спрашивать человека перед откатом и
выдачей доступа к данным, говорить с пользователем на его языке.

## Структура репозитория

```
skills/layero/SKILL.md            — КАНОН: единый навык
skills/layero/references/         — справочники: JSON-события CLI, layero.json, git-провайдеры
mcp.json                          — КАНОН: как подключить MCP-сервер
agents-install.json               — КАНОН: команды установки по клиентам
SOUL.md                           — принципы поведения агента (layero://soul)
assets/logo.svg                   — логотип для карточки плагина
build-adapters.py                 — генерирует всё ниже
check-surfaces.py                 — гейт: сгенерированное == закоммиченное
.claude-plugin/marketplace.json   — маркетплейс Claude Code          (генерируется)
plugins/layero/                   — плагин Claude Code: .mcp.json + навык (генерируется)
.cursor-plugin/marketplace.json   — маркетплейс Cursor                (генерируется)
plugins/layero-cursor/            — плагин Cursor: mcp.json, правило, навык, логотип (генерируется)
.agents/plugins/marketplace.json  — собственный каталог для Codex (генерируется)
plugins/layero-openai/            — плагин Codex с OAuth и навыками (генерируется)
gemini-extension.json             — расширение Gemini CLI (генерируется)
server.json                       — запись в реестре MCP как ru.layero/layero (генерируется)
.mcp.json                         — подключение из корня для Claude Code (генерируется)
```

## Как менять

Правится только канон: `skills/layero/`, `mcp.json`, `agents-install.json`,
`SOUL.md`, этот README вне блока установки. Затем:

```bash
make build   # перегенерировать адаптеры
make check   # убедиться, что всё совпадает
```

Адаптеры руками не правятся — правка проживёт до следующего `make build`
и уронит `make check`. Гейт заодно сверяет копии `agents-install.json` в
соседних чекаутах лендинга и документации, если они есть рядом.

## Где Layero представлен

Публичные страницы Layero и способы обновить их после релиза.

### Продукт

| Что | Адрес |
|---|---|
| Сайт | https://layero.ru · `llms.txt`: https://layero.ru/llms.txt |
| Панель | https://app.layero.ru |
| Документация | https://docs.layero.ru · для агентов: https://docs.layero.ru/agents/ |
| Статус платформы | https://status.layero.app |
| MCP-сервер | https://mcp.layero.ru/mcp |
| Чат в Telegram | https://t.me/layero_ru |
| Канал Layero | https://t.me/layero |
| Хабр Карьера | https://career.habr.com/companies/layero |
| Wikidata | https://www.wikidata.org/wiki/Q140078300 |
| Product Radar | https://productradar.ru/product/layero/ |
| Product Hunt | https://www.producthunt.com/products/layero |
| Crunchbase | https://www.crunchbase.com/organization/layero-cf1f |

### Код

| Репозиторий | GitHub | Зеркало GitVerse |
|---|---|---|
| Канон для агентов (этот) | https://github.com/LayeroInfra/layero-agents | https://gitverse.ru/layero/layero-agents |
| CLI (`npm i layero`) | https://github.com/LayeroInfra/cli | https://gitverse.ru/layero/cli |
| Документация | https://github.com/LayeroInfra/layero-docs | https://gitverse.ru/layero/layero-docs |
| Примеры | https://github.com/LayeroInfra/examples | https://gitverse.ru/layero/examples |
| GitHub Action | https://github.com/LayeroInfra/deploy-action | https://gitverse.ru/layero/deploy-action |
| Дизайн-система | https://github.com/LayeroInfra/design-system | https://gitverse.ru/layero/design-system |

Организация на GitVerse — https://gitverse.ru/layero. Зеркала обновляются
workflow `mirror-gitverse.yml` в каждом репозитории при push в `main`;
README организации (профиль `layero/.gitverse`) — из `LayeroInfra/.github`.
Секреты `GITVERSE_LOGIN` и `GITVERSE_TOKEN` заданы на уровне организации
GitHub (видны публичным репозиториям).

### Пакеты и маркетплейсы

| Площадка | Запись | Обновляется |
|---|---|---|
| npm | https://www.npmjs.com/package/layero | тег `v*` в `LayeroInfra/cli` (workflow `publish.yml`) |
| GitHub Marketplace | https://github.com/marketplace/actions/deploy-to-layero | релизом `deploy-action` |
| Официальный реестр MCP | `ru.layero/layero` — https://registry.modelcontextprotocol.io/v0.1/servers?search=ru.layero | `mcp-publisher publish` из `mcp/` (бамп версии обязателен) |
| Claude Code marketplace | `claude plugin marketplace add LayeroInfra/layero-agents` → `layero@layero` | из этого репозитория |
| Cursor marketplace | `.cursor-plugin/marketplace.json` этого репозитория | из этого репозитория |
| Codex | [Каталог Layero](./.agents/plugins/marketplace.json) | Из этого репозитория |
| MCP Channel | [Сервер](https://www.mcpchannel.ai/discover/layero) · [Навык](https://www.mcpchannel.ai/skills/layero) | Описание сервера и примеры обновляет подтверждённый издатель |
| Awesome MCP Servers | [Layero в разделе Cloud Service](https://mcpservers.org/servers/docs-layero-ru-en-agents) | На странице сервера можно запросить обновление документации |
| Context7 | [Руководства и примеры кода](https://context7.com/layeroinfra/layero-docs) | Источник — [английская документация](https://docs.layero.ru/en/). Настройки в [context7.json](https://github.com/LayeroInfra/layero-docs/blob/main/context7.json) |
| DeepWiki | [CLI](https://deepwiki.com/LayeroInfra/cli) · [Навыки и MCP](https://deepwiki.com/LayeroInfra/layero-agents) · [Примеры](https://deepwiki.com/LayeroInfra/examples) | Сервис строит справочники по открытым репозиториям. У каждой версии указан исходный коммит |
| Awesome Skills | [Навык деплоя](https://www.awesomeskills.dev/en/skill/layero-agents-layero) | Из SKILL.md |
| Agent-Skills.md | [Layero](https://agent-skills.md/skills/LayeroInfra/layero-agents/layero) · [Правила](https://agent-skills.md/skills/LayeroInfra/layero-agents/layero-content-rules) | Из папки skills |
| Gemini CLI | [Расширение](./gemini-extension.json) | Из корня репозитория |
| skills.sh | https://skills.sh/LayeroInfra/layero-agents | Описания разделов в `skills.sh.json`, тексты в `skills/` |
| Smithery | Карточка `borisowvalia/layero` временно недоступна | Проверить адрес в кабинете перед обновлением |
| Glama | https://glama.ai/mcp/connectors/ru.layero/layero | из реестра MCP; владение подтверждено файлом https://mcp.layero.ru/.well-known/glama.json (отдаёт код MCP, не убирать). Старый дубликат `ru.layero.mcp/layero` помечен deprecated; его владение держит TXT-запись `_glama-claim.mcp.layero.ru` в зоне `layero.ru` (YC DNS) |
| Grok Build Directory (cursor.directory) | https://grok-build.directory/plugins/layero | **руками** на `/plugins/layero/edit` |
| mcp.so | заявка https://github.com/chatmcp/mcpso/issues/4219 | по заявке |
| PulseMCP | Карточку Layero пока не нашли | Проверить импорт из реестра MCP |

---

## English

**Layero** is a cloud application platform for websites, APIs, bots and
full-stack apps. Deploy from a repository or a local folder. Choose static
hosting, on-demand applications or paid Always On containers. Use PostgreSQL
and Data API for persistent data.

This repository is the **canonical source** for how AI agents work with
Layero: one skill (`skills/layero`), one MCP connection spec (`mcp.json`) and
one table of install commands (`agents-install.json`). Everything else — the
Claude Code, Cursor and Codex plugins, Gemini CLI extension, MCP registry record, the install block
above — is generated from the canon and checked by a gate.

### Install

For Codex, install the plugin from the Layero marketplace instead of adding
the MCP server separately. Run `codex plugin marketplace add LayeroInfra/layero-agents`
and then `codex plugin add layero@layero`.

For VS Code, use the install link in the table above. Review the endpoint before adding the server.

For Gemini CLI, run `gemini extensions install https://github.com/LayeroInfra/layero-agents`.
Run `gemini mcp list` to check the connection. Skip the separate MCP setup
if you already installed the extension.

Commands per client are in the table above (`agents-install.json`). Three
channels:

1. **Skill** — `npx skills add LayeroInfra/layero-agents` installs
   `skills/layero` into any agent that reads the Agent Skills standard.
2. **MCP server** — `npx -y add-mcp https://mcp.layero.ru/mcp` adds the remote
   server (Streamable HTTP) to every installed client. `search_docs`,
   `check_copy` and `refactor_site` work without sign-in; everything else
   signs in through OAuth (the client opens the browser on the first account
   tool call) or `Authorization: Bearer $LAYERO_TOKEN` for CI. Nothing runs
   locally.
3. **Plugins** — Claude Code (`claude plugin marketplace add LayeroInfra/layero-agents
   && claude plugin install layero@layero`) and Cursor (**Customize → Plugins →
   Add**, repository `LayeroInfra/layero-agents`).

### CI

Where nobody can sign in through a browser, use `LAYERO_TOKEN`: issue it at
[app.layero.ru/settings/cli](https://app.layero.ru/settings/cli) or with
`npx layero@latest token create ci`.

```bash
LAYERO_TOKEN=… npx layero@latest deploy --project <slug> --json --yes
```

The CLI reads the variable itself; the Claude Code plugin (and the root
`.mcp.json`) forward it as `Authorization: Bearer ${LAYERO_TOKEN}`. The Cursor
plugin ships no header because Cursor does not expand `${VAR}`.

### Changing things

Edit only the canon (`skills/layero/`, `mcp.json`, `agents-install.json`,
`SOUL.md`, this README outside the install block), then `make build` and
`make check`. Generated adapters are never edited by hand.

Docs: <https://docs.layero.ru/en/agents/> · Website: <https://layero.ru> ·
npm: <https://www.npmjs.com/package/layero>

> Not to be confused with Layer0 / Edgio, or with layero.com — unrelated products.

## Лицензия

[MIT](./LICENSE)
