# yangmao-tg-watch

自有 TG 账号消息聚合与日报工具。从你本机 Telegram Desktop 的登录数据迁移一份 telethon session，定时巡群入库 SQLite，再产出 markdown 日报。

Own-account Telegram message aggregation and daily digest. Migrates a telethon session out of your local Telegram Desktop data, sweeps watched group dialogs into SQLite, and emits a markdown digest.

## 架构 / Architecture

```
Telegram Desktop (tdata)                      TG servers
        │                                        ▲
        │  tgw-extract (opentele TDesktop)       │
        ▼                                        │
  tg_session.session ──► tgw-watch (telethon) ───┘
                              │  sweep dialogs in watch.json
                              ▼
                        watch.db (msgs, state)
                              │
                              ▼
                        tgw-report → markdown 日报 / daily digest
```

## 安装 / Install

```bash
pip install -e .
# dev: pip install -e .[dev]
```

## 快速开始 / Quick start

1. 本机登录 Telegram Desktop（账号已登录过的 tdata 目录）。
   Log in to Telegram Desktop locally (a tdata folder with an active login).
2. 迁移 session / migrate session:

   ```bash
   tgw-extract --tdata "C:/path/to/Telegram Desktop/tdata" --out tg_session.session
   # or: python -m yangmao_tg_watch.extract --tdata <tdata> --out tg_session.session
   ```

3. 配置 `watch.json`（参考 `watch.json.example`），跑一次巡群：
   Copy `watch.json.example` to `watch.json`, then sweep:

   ```bash
   tgw-watch once    # 单次 / single sweep
   tgw-watch loop    # 持续 / continuous, loop_interval seconds apart
   ```

4. 出日报 / digest:

   ```bash
   tgw-report        # 近 24h
   tgw-report 48     # 近 48h
   ```

环境变量：`TGW_SESSION` / `TGW_DB` / `TGW_CONFIG` 覆盖默认路径。
Env vars `TGW_SESSION` / `TGW_DB` / `TGW_CONFIG` override the default paths.

## watch.json 字段 / Fields

| 字段 Field | 说明 |
|---|---|
| `watch` | 群/频道显示名列表，按 `client.get_dialogs` 的名字匹配 / dialog display names to watch |
| `alert_regex` | 告警命中正则 / alert keyword regex |
| `max_per_chat` | 每群单次最多拉取条数 / max messages fetched per chat per sweep |
| `session` | telethon session 文件路径 / session file path |
| `db` | SQLite 路径 / SQLite path |
| `api_id`, `api_hash` | TG 应用凭据 / app credentials |
| `proxy` | `{type: socks5\|socks4\|http, host, port}`，不需要代理可设 `null` / set `null` for direct |
| `loop_interval` | loop 模式间隔秒数 / seconds between loop sweeps |

## 安全警告 / Security

- `tg_session.session` 与 tdata 副本等同于账号钥匙：拿到它们就等于拿到你的账号。**严禁提交仓库、严禁外传、严禁贴到任何聊天/工单。** `.gitignore` 已默认排除 `*.session`、`tdata*/`、`watch.db`、`watch.json`、`authkeys.json`、`*.bin`。
- The session file and tdata copies are account keys - whoever holds them holds your account. **Never commit them, never share them, never paste them anywhere.** `.gitignore` already excludes them.
- `tgw-extract` 会把输出文件设为 `0600` 权限；在非 POSIX 文件系统上请自行确认 ACL。`tgw-extract` chmods its output to `0600`; verify ACLs on non-POSIX filesystems.
- 本地代理默认 `127.0.0.1:17890`，按本机代理实际端口改 `watch.json`。Default proxy `127.0.0.1:17890` - adjust to your local proxy port.

## 开发 / Dev

```bash
ruff check .
pytest -q
```

CI runs ruff + pytest on py3.10/3.11/3.12; tags `v*` build a wheel+sdist and publish a GitHub release.
