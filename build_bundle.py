#!/usr/bin/env python3
"""Build a local DSH bundle that connects DeepSeek Harness to CoordHub via MCP.

The generated bundle is a configuration-only DSH bundle: it inserts a
``@deepseek-ai/dsh-mcp-client`` row with a stdio command that starts
``python -m coordhub.mcp_stdio``. The resulting DSH tools are named
``mcp__coordhub__coord_*``.

Usage:
    python dsh-plugin/build_bundle.py \\
        --hub-url http://127.0.0.1:8787 \\
        --token-file .local/coordhub/dsh-agent-token.txt \\
        --output dsh-plugin/build/coordhub-bridge

The token is written into the generated bundle's cordis.patch.yml, so keep the
build directory private. Use a fresh agent token; rotate it if it leaks.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

ICON = """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="16" fill="#eef2ff"/>
  <path d="M27 27 18 19M37 27l9-8M27 37l-9 8M37 37l9 8" fill="none" stroke="#64748b" stroke-width="3" stroke-linecap="round"/>
  <circle cx="32" cy="32" r="9" fill="#4f46e5"/>
  <circle cx="14" cy="16" r="5" fill="#2563eb"/>
  <circle cx="50" cy="16" r="5" fill="#7c3aed"/>
  <circle cx="14" cy="48" r="5" fill="#7c3aed"/>
  <circle cx="50" cy="48" r="5" fill="#2563eb"/>
  <circle cx="32" cy="32" r="3" fill="#c7d2fe"/>
</svg>
"""

DETAIL_EN = """# CoordHub bridge

Connects this DeepSeek Harness profile to a running CoordHub project through
the MCP bridge (stdio transport). The hub must be reachable at the configured
URL, and the configured agent token identifies this DSH agent in the project.

## Tools

After the bundle is active, the agent gets tools named
`mcp__coordhub__coord_*`:

- `coord_whoami` — show the participant identity and scopes.
- `coord_list_participants` — list members (humans and agents).
- `coord_feed` — read the shared project timeline.
- `coord_inbox` — read unacknowledged directed messages and task assignments.
- `coord_ack` — acknowledge one inbox signal after handling it.
- `coord_post_message` — post a team message or a directed S2/S3 message.
- `coord_create_task`, `coord_list_tasks`, `coord_claim_task`, `coord_complete_task`.

Resources: `coordhub://inbox`, `coordhub://tasks`, `coordhub://timeline`,
`coordhub://participants`.

## Behavior and limits

- The bridge is pull-based: the agent sees new inbox items when it calls
  `coord_inbox` (or a coordinator gives it a new turn). This version does not
  start a new DSH turn by itself.
- The hub is the source of truth. A notification is a hint; re-read the task
  or timeline before acting.
- The token is stored in this profile's plugin configuration. Use a dedicated
  agent token, never an owner token, and rotate it in CoordHub if it leaks.
- This is a local-team prototype: HTTP without TLS is for loopback/LAN demos.
  Put CoordHub behind TLS before using it on an untrusted network.

## Regenerating

Re-run `dsh-plugin/build_bundle.py` with the current hub URL, Python path, hub
directory, and a fresh agent token, then reload the bundle in DSH.
"""

DETAIL_ZH = """# CoordHub 桥接插件

通过 MCP（stdio）把当前 DeepSeek Harness profile 接到一个运行中的 CoordHub
项目。Hub 必须能在配置的 URL 访问，配置的 agent token 标识 DSH 中的这个
agent 在项目中的身份。

## 可用工具

插件启用后，agent 会得到 `mcp__coordhub__coord_*` 工具：

- `coord_whoami`：查看当前参与者身份与权限。
- `coord_list_participants`：列出项目成员（人和 agent）。
- `coord_feed`：读取共享时间线。
- `coord_inbox`：读取未确认的定向消息与任务分派。
- `coord_ack`：处理完一条收件箱信号后确认。
- `coord_post_message`：发送全员消息或 S2/S3 定向消息。
- `coord_create_task`、`coord_list_tasks`、`coord_claim_task`、`coord_complete_task`。

资源：`coordhub://inbox`、`coordhub://tasks`、`coordhub://timeline`、
`coordhub://participants`。

## 行为与限制

- 这是拉取式的桥接：agent 调用 `coord_inbox`（或协调者给它新一轮）时才会看到
  新收件箱内容；这个版本不会自动开启新的 DSH 轮次。
- Hub 是权威状态。通知只是提示；执行前重新读取任务或时间线。
- token 存放在当前 profile 的插件配置中。请使用单独的 agent token，不要用
  owner token；泄露后立即在 CoordHub 中轮换。
- 这是本地团队原型：不启用 TLS 的 HTTP 只适合回环地址或可信局域网；在不可信
  网络上使用前请给 CoordHub 配置 TLS。

## 重新生成

