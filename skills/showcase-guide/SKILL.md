---
name: showcase-guide
description: AstrBot Showcase 插件的能力导览。当用户询问 AstrBot 插件能做什么、某个插件扩展点（指令、配置 Schema、事件钩子、i18n、插件视图、LLM 工具、多轮会话、定时任务、持久化、插件间服务、编程式 Agent、ChatUI 交互卡片）怎么用，或询问 /showcase 系列指令与配置项含义时使用。也可用于回答"这个插件为什么有某个字段/钩子"这类问题。
---

# AstrBot 插件能力导览

`astrbot_plugin_showcase` 是用于演示 AstrBot 插件扩展点的示例插件。回答用户问题时，
应先在具体能力中定位，再给出对应的指令或文件位置，避免泛泛而谈。

## 如何回答「这个能做什么」

1. 先判断用户问的是**聊天侧**（指令）还是**WebUI 侧**（配置页、插件页面）；
2. 给出可直接执行的操作，例如「发送 `/showcase wizard` 演示多轮会话」；
3. 需要查看实现时，指向仓库中的文件（见下方对照表），不要凭印象描述 AstrBot 的行为。

## 能力与位置对照

| 能力 | 聊天侧入口 | 实现位置 |
| --- | --- | --- |
| 指令组 / 子指令 / 嵌套指令组 / 参数解析 | `/showcase`、`/showcase memo`、`/showcase push` | `main.py` |
| 配置页字段（全部类型与修饰键） | WebUI 插件配置页 | `_conf_schema.json` |
| 14 个事件钩子 | 看日志（配置里勾 `hooks`） | `main.py` |
| i18n（插件信息 / 配置项 / 页面） | `/showcase i18n <locale>` | `.astrbot-plugin/i18n/` |
| 会话系统语言（`context.get_locale`） | `/showcase locale`、`/showcase i18n`（省略 locale） | `main.py`、`showcase/compat.py` |
| LLM 工具（docstring 与类式两种） | `/showcase tools` | `main.py`、`showcase/tools.py` |
| 工具循环、后台任务型工具 | `/showcase agent <任务>` | `main.py`、`showcase/tools.py` |
| 编程式 Agent（`context.agent.run_turn`） | `/showcase agent-run <任务>` | `main.py` |
| 插件间服务（`context.service`） | `/showcase service <文本>` | `service_protocol.py`、`showcase/services.py` |
| 判断模型（`context.decision`） | `/showcase decision <问题>` | `main.py` |
| 对话事件记录（`context.conversations`） | `/showcase conversation` | `main.py` |
| 插件热重载 / 版本与能力查询 | `/showcase reload`、`/showcase version` | `main.py`、`showcase/compat.py` |
| 插件级 KV 句柄（`context.storage`，按能力探测） | `/showcase storage` | `main.py` |
| 多轮会话 | `/showcase wizard` | `showcase/wizard.py` |
| 定时任务 | `/showcase cron add\|list\|run\|del` | `showcase/cron.py` |
| 主动推送（后台 asyncio 循环） | `/showcase push on\|off\|status` | `showcase/push.py` |
| 会话级状态 vs 插件级状态 | `/showcase memo set\|get\|del` | `main.py` |
| 消息规则（template_list） | `/showcase rules` | `showcase/rules.py` |
| 插件注册的平台适配器（假平台） | `/showcase adapter status\|inject\|log` | `platform_demo.py` |
| 插件视图与后端接口 | 插件详情页里的「能力展示」 | `views/showcase/`、`showcase/web_api.py` |
| ChatUI 交互卡片 | `/showcase chat-view` | `views/showcase_counter/`、`main.py` |
| ChatUI 工作台常驻页面 | `/showcase workbench` 或工作台「＋」 | `views/showcase_workbench/`、`metadata.yaml` |
| Web API 上传 / 下载 / SSE | 插件视图页按钮 | `views/showcase/`、`showcase/web_api.py` |
| 更新日志约定 | 插件详情页的「更新日志」 | `CHANGELOG.md` |

## 注意事项

- **配置页渲染由 WebUI 资产版本决定，与 core 版本可以不一致**：旧 WebUI 上某些修饰键会被忽略
  （例如 `secret` 需要 WebUI ≥ 4.28.0，否则字段会退化为普通文本框）。README 中有完整对照表。
- **`_conf_schema.json` 里 `api_token`、`advanced.rule_limit`、`advanced.debug_dump` 是纯演示字段**，
  不参与插件逻辑，不应将其描述为功能开关。
- **AstrBot 4.30.0+ 提供会话系统语言查询，但不提供聊天侧翻译取词 API**：通过
  `await self.context.get_locale(event.unified_msg_origin)` 查询当前会话的语言（`platform_settings.locale`，
  独立于 WebUI 界面语言）；翻译资源仍由插件自行维护。本插件的 `/showcase i18n` 读取 i18n JSON 实现取词，
  旧版本没有 `get_locale` 时回退到 `zh-CN`。
- **装饰器要写在插件主模块**（`main.py`）：AstrBot 用 `star_map[handler.handler_module_path]` 索引元数据，
  子模块里的被装饰函数在部分派发路径上仍有问题。注意 4.29 起**通用钩子派发已经容错**
  （`call_event_hook` 用 `star_map.get`），但 `on_decorating_result`、`on_platform_loaded`、
  `on_astrbot_loaded`、唤醒检查、工具启用校验仍直接索引 `star_map[...]`（会静默跳过或抛出 KeyError）。
- **页面目录/bridge 在 4.29 改名**：`views/`、`window.AstrBotPluginView`、`views.<名字>.*`、
  `/plugins/{id}/views` 是首选；`pages/`、`window.AstrBotPluginPage`、`pages.<名字>.*`、`/plugins/pages`
  都保留为别名（本插件已迁移到新名）。
- **插件自带 Skill 放在 `skills/<名字>/SKILL.md`**，在 WebUI 里作为只读来源展示，不能从本地 Skills 页编辑。
- **插件能往「消息平台类别」里加一项，但不能替用户创建机器人实例**：注册依赖 `@register_platform_adapter`
  （`import` 期执行，无法用配置开关关闭），而创建实例走的是 WebUI 的核心配置 + `platform_manager.load_platform`，
  插件侧没有对应的公开 API。本插件的 `showcase_fake` 即为此项演示，假平台不连接任何外部服务。
- **子 agent 与 LLM 工具接口自 4.30.0 起重构**：4.30.0 之前，`ContextWrapper` / `AstrAgentContext` 需从
  `astrbot.core.*` 内部模块导入，子 agent 由 `context.subagent_orchestrator` 管理；4.30.0 起改用
  `astrbot.api` / `astrbot.api.agents` 公共导入，并新增 `context.agent`（`AgentService`），
  `context.subagent_orchestrator` 已移除。本插件在 4.30.0+ 优先使用公共导入，旧版本回退到内部模块；
  `metadata.yaml` 下限为 `>=4.29.4`，4.30.x 功能按运行时能力探测，不可用时返回升级提示。
