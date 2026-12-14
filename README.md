<div align="center">

# iPAWiND

**Sign and install iOS apps straight from Telegram.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![aiogram](https://img.shields.io/badge/aiogram-3.34-2CA5E0?logo=telegram&logoColor=white)](https://aiogram.dev/)
[![Bot API](https://img.shields.io/badge/Bot%20API-10.5-26A5E4?logo=telegram&logoColor=white)](https://core.telegram.org/bots/api)
[![zsign](https://img.shields.io/badge/zsign-1.1.3-000000)](https://github.com/zhlynn/zsign)

A self-hosted Telegram bot that re-signs `.ipa` files with your own Apple developer certificate and serves them over-the-air (OTA) for one-tap installation on iPhone and iPad.

</div>

---

## Features

- **Sign in chat** — upload an `.ipa`, pick a saved certificate, and get a signed build in seconds.
- **Modern Telegram UI** — Bot API 10.5 with colored inline buttons, custom emoji icons, rich HTML formatting, and ephemeral replies in groups so menus don't clutter the chat.
- **No menu spam** — every screen edits the same message in place instead of sending a new menu each time.
- **Clean chat** — the bot reacts with a custom emoji to files and non-command input, then removes the user's message after a few seconds; commands stay in history.
- **Certificate manager** — upload `.p12` + `.mobileprovision` once, then reuse them. Passwords are validated and never echoed back.
- **Certificate checker** — validates the `.p12` password, reads the certificate name/expiry, and checks Apple OCSP status (signed / revoked).
- **Fast local signing** — powered by [zsign](https://github.com/zhlynn/zsign) `v1.1.3`; no Mac or Xcode required.
- **OTA distribution** — generates an `itms-services://` manifest (`.plist`) and a near-black one-button install page built with Vue 3 + Vite (tsParticles background, anime.js animations, Lucide icons). It opens inside Telegram's in-app browser (Web App button) and hands off to Safari on iOS via `x-safari-https://` because iOS WebViews swallow `itms-services://`.
- **Local Bot API server** — supports uploads up to 2 GB via `telegram-bot-api`, bypassing the 20 MB cloud limit.
- **Self-contained storage** — signed builds and install pages live on your own server; no R2 bucket or external shortener required.
- **Two languages out of the box** — English and Russian (`/lang`).

## Stack

| Layer | Technology |
|---|---|
| Bot framework | [aiogram 3.34](https://aiogram.dev/) (Bot API 10.5) |
| Telegram server | [`aiogram/telegram-bot-api`](https://hub.docker.com/r/aiogram/telegram-bot-api) in local mode |
| Signing engine | [zsign 1.1.3](https://github.com/zhlynn/zsign) (Linux x86_64) |
| Certificate checks | Node.js + `node-forge`, `ocsp` (Apple WWDR CA chain) |
| Storage | Redis `8.6` (alpine, AOF) + local files served by nginx |
| Web UI | Vue 3.5, Vite 8, tsParticles 4.6, anime.js 5, Lucide |
| Runtime | Python 3.14 (slim image), Docker Compose |

## Quick start (Docker)

### 1. Prepare

```bash
git clone https://github.com/0x04A1A430/iPAWiND.git
cd iPAWiND

cp .env.example .env
```

Fill in `.env`:

```dotenv
BOT_TOKEN=123456789:AA...your-bot-token
TELEGRAM_API_ID=123456
TELEGRAM_API_HASH=your_api_hash
PUBLIC_DOMAIN=https://sign.example.com
ADMIN_IDS=
MAX_IPA_SIZE=324288000
```

- `BOT_TOKEN` — from [@BotFather](https://t.me/BotFather).
- `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` — from [my.telegram.org](https://my.telegram.org/) → **API development tools** (needed by the local Bot API server).
- `PUBLIC_DOMAIN` — public **HTTPS** URL of your install page. iOS refuses OTA installation over plain HTTP.

### 2. TLS and reverse proxy

`nginx/default.conf` listens on port `443` with `ssl` and `proxy_protocol` and uses certificates from:

```text
/etc/letsencrypt/live/sign.example.com/fullchain.pem
/etc/letsencrypt/live/sign.example.com/privkey.pem
```

If you terminate TLS elsewhere, adjust the certificate paths or the `listen` directive in `nginx/default.conf`, and replace `sign.example.com` with your domain. If your upstream proxy already sends the PROXY protocol, keep `proxy_protocol` and `real_ip_header proxy_protocol`; otherwise remove those lines and place the container behind a regular TLS reverse proxy.

> The container publishes only `127.0.0.1:4450->443`. Expose it through your existing TLS entrypoint or reverse proxy.

### 3. Build and run

```bash
docker compose up -d --build
docker compose logs -f bot
```

Check that it is alive:

```bash
curl -k https://sign.example.com/health
# {"status":"ok"}
```

### 4. Use it

1. Open the bot and press **Start**.
2. **Add Cert** — send `.p12`, enter its password (or tap **Skip**), then send `.mobileprovision`.
3. **Sign** — choose the certificate and send your `.ipa`.
4. Wait for **Signed successfully** and tap **Install**.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `BOT_TOKEN` | — | Telegram bot token |
| `TELEGRAM_API_ID` | — | Telegram API ID for the local Bot API server |
| `TELEGRAM_API_HASH` | — | Telegram API hash |
| `PUBLIC_DOMAIN` | `https://sign.lastly.asia` | Public HTTPS origin for generated links |
| `ADMIN_IDS` | empty | Comma-separated Telegram user IDs (reserved for admin features) |
| `MAX_IPA_SIZE` | `324288000` | Maximum accepted `.ipa` size in bytes (~309 MB) |
| `BOT_API_BASE_URL` | `http://api:8081` | Local Bot API server URL inside Compose network |
| `WEB_ROOT` | `/app/web` | Directory with published builds, plists and install pages |
| `DATA_DIR` | `/app/data` | Certificates and temporary uploads |
| `REDIS_URL` | `redis://db:6379/0` | Redis connection URL for languages and certificates |

## Project layout

```text
bot/
├── __main__.py        # entrypoint: routers, commands, polling
├── config.py          # environment configuration
├── db.py              # Redis client (languages, certificates)
├── loader.py          # Bot + Dispatcher (local Bot API)
├── storage.py         # OTA plist / install page publisher
├── services.py        # downloads, zsign runner, certificate checker
├── ui.py              # buttons, custom emoji, ephemeral-safe edit helper
├── strings.py         # en/ru localization
├── states.py          # FSM states
└── handlers/          # main menu, certificates, signing, checks
webui/                 # Vue 3 + Vite install page
├── src/App.vue        # card, tsParticles background, anime.js intro
├── src/style.css      # near-black theme
├── vite.config.js
└── package.json
deploy/
├── nginx/default.conf # TLS vhost for sign.* and static /web
└── init-ca.sh         # local CA bundle bootstrap for the cert checker
tools/
├── zsign              # signing binary (Linux x86_64, v1.1.3)
└── checker/           # Node.js certificate validator + CA fetcher
Dockerfile             # multi-stage: Node LTS (webui + checker) + python:3.14-slim-trixie
docker-compose.yml     # api + db (redis) + bot + nginx
```

## Security notes

- Certificates, passwords and signed builds never leave your server.
- Certificate passwords are stored in Redis (AOF persisted in the `db-data` volume) — protect the Redis volume and keep `.env` at mode `600`.
- Only share the bot with people you trust; anyone who can use the bot can sign with the certificates uploaded to their own account.
- Use HTTPS only. `itms-services://` installation will silently fail on HTTP.

## Credits

- Original project: [AppleEcosystem/iPAWiND](https://github.com/AppleEcosystem/iPAWiND).
- Signing engine: [zhlynn/zsign](https://github.com/zhlynn/zsign) (MIT).
- Modernized fork: [0x04A1A430/iPAWiND](https://github.com/0x04A1A430/iPAWiND) — aiogram 3.34 / Bot API 10.5, ephemeral messages, colored buttons, local storage.

## License

[MIT](LICENSE)