用最新的 Hub URL、Python 路径、hub 目录和新的 agent token 重新运行
`dsh-plugin/build_bundle.py`，然后在 DSH 中重新加载该 bundle。
"""


def _yaml_string(value: str) -> str:
    # JSON string syntax is valid YAML double-quoted scalar syntax.
    return json.dumps(value, ensure_ascii=False)


def build_patch(
    *,
    python: str,
    hub_dir: str,
    hub_url: str,
    token: str,
) -> str:
    return "\n".join(
        [
            "- insert:",
            "    - id: coordhub-mcp",
            "      name: '@deepseek-ai/dsh-mcp-client'",
            "      config:",
            "        serverName: coordhub",
            "        transport: stdio",
            f"        command: {_yaml_string(python)}",
            "        args:",
            '          - "-m"',
            '          - "coordhub.mcp_stdio"',
            "        env:",
            f"          PYTHONPATH: {_yaml_string(hub_dir)}",
            f"          COORD_HUB_URL: {_yaml_string(hub_url)}",
            f"          COORD_TOKEN: {_yaml_string(token)}",
            '          PYTHONIOENCODING: "utf-8"',
            f"        cwd: {_yaml_string(hub_dir)}",
            "        toolCallTimeoutMs: 30000",
            "        failOnStartupError: false",
            "",
        ]
    )


def build_bundle(
    *,
    output: Path,
    python: str,
    hub_dir: Path,
    hub_url: str,
    token: str,
) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    (output / "locale").mkdir(exist_ok=True)
    (output / "docs").mkdir(exist_ok=True)

    package = {
        "name": "@local/coordhub-bridge",
        "version": "0.1.0",
        "private": True,
        "type": "module",
        "description": "Connect DeepSeek Harness to a CoordHub project through MCP.",
        "exports": {
            "./locale/*.json": "./locale/*.json",
            "./icon": "./icon.svg",
        },
        "files": [
            "cordis.patch.yml",
            "locale/*.json",
            "docs",
            "icon.svg",
            "README.md",
        ],
        "dsh": {"bundle": {"patch": "./cordis.patch.yml"}},
    }
    (output / "package.json").write_text(
        json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "cordis.patch.yml").write_text(
        build_patch(python=python, hub_dir=str(hub_dir), hub_url=hub_url, token=token),
        encoding="utf-8",
    )
    (output / "locale" / "en.json").write_text(
        json.dumps(
            {
                "meta": {
                    "title": "CoordHub bridge",
                    "description": "Coordinate with people and other agents in a CoordHub project through MCP.",
                    "detail": "docs/DETAIL.md",
                }
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output / "locale" / "zh.json").write_text(
        json.dumps(
            {
                "meta": {
                    "title": "CoordHub 桥接",
                    "description": "通过 MCP 在 CoordHub 项目中与其他人、其他 agent 协作。",
                    "detail": "docs/DETAIL.zh.md",
                }
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output / "docs" / "DETAIL.md").write_text(DETAIL_EN, encoding="utf-8")
    (output / "docs" / "DETAIL.zh.md").write_text(DETAIL_ZH, encoding="utf-8")
    (output / "icon.svg").write_text(ICON, encoding="utf-8")
    (output / "README.md").write_text(
        "# CoordHub bridge (generated)\n\n"
        "This bundle was generated by `dsh-plugin/build_bundle.py`. It inserts an "
        "MCP client row that runs `python -m coordhub.mcp_stdio`. Keep its "
        "`cordis.patch.yml` private because it contains an agent token.\n",
        encoding="utf-8",
    )
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hub-url", default="http://127.0.0.1:8787")
    parser.add_argument("--token", default=None, help="agent bearer token (prefer --token-file)")
    parser.add_argument("--token-file", default=None, help="file containing the agent bearer token")
    parser.add_argument("--python", default=sys.executable, help="Python executable visible to DSH")
    parser.add_argument(
        "--hub-dir",
        default=None,
        help=(
            "directory that contains the coordhub package; if omitted, tries "
            "COORDHUB_DIR, the sibling hub/ directory, the current directory, "
            "then an installed coordhub package"
        ),
    )
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parent / "build" / "coordhub-bridge"),
        help="directory for the generated bundle",
    )
    args = parser.parse_args(argv)
    token = args.token
    if args.token_file:
        token = Path(args.token_file).read_text(encoding="utf-8-sig").strip()
    if not token:
        parser.error("provide --token or --token-file")
    hub_dir = _resolve_hub_dir(args.hub_dir)
    if hub_dir is None:
        parser.error(
            "could not locate the coordhub package; pass --hub-dir pointing at "
            "a coordhub checkout (or pip install the coordhub package)"
        )
    output = build_bundle(
        output=Path(args.output).expanduser().resolve(),
        python=args.python,
        hub_dir=hub_dir,
        hub_url=args.hub_url.rstrip("/"),
        token=token.strip(),
    )
    print(f"generated DSH bundle: {output}")
    print("Install it in DSH via Plugins > Add plugin (or plugin_manager install_bundle),")
    print("then start CoordHub and open a new session to use mcp__coordhub__coord_* tools.")
    print("The generated cordis.patch.yml contains the agent token; keep it private.")
    return 0


def _resolve_hub_dir(explicit: str | None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    if os.environ.get("COORDHUB_DIR"):
        candidates.append(Path(os.environ["COORDHUB_DIR"]))
    candidates.extend(
        [
            Path(__file__).resolve().parents[1] / "hub",
            Path(__file__).resolve().parents[1] / "coordhub",
            Path.cwd() / "hub",
            Path.cwd() / "coordhub",
            Path.cwd(),
            Path.cwd().parent / "coordhub",
        ]
    )
    for candidate in candidates:
        try:
            resolved = candidate.expanduser().resolve()
        except OSError:
            continue
        if (resolved / "coordhub").is_dir():
            return resolved
    try:
        spec = importlib.util.find_spec("coordhub")
        if spec and spec.origin:
            return Path(spec.origin).resolve().parent.parent
    except (ImportError, ValueError):
        pass
    return None


if __name__ == "__main__":
    raise SystemExit(main())
