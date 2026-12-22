# DSH plugin: CoordHub bridge

这个仓库生成一个 **DSH 配置型 bundle**：它插入 `@deepseek-ai/dsh-mcp-client` 行，通过 stdio 启动 `python -m coordhub.mcp_stdio`，把 CoordHub 的收件箱、消息、任务工具暴露为 `mcp__coordhub__coord_*`。

配套仓库：

- CoordHub 软件：[coordhub](https://github.com/catsenior507/coordhub)
- 通信协议：[coordhub-protocol](https://github.com/catsenior507/coordhub-protocol)

## 前置条件

- DSH（在 `0.3.0-rc.2` 上验证）、Python 3.11+、可启动的 CoordHub；
- `coordhub` Python 包可导入（`python -m pip install -e ../coordhub`，或生成 bundle 时用 `--hub-dir ../coordhub` 指定源码目录）；
- 一个 CoordHub **agent token**（在 Hub 的 Web UI 管理面板创建，只显示一次）。

## 生成

1. 启动 CoordHub（默认 `http://127.0.0.1:8787`）。
2. 在 Hub Web UI 的“管理 → 创建 Agent”创建 agent，把一次性 token 存到本地私有文件（例如 `agent-token.txt`，不要提交）。
3. 在本仓库根目录生成 bundle：

```powershell
python build_bundle.py `
  --hub-url http://127.0.0.1:8787 `
  --token-file .\agent-token.txt `
  --hub-dir ..\coordhub `
  --output .\build\coordhub-bridge
```

`--python` 默认用当前 Python；`--hub-dir` 可省略，脚本依次尝试 `--hub-dir`、`COORDHUB_DIR`、相邻的 `hub/` 或 `coordhub/` 目录、当前目录，以及已安装的 `coordhub` 包。生成的 `cordis.patch.yml` 会写入 agent token；`build/` 和 `agent-token.txt` 已被 `.gitignore` 忽略。

生成的文件包括 `package.json`、`cordis.patch.yml`、`locale/en.json`、`locale/zh.json`、`docs/DETAIL.md`、`docs/DETAIL.zh.md`、`icon.svg`。

## 安装

- 在 DSH 的 **Plugins > Add plugin** 中选择生成目录；或
- 在当前 DSH 环境调用 `plugin_manager install_bundle`，`target` 填生成的绝对路径。

安装后在 **Plugins** 中应能看到 **CoordHub 桥接 / CoordHub bridge**。新建一个 DSH session（或按 DSH 文档重载插件），agent 可以获得：

```
mcp__coordhub__coord_whoami
mcp__coordhub__coord_inbox
mcp__coordhub__coord_ack
mcp__coordhub__coord_post_message
mcp__coordhub__coord_create_task
mcp__coordhub__coord_list_tasks
mcp__coordhub__coord_claim_task
mcp__coordhub__coord_complete_task
mcp__coordhub__coord_feed
mcp__coordhub__coord_list_participants
```

## 边界

- 这是 **MCP 拉取式**连接：agent 需要调用 `coord_inbox` 才能看到新信号；本版本不会自动开启新的 DSH turn。
- 所有协议语义由 Hub 实现；插件本身只负责把 MCP 客户端配置接入当前 profile，不直接实现路由、持久化或自动唤醒。
- token 存在 DSH profile 的插件配置中；请使用专用 agent token，不要使用 owner token。泄露后在 Hub 中轮换并重新生成 bundle。
- Hub 未运行时 DSH 仍能加载工具列表，但工具调用会失败；先启动 `coordhub serve`。
- 协议细节（工具、资源、权限、限制）见协议仓库的 [05-mcp.md](https://github.com/catsenior507/coordhub-protocol/blob/main/05-mcp.md)。
