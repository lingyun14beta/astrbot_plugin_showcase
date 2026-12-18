# astrbot_plugin_showcase

AstrBot 插件能力全景示例：用一个插件演示 AstrBot 提供的主要扩展点。

本项目由官方 [helloworld 模板](https://github.com/Soulter/helloworld) 改造而来，除保留原模板的 `/helloworld`
指令外，其余内容用于演示 AstrBot 插件可用的能力：配置页、事件钩子、国际化、插件视图、LLM 工具、持久化存储、
插件间服务、编程式 Agent 与 ChatUI 交互卡片等。

> 适用版本：AstrBot `>=4.29.4`。`metadata.yaml` 中的 `astrbot_version` 注释列出了各 API 的引入版本；
> 本分支的下限由交互按钮（4.29.4 引入）决定。4.30.x 引入的扩展点在运行时进行能力检测：
> 旧版本可以使用 4.29.4 支持的全部功能，缺少的能力会返回明确的升级提示。
> 若需在 4.27.3 上使用，请切换到对应的 `dev` 分支（`dev` 分支最低支持 `>=4.27.3`）。

## 适用对象

本项目面向**开发 AstrBot 插件的开发者**，定位为参考实现，而非面向终端用户的功能插件。

- 希望直接阅读一份可运行的全量示例、而不必分别查阅官方文档与最小化模板的插件开发者；
- 已使用过 AstrBot 插件 API，并希望先确认扩展点边界（见下文「可拆分与不可拆分的部分」）的开发者；
- 使用 AI 辅助编写 AstrBot 插件、需要为模型提供准确 API 参考的开发者。

以下情况不需要安装本插件：仅需要具备业务功能的功能插件的终端用户（本插件不提供业务功能，只会增加一整套
`/showcase` 指令树和配置项），以及 AstrBot `<4.29.4` 的用户（`metadata.yaml` 中的 `astrbot_version` 会阻止插件加载）。

推荐的阅读方式：无需通读整个仓库。先执行 `/showcase` 查看完整指令树，选择所需的能力类型，再阅读 `showcase/` 下
对应的实现文件（每个约 70~150 行）。

## 安装

```bash
cd AstrBot/data/plugins
git clone https://github.com/lingyun14beta/astrbot_plugin_showcase
```

在 WebUI 的「插件」页重载本插件即可。插件无第三方依赖，不需要 `requirements.txt`。

## 目录结构

```
astrbot_plugin_showcase/
├── main.py                        # 注册面：全部 @filter.* 装饰器（一行委托）+ 指令 + 装配
├── platform_demo.py               # 插件注册的平台适配器（假平台，见「进阶扩展点」）
├── service_protocol.py            # 插件间服务契约（@service_contract）
├── showcase/                      # 子包
│   ├── rules.py                   #   规则匹配与模糊匹配（不依赖 astrbot，可单测）
│   ├── hooks.py                   #   14 个钩子的实现
│   ├── compat.py                  #   版本 / 能力 / 会话语言探测、升级提示
│   ├── web_api.py                 #   插件视图的 7 个后端接口（含上传/下载/SSE）
│   ├── services.py                #   插件间服务实现
│   ├── cron.py                    #   定时任务
│   ├── push.py                    #   主动推送后台任务
│   ├── wizard.py                  #   多轮会话状态机
│   └── tools.py                   #   类式 FunctionTool（含后台任务型工具）
├── skills/showcase-guide/         # 插件自带的 Skill（WebUI 里作为只读来源展示）
├── tests/                         # pytest：纯逻辑单测 + 需要 AstrBot 的集成测试
├── .github/workflows/ci.yml       # CI：ruff + pytest
├── metadata.yaml                  # 插件元数据（名称、版本、支持平台、版本约束、市场标签与链接）
├── _conf_schema.json              # WebUI 配置页的 Schema
├── .astrbot-plugin/i18n/          # 国际化文案（zh-CN / en-US / ja-JP）
├── views/showcase/                # 独立插件页面（index.html + app.js + style.css）
├── views/showcase_counter/        # ChatUI 交互卡片（index.html + app.js）
├── views/showcase_workbench/      # ChatUI 工作台常驻页面（index.html + app.js）
├── logo.png                       # 插件卡片图标（256×256 占位图，可自行替换）
├── CHANGELOG.md                   # 更新日志（AstrBot 在插件详情页按 Markdown 渲染）
├── pytest.ini
├── README.md
└── LICENSE
```

### 可拆分与不可拆分的部分

`main.py` 中保留**被 `@filter.*` 装饰的函数本体**，具体实现统一放在子包中。这一安排并非风格选择，而是
AstrBot 的实现约定：注册时 `handler_module_path` 取自 `handler.__module__`
（`core/star/register/star_handler.py:59`，4.29.4 起如此），而 `star_map` 只为「定义了 Star 子类的模块」
创建条目，即插件主模块。

自 4.29 起，**通用钩子派发已做容错处理**：`call_event_hook` 改用 `star_map.get(handler.handler_module_path)`
（`core/pipeline/context_utils.py:121`），未命中时以模块路径作为名称并继续执行钩子。
但**以下位置仍使用直接索引**，未命中会抛出 KeyError：

| 位置 | 触发时机 |
| --- | --- |
| `core/core_lifecycle.py:384` | `on_astrbot_loaded` |
| `core/pipeline/result_decorate/stage.py:167/174/180/188` | `on_decorating_result`（异常被 `except BaseException` 吞掉 → 钩子**静默不执行**） |
| `core/platform/manager.py:264` | `on_platform_loaded`（同样在 try 内） |
| `core/pipeline/waking_check/stage.py:264/290` | 唤醒检查里的异常/停止日志 |
| `core/provider/func_tool_manager.py:1024/1026` | LLM 工具的启用校验 |
| `core/star/star_manager.py:1582/1601/2359` | 按模块路径管理插件元数据 |

结论保持不变（装饰器应放在主模块），但不同钩子的失败表现不同：**部分钩子会静默不执行，部分会抛出 KeyError**。

因此，本插件的做法是：**`main.py` 只保留「装饰器 + 一行委托」**（与官方内置插件将指令实现放入
`commands/` 的做法一致），具体逻辑放在 `showcase/hooks.py`。

**可独立拆分的部分**包括：Web API handler（只登记在 `Context.registered_web_apis` 这个普通列表中，
不经过 `star_handlers_registry`，见 `showcase/web_api.py`）、类式 LLM 工具
（`_resolve_tool_handler_module_path` 会将子模块路径归一化到插件主模块，工具归属仍然正确）、
平台适配器（`@register_platform_adapter` 按 `cls.__module__` 记录路径，注销时按前缀匹配，
放在子包中也能被正确清理；本插件仍将其放在根目录，原因是 `logo_path` 的相对路径，
见「插件提供的平台适配器」），以及所有纯逻辑与状态机。

其中 `CHANGELOG.md` 也是 AstrBot 认的约定：插件详情页会读插件目录下的更新日志文件
（依次尝试 `CHANGELOG.md` → `changelog.md` → `CHANGELOG` → `changelog`，见
`astrbot/dashboard/services/plugin_service.py` 的 `get_plugin_changelog`），读取不到就显示「暂无更新日志」。

## 一、指令（聊天里试）

| 指令 | 演示的扩展点 |
| --- | --- |
| `/showcase hello` | 指令组 + 子指令 + 读取配置 |
| `/showcase ping` | 基于配置的会话级冷却 |
| `/showcase config` | `object` 嵌套配置读取、输出限长（`max_lines` 截断） |
| `/showcase version` | 查询运行版本（4.30.5+ 使用 `get_astrbot_version()`，旧版本回退到 `astrbot.__version__`）并探测可用能力 |
| `/showcase service <文本>` | `context.service.require()` 调用插件间服务（4.30.4+） |
| `/showcase reload <插件名>` | `context.reload_star()` 重载其他插件（仅管理员，4.30.4+） |
| `/showcase storage` | `context.storage` 插件级 KV 句柄（需要包含 4.30.5 之后提交的版本；旧版本提示升级） |
| `/showcase decision <问题>` | `context.decision.yes_no` 判断模型调用（4.29.4+；需配置判断提供商） |
| `/showcase conversation` | `context.conversations.append_plugin_event` / `get_conversation` 对话事件记录（4.30.0+） |
| `/showcase rules` | `template_list` 规则解析（`__template_key`） |
| `/showcase say <别名>` | `dict` 类型配置读取 |
| `/showcase notes` | `file` 类型配置 + 插件数据目录 |
| `/showcase ask <问题>` | `context.llm_generate` 直接调用模型 |
| `/showcase pipeline <问题>` | `event.request_llm`：走正常会话管线（带人设/工具/历史） |
| `/showcase agent <任务>` | `context.tool_loop_agent` 工具循环（模型自行调用工具） |
| `/showcase agent-run <任务>` | `context.agent.run_turn` 向当前会话提交编程式 Agent 输入（4.30.0+） |
| `/showcase tools [on\|off]` | 类式 `FunctionTool` 列表 + 运行时启用/停用 |
| `/showcase history [n]` | `context.conversations`：读取当前会话的历史消息（4.30.0 首选名） |
| `/showcase workbench` | ChatUI 工作台视图 `chat_workbench_with_launcher` + `event.view_result`（4.30.0+） |
| `/showcase card` | `Star.html_render` 渲染 HTML 为图片（实现在 `core/star/base.py:104`，另有 `context.html_renderer` 可直接调用） |
| `/showcase chain` | `At` / `Plain` 消息组件与消息链 |
| `/showcase button` | 交互按钮：两排（四种样式 + 回调/链接），`ActionRow` / `Button` + `@filter.button_action` 回调 |
| `/showcase chat-view` | ChatUI 交互卡片：`event.view_result` + `@filter.ui_action` 回调（4.30.0+） |
| `/showcase react` | `event.react()` 表情回应 |
| `/showcase typing` | `event.send_typing()` / `stop_typing()` |
| `/showcase silent <文本>` | `event.should_call_llm(False)` 拦截 LLM |
| `/showcase wizard` | `@session_waiter` 多轮会话（`/cancel` 可中止） |
| `/showcase memo set\|get\|del` | 嵌套指令组 + `sp.session_*` 会话级状态（与插件 KV 对照） |
| `/showcase push on\|off\|status` | 后台任务 + `context.send_message` 主动推送 |
| `/showcase cron add\|list\|run\|del` | `context.cron_manager` 定时任务（cron 表达式排程） |
| `/showcase adapter status\|inject\|log` | 插件注册的平台适配器（假平台）：状态、注入消息、查看它发出的内容 |
| `/showcase extras <内容>` | `event.set_extra/get_extra`：挂在事件上，由钩子读出来 |
| `/showcase stream` | `event.send_streaming` 分块发送（仅部分平台支持） |
| `/showcase state` | KV 存储读写 + 钩子调用计数 |
| `/showcase locale` | `context.get_locale()`：按 AstrBot 系统语言返回对应语言文案（4.30.0+；旧版本回退 `zh-CN`） |
| `/showcase i18n [locale]` | 读取 `.astrbot-plugin/i18n` 文案；省略 locale 时使用当前会话系统语言 |
| `/showcase-admin` | `permission_type(ADMIN)` 权限过滤 |
| `/showcase-platform` | `platform_adapter_type` 平台过滤 |
| `/showcase-recall` | 平台原生 API（`event.bot.api.call_action`，仅 QQ/aiocqhttp） |
| `showcase-regex <词>` | `filter.regex` 正则监听（不需要唤醒前缀） |
| `/showcase-fuzzy` | `custom_filter` 自定义过滤器 |
| `/helloworld` | 模板原指令，最小可用示例 |

`/showcase` 后面不带子指令时，AstrBot 会输出完整指令树以及各子指令的参数类型，可直接作为帮助信息使用。

需要在实际平台上手动验证的指令包括：`/showcase agent`（需要先配置「演示用模型」，且模型需愿意调用工具）、
`/showcase agent-run`（使用当前会话的 Agent 配置与模型）、`/showcase chat-view`（需要 ChatUI / 支持交互视图的平台，
否则回退为文字）、`/showcase service`（需要插件已完成 `initialize()`）、`/showcase reload`（仅管理员，且需指定其他插件）、
`/showcase storage`（需要包含 4.30.5 之后提交的 AstrBot，例如当前 master 或下一正式版本）、
`/showcase decision`（需要先在「模型提供商 → 判断」中配置判断提供商）、
`/showcase workbench`（ChatUI 调用工作台目标；也可从工作台「＋」打开）、
`/showcase conversation`（需要已有当前对话；仅 4.30.0+ 支持插件事件写入）、
`/showcase push`（真的会往会话里推消息，记得 `push off`）、`/showcase cron`（真的会按表达式推送）、
`/showcase-recall`（仅 QQ 生效）、`/showcase stream`（仅 Telegram / QQ 官方私聊，aiocqhttp 走 fallback）、
`/showcase react` / `/showcase typing`（平台支持度不一，不支持时插件会返回提示信息而非直接报错）。

## 二、配置页（WebUI 里试）

`_conf_schema.json` 覆盖了插件配置支持的全部字段类型与常用修饰键：

| 字段 | 类型 | 顺带演示的键 |
| --- | --- | --- |
| `enabled` | `bool` | 用 `custom_filter` 做整组指令总开关 |
| `greeting` | `text` | 多行文本 |
| `log_level` | `string` | `options` + `labels` + `subtitles`（4.29.1 起支持选项副标题） |
| `cooldown_seconds` | `int` | `slider` |
| `push_interval_seconds` | `int` | `slider`（主动推送间隔） |
| `session_timeout_seconds` | `int` | `slider`（多轮会话每步超时） |
| `similarity_threshold` | `float` | `slider`（小数步长；关键词被消息覆盖的比例达到该值才触发） |
| `enabled_features` | `list` | `options` + `render_type: checkbox`，逐项控制 hooks / message / llm_tool / web_api / storage / agent / push |
| `keywords` | `list` | 自由列表（不设 `options`） |
| `chat_provider_id` | `string` | `_special: select_provider`（Provider 选择器） |
| `agent_instruction` | `text` | `editor_mode` + `editor_language`（Monaco 代码编辑器） |
| `cron_expression` | `string` | 供 `/showcase cron add` 使用的默认表达式 |
| `reply_prefix` | `string` | 非空时 `on_decorating_result` 真的改写消息链 |
| `inject_context` | `bool` | 开启后 `on_llm_request` 注入临时上下文 |
| `api_token` | `string` | `secret`（掩码显示）※ 纯演示，插件只回显「已配置／未配置」 |
| `demo_umo` | `string` | `_special: umo`（4.29.4：选会话来源）※ 仅回显 |
| `demo_sender` | `list` | `_special: sender_id`（4.29.4：选用户）※ 仅回显 |
| `aliases` | `dict` | `template_schema` 预设键 |
| `manual_files` | `file` | `file_types` 上传类型限制 |
| `advanced` | `object` | 嵌套 `items`、`condition` 条件显示、`invisible` 隐藏项、`collapsed: true`（4.30.0+ 默认收起） |
| `rules` | `template_list` | `templates`、`display_item`、`hide_hint_in_list`、模板内多种字段 |

其中两个字段**只用于演示 Schema 修饰键、不参与任何逻辑**，hint 里已写明：

- `api_token` —— 演示 `secret`；
- `advanced.rule_limit` —— 演示 `condition`（只在「严格模式」打开时显示），值仅由 `/showcase config` 回显；
- `advanced.debug_dump` —— 演示 `invisible`（WebUI 不显示），打开后 `/showcase config` 多打印一行。

保存配置会触发热重载，插件会用新配置重新实例化，可以直接在聊天里用 `/showcase config` 观察变化。

### 版本要求：core 与 WebUI 是两条线

插件在 `metadata.yaml` 里声明了 **core 侧**的下限（本分支 `astrbot_version: ">=4.29.4"`，由交互按钮决定；
`dev` 分支是 `>=4.27.3`；依据见该文件注释）。4.30.x 扩展点通过运行时能力探测决定是否启用。
但**配置页的渲染由 WebUI 资产决定，跟 core 版本可以不一致**——WebUI 旧了不会报错，只是某些修饰键被忽略、字段降级渲染。
下表是 `_conf_schema.json` 里每个能力的前端引入版本与降级表现：

| 能力 | 用于哪些字段 | WebUI 引入版本 | 缺失时的表现 |
| --- | --- | --- | --- |
| `secret`（掩码 + 眼睛） | `api_token` | **4.28.0** | 普通文本框、无眼睛图标，值为明文 |
| `display_item` / `hide_hint_in_list` | `rules` | 4.25.3 | 折叠条目不显示 `pattern: xxx` 标题 |
| `file_types` | `manual_files` | 4.13.0 | 上传不限制后缀 |
| `template_list` / `template_schema` | `rules` / `aliases` | 4.10.4 | `rules` 掉到兜底文本框，基本无法编辑；`aliases` 只剩键值对编辑器 |
| `render_type: checkbox` | `enabled_features` | 4.0.0 | 变成多选下拉 |
| `_special: select_provider` | `chat_provider_id` | 4.0.0 | 变成文本框，需手填 provider id |
| `condition` | `advanced.rule_limit` | 4.0.0 | 一直显示，不再跟随 `strict_mode` |
| `slider` | 3 个数值字段 | 3.5.9 | 只剩数字输入框 |
| `labels` | `log_level` | 3.4.27 | 下拉显示英文原值 |
| `invisible` | `advanced.debug_dump` | 3.4.2 | 隐藏项会显示出来 |

4.29 起又加了一批配置页/页面能力，本分支也都演示了（`views/` 那几项属于页面而不是 Schema）：

| 能力 | WebUI 引入版本 | 本插件用在哪 |
| --- | --- | --- |
| `views/` 目录 / `window.AstrBotPluginView` / `views.<名字>.*` 文案 | 4.29.0 | 已迁移：`views/showcase/`、`window.AstrBotPluginView` 与 `views.showcase.*` 文案 |
| `subtitles` | 4.29.1 | `log_level` 的下拉副标题 |
| `_special: umo` / `_special: sender_id` | 4.29.4 | `demo_umo`（选会话来源）/ `demo_sender`（选用户），值只在 `/showcase config` 回显 |
| `collapsed: true` | 4.30.0 | `advanced` 分组默认收起；4.29.4 及以前忽略该键、正常展开 |
| ChatUI 消息交互组件（`target: chat_message`） | 4.30.0 | `views/showcase_counter/` + `metadata.yaml` 的 `views` 声明；`/showcase chat-view` 创建，`@filter.ui_action` 回调 |

凡是「缺失会明显影响使用」的（≥ 4.10 的那几项），对应字段的 `hint` 里也写了「需 WebUI ≥ x.y.z」，
这样在旧 WebUI 上打开配置页时能直接看到原因。更新 WebUI 到与 core 同版本即可全部恢复
（WebUI 更新入口，或从源码 `cd dashboard && pnpm build`）。

## 三、插件视图（View）

插件自带的独立页面位于 `views/showcase/index.html`，在 WebUI 的插件详情页里打开。页面完全由插件目录下的静态文件渲染，
运行在受限 iframe 中，通过 `window.AstrBotPluginView` 与外界通信（4.29 之前的名字 `window.AstrBotPluginPage`
保留为别名）：

> **命名迁移（4.29.0，PR #10307）**：目录 `views/` 优先、`pages/` 仍兼容
> （`astrbot/dashboard/services/plugin_page_service.py:34`）；bridge 新名 `AstrBotPluginView`，
> 旧名是该对象的别名（`astrbot/dashboard/plugin_page_bridge.js:291/468`）；后端路由统一到
> `/plugins/{plugin_id}/views/...`，`/plugins/pages`、`/plugins/page` 标记为 deprecated 别名
> （`astrbot/dashboard/api/plugins.py:885-901`）。本插件已迁移到 `views/` 与新 bridge 名称；
> `dev` 分支为了兼容更早版本仍使用 `pages/` 与旧名。

| bridge 方法 | 说明 |
| --- | --- |
| `ready()` / `getContext()` | 获取运行上下文（插件名、页面名、语言、主题） |
| `onContext(fn)` | 主题或语言切换时重绘 |
| `t(key, fallback)` | 读取 `views.<页面名>.*` 文案（找不到再回退 `pages.<页面名>.*`），语言回退 `zh-CN` / `en-US` |
| `apiGet(endpoint, params)` | 调用插件后端接口（`params` 会拼成查询串） |
| `apiPost(endpoint, body)` | 同上，JSON 请求体 |
| `upload` / `download` / `subscribeSSE` | 上传、下载、SSE 订阅（本页已提供按钮演示） |

后端接口在 `showcase/web_api.py` 中通过 `context.register_web_api` 注册，路由必须带插件名前缀，前端调用时只写相对路径：

| 路由 | 方法 | 用途 |
| --- | --- | --- |
| `/{plugin}/ping` | GET | 连通性测试 |
| `/{plugin}/state` | GET | 插件运行状态、钩子计数、KV 内容 |
| `/{plugin}/commands` | GET | 本插件注册的全部 handler |
| `/{plugin}/kv` | POST | 写入一条 KV 记录并回读 |
| `/{plugin}/upload` | POST | 上传文件并保存到插件数据目录 |
| `/{plugin}/download` | GET | 下载插件 README 示例 |
| `/{plugin}/stream` | GET | SSE 事件流（3 条示例事件） |

插件页的按钮同时演示了 `bridge.upload()`、`bridge.download()` 与 `bridge.subscribeSSE()`，以及对应的后端
`request.files()` / `PluginUploadFile`、`file_response()` 与 `stream_response()` 用法。

页面样式通过 `:root` / `[data-theme="dark"]` 两组 CSS 变量跟随 Dashboard 深浅色，不需要额外判断。

## 四、事件钩子

`main.py` 注册了全部可用钩子，各自只做观察与计数（不改变机器人行为），可在「插件配置 → 参与演示的扩展点」里
勾选 `hooks` 后通过日志观察触发顺序：

`on_astrbot_loaded`、`on_platform_loaded`、`on_plugin_loaded`、`on_plugin_unloaded`、`on_plugin_error`、
`on_waiting_llm_request`、`on_llm_request`、`on_llm_response`、`on_agent_begin`、`on_agent_done`、
`on_using_llm_tool`、`on_llm_tool_respond`、`on_decorating_result`、`after_message_sent`。

每个钩子函数上方都写了「可以在这里改什么」，例如 `on_decorating_result` 里改 `event.get_result().chain` 就能
给所有回复加前缀。此外还注册了一个 LLM 工具 `showcase_echo`，让模型在需要时自主调用。

## 五、国际化

```
.astrbot-plugin/i18n/zh-CN.json   # metadata.* / config.* / views.*
.astrbot-plugin/i18n/en-US.json
.astrbot-plugin/i18n/ja-JP.json
```

- 插件信息：`metadata.display_name` / `metadata.desc` / `metadata.short_desc`
- 配置项：`config.<字段路径>.description|hint|labels`（`object` 与 `template_list` 的 `items` 段要省略）
- 视图：`views.showcase.title|description`、`views.showcase_counter.*` 以及页面内任意自定义键；
  4.29 之前只认 `pages.<名字>.*`（`plugin_page_service.py:200-206` 先查 `views.`、再回退 `pages.`）。
  本插件已使用 `views.*` 顶层键。
- 聊天回复：`chat.*` 为聊天侧文案，由 `_t()` 读取对应 locale 的 JSON。

### 会话语言（`context.get_locale`，AstrBot >= 4.30.0）

用户在 **平台与消息 → 基本 → 系统语言** 中设置 `platform_settings.locale`（默认 `zh-CN`，当前支持
`zh-CN` / `en-US`），它与 WebUI 界面语言相互独立。插件通过：

```python
locale = await self.context.get_locale(event.unified_msg_origin)
```

读取当前会话实际生效的语言（包含配置文件路由、会话覆盖与当前消息的配置快照）。AstrBot Core 只提供语言查询，
翻译资源和格式化逻辑由插件自行维护。本插件在 `_t()` 中读取 `.astrbot-plugin/i18n/<locale>.json`，并由
`/showcase locale` 与 `/showcase i18n`（省略 locale 时）使用当前会话语言返回结果。

兼容性：AstrBot 4.30.0 之前没有 `get_locale`，`showcase/compat.py` 会回退到 `zh-CN`；`/showcase version`
会显示 `context.get_locale` 是否可用。

## 六、持久化

- KV 存储：`put_kv_data` / `get_kv_data` / `delete_kv_data`，无需建表，命名空间是 `plugin_id`。
  写入只在用户主动执行 `/showcase state` 或页面点按钮时发生，不会按消息频率写库；
  `enabled_features` 未勾选 `storage` 时连这些主动写入也会跳过。
- 插件数据目录：`StarTools.get_data_dir(插件名)` → `data/plugin_data/astrbot_plugin_showcase/`，
  配置页上传的文件也存放在这里（`files/<字段名>/<文件名>`）

## 七、已知边界

- `metadata.yaml` 里的 `views:` 字段（4.29 前的名字 `pages:` 仍兼容）会被解析进 `StarMetadata.views`
  （`astrbot/core/star/star_manager.py:774-787`）；**Dashboard 仍按目录扫描**
  `views/<名字>/index.html`，并读取 `views` 声明获得 `target`、`actions` 等交互信息。
  本插件声明了 `showcase`（`plugin_page`）与 `showcase_counter`（`chat_message`）两个视图。
- `social_link` 是**市场侧字段**，AstrBot 本体完全不解析它：`StarMetadata` 没有这个字段
  （`astrbot/core/star/star.py:24-76`），插件详情接口也只序列化 `StarMetadata` 上有的字段
  （`astrbot/dashboard/services/plugin_service.py:634` 起的 `serialize_plugin_base`，里面没有
  `social_link` / `author_url` / `homepage`）。详情页那个「作者网站」读的是
  `plugin.social_link || marketPlugin.social_link || plugin.author_url || ... || homepage`
  （`dashboard/src/views/extension/PluginDetailPage.vue:169-181`，`ExtensionPage.vue` 用 repo 把已安装插件
  匹配到市场条目），所以只有**上架插件市场后**才会显示；本地手装（`git clone` 到 `data/plugins`）时
  这一行写了也不显示。`author_url`、`homepage` 同理，它们不是 `metadata.yaml` 的字段，只有市场接口会返回。
- 页面 iframe 的沙箱不允许访问 Dashboard 的 cookie / localStorage；资源必须写**相对路径**，
  绝对路径（如 `/app.js`）不会被重写、会 404。
- `secret` 字段只是显示层掩码（且需 WebUI ≥ 4.28.0），值始终明文存储，不要填真实凭据。
- `file` 字段存的是相对插件数据目录的路径，读取时要拼 `data_dir`。
- **WebUI 版本可能落后于 core**：`astrbot_version` 只能约束 core，配置页能不能渲染出滑条、勾选框、
  模板列表取决于 WebUI 资产版本。对照上面的版本表，或直接看 AstrBot 启动日志里
  `Some dashboard features may not work until matching assets are available.` 这类告警。
- Schema 里的这几个键容易记错：`full_width` **插件配置页也支持**（插件配置页用的 `AstrBotConfig.vue`
  已经走共享的 `ConfigItemRenderer.vue`，见 `astrbot/dashboard/.../ConfigItemRenderer.vue:2`）；
  `collapsed` 自 **4.30.0** 起对插件配置页生效（4.29.4 及以前会被忽略）；
  `items_type` 仍然没有任何地方读取。
- 插件自己声明的 `enabled`/`enabled_features` 是**插件逻辑**的开关，与 AstrBot 插件列表里的启用/停用无关；
  后者由 AstrBot 管理（`metadata.star_cls` 会被置空），此时指令组会静默不唤醒。
- **平台适配器的注册无法用配置开关关掉**：`@register_platform_adapter` 在 `import` 期执行，那时插件配置还没读到，
  所以只要本插件被加载，WebUI 的「消息平台类别」里就会有 `showcase_fake` 这一项（配置页需要重新拉取才刷新）。
  插件重载/卸载时会按模块路径前缀注销（`astrbot/core/platform/register.py:66-91`、
  `astrbot/core/star/star_manager.py:818`），此时已建好的平台实例会变成"找不到适配器"的悬空配置，需要手动删掉。
- 平台适配器只解决"**提供一种新平台**"；替用户建实例没有插件 API —— WebUI 走的是
  `config_service.create_bot`（改全局配置 → `save_config` → `platform_manager.load_platform`，
  `astrbot/dashboard/services/config_service.py:1432-1443`）。*理论*上插件也能这么干
  （`context.get_config()` 拿全局配置、`context.platform_manager` 是真实的管理器对象），
  但 `load_platform` / `reload` / `terminate_platform` 不在 `PlatformManagerProtocol` 的声明里
  （`astrbot/core/star/context.py:130`），属于内部实现，不要依赖。
- **子 agent 与 LLM 工具的插件接口在 4.30.0 发生重构**：4.29.x 及以前，`ContextWrapper`、`AstrAgentContext`
  等类型需要从 `astrbot.core.agent.run_context`、`astrbot.core.astr_agent_context` 等内部模块导入，子 agent 由
  `context.subagent_orchestrator` 管理；4.30.0 起，`astrbot.api.agents` 提供公共类型（`AgentRuntime`、`AgentSession`、
  turn 事件流、`AgentPermissions` 等），`astrbot.api` 导出 `FunctionTool` / `ToolExecResult` / `ToolSet`，并新增
  `context.agent`（`AgentService`）用于 `run_turn()` 编程式调用；`context.subagent_orchestrator` 与
  `astrbot.core/astr_agent_tool_exec.py` 已移除，内置子 agent 改为配置档级的专用 Agent 管理。本插件优先使用公共
  导入路径，旧版本自动回退到内部模块；`/showcase agent-run` 会先探测 `context.agent`，不可用时返回升级提示。
- 其余**本版本不建议插件直接依赖**的内部管理器：`context.get_db()`、`context.kb_manager`（示例插件直接依赖
  会耦合内部实现，`get_db()` 还会把库表结构暴露给读者）；`sp.global_*` 是跨插件全局键，容易鼓励滥用；
  已废弃的 `@register` 装饰器、`load_config/put_config/update_config`、`context.register_task` 也不适合作为示例。
- **`event.send_streaming` 的平台支持有限**（官方仅 Telegram 与 QQ 官方私聊，`use_fallback=True` 时
  aiocqhttp 可用），其他平台调用不会报错但也不会有流式效果。
- **AstrBot 4.29.x 上的 ChatUI / 工作台视图目录会被旧版页面服务当作独立页面发现**：旧版不解析
  `target: chat_message` / `chat_workbench_with_launcher`，因此 `views/showcase_counter/` 与
  `views/showcase_workbench/` 可能出现在插件页面列表中；页面本身可打开，但交互/聊天控制会提示当前宿主
  不支持，不影响其他功能。

## 八、进阶扩展点

前面几节偏「声明式」的扩展点，这一节是几个需要自己管状态的：

### 四种调用 LLM / Agent 的方式

| 方式 | 入口 | 特点 |
| --- | --- | --- |
| `context.llm_generate` | `/showcase ask` | 直接调用指定 Provider，插件完全控制提示词与上下文 |
| `event.request_llm` | `/showcase pipeline` | 交给 AstrBot 正常管线：带人设、工具、会话历史 |
| `context.tool_loop_agent` | `/showcase agent` | 多步工具循环，模型自己决定调用哪些工具 |
| `context.agent.run_turn` | `/showcase agent-run` | 向当前会话提交编程式输入，沿用会话的人格、历史、工具与 hooks（4.30.0+） |

### AstrBot 4.30.0 重构：子 agent 与 LLM 工具（版本边界）

AstrBot **4.30.0**（2026-12-02 发布）对子 agent 与 LLM 工具的插件接口进行了一次重构。下表按 4.30.0 前后对照：

| 项目 | 4.30.0 之前（≤4.29.4） | 4.30.0 起 |
| --- | --- | --- |
| 公共导入 | `FunctionTool` / `ToolSet` 可从 `astrbot.api` 导入；`ToolExecResult`、`ContextWrapper`、`AstrAgentContext` 需从 `astrbot.core.agent.tool`、`astrbot.core.agent.run_context`、`astrbot.core.astr_agent_context` 等内部模块导入 | `astrbot.api` 统一导出 `FunctionTool` / `ToolExecResult` / `ToolSet`；`astrbot.api.agents` 提供 `AstrAgentContext`、`ContextWrapper` 以及 `AgentRuntime`、`AgentSession`、turn 事件等公共类型 |
| 编程式 agent | 仅 `context.tool_loop_agent()`；没有向现有会话提交程序输入的公共入口 | 新增 `context.agent`（`AgentService`）：`run_turn()` 提交输入，`run.result()` / `run.events()` 读取结果与事件流，`run.follow_up()` / `run.steer()` / `run.cancel()` 控制后续输入与取消 |
| 子 agent | `context.subagent_orchestrator`（`SubAgentOrchestrator`） | `context.subagent_orchestrator` 已移除；子 agent 改为配置档级的专用 Agent 管理，由主 agent 通过 `spawn_agent` / `list_agents` / `wait_agent` / `get_agent_result` / `send_message` / `cancel_agent` 调度 |
| 内置 agent 执行 | 直接构造 runner；`register_agent` 装饰器曾用于定义子 agent | 内置 agent 通过 runtime session 执行，核心不再使用 `register_agent`；该装饰器仅保留兼容 |
| 工具执行与后台任务 | 实现在 `astrbot/core/astr_agent_tool_exec.py`；`is_background_task` 与 `background_note` 生效 | 实现迁至 `astrbot/core/astr_agent_runtime/tool_executor.py`；`is_background_task`、`background_note`、权限校验及工具运行时启停（`activate_llm_tool_async` / `deactivate_llm_tool_async`）均保留 |
| Agent 结果与事件 | `tool_loop_agent()` 返回 `LLMResponse`；`run_end_reason` 自 4.30.0 起可用 | `context.agent` 的 `run.events()` 提供 `text.delta`、`message.completed`、`output.ready`、`tool.started` 等类型化事件；`run.result()` 返回 `TurnResult`，`ContextWrapper` 保留 `run_end_reason` / `run_error` |

**兼容性说明**：本插件的 `metadata.yaml` 下限为 `>=4.29.4`。在 4.30.0+ 上优先使用公共导入路径
（`astrbot.api`、`astrbot.api.agents`），在更早版本上回退到 `showcase/hooks.py`、`showcase/tools.py` 中的内部模块导入；
4.30.x 专属功能均在调用前做能力探测，缺失时返回升级提示。官方文档中列出的公共导入形式为：

```python
from astrbot.api import FunctionTool, ToolExecResult, ToolSet
from astrbot.api.agents import AstrAgentContext, ContextWrapper
```

### 判断模型（`/showcase decision`，AstrBot >= 4.29.4）

`/showcase decision <问题>` 调用 `await self.context.decision.yes_no(question=..., state=..., threshold=0.5)`，
演示判断提供商的使用。判断提供商需先在 WebUI **模型提供商 → 判断** 中配置；未配置或调用失败时，命令返回错误
并提示配置位置。`context.decision` 还提供 `choose()` 和多问题 `ask()`，返回 `DecisionChoiceAnswer` /
`DecisionBooleanAnswer` 等类型化结果（从 `astrbot.api.provider` 导入相关类型与 `DecisionError`）。

### 子 agent 与 LLM 工具（`showcase/tools.py` + `/showcase agent`）

- `ShowcaseStatusTool` 是**类式** `FunctionTool`：手写 JSON Schema，可以精确描述 `enum`、必填项，
  还能把插件实例存进字段里。它和 `@filter.llm_tool` 声明的 `showcase_echo` 一起出现在模型的工具列表里
  （`/showcase tools` 可以列出来看）。
- `ShowcaseSlowReportTool` 声明了 `is_background_task=True`：AstrBot 立刻把任务号还给模型，
  真正的工作在后台跑，完成后带着结果重新唤醒主 agent；唤醒提示语用
  `event.set_extra("background_note", ...)` 自定义。
- `/showcase tools on|off` 演示运行时启停工具（`activate/deactivate_llm_tool_async`），
  该 API 自 4.27.3 起提供；本分支下限为 `>=4.29.4`，4.30.0+ 优先使用公共导入并在旧版本回退。

### 编程式 Agent（`/showcase agent-run`，AstrBot >= 4.30.0）

`/showcase agent-run <任务>` 调用 `context.agent.run_turn()` 向当前会话提交一段 `PlainInput`：

- 传入 `source_event=event`，使权限与来源事件一致；`metadata` 用于向 hooks 传递业务标记；
- `run_turn()` 返回 `AgentRun`，等待 `run.result()` 后读取 `TurnResult.status`；
- 默认 `send_to_user=True`，模型回复由 AstrBot 输出，插件无需重复发送 `result.text`；
- 若需自行处理输出，可传 `send_to_user=False`，从 `run.events()` 的 `output.ready` 事件收集 `content`，
  再用 `chain_from_content()` 转换后发送；
- `run.events()` 提供类型化的 `text.delta`、`message.completed`、`output.ready`、`tool.started` 等事件，
  `run.follow_up()` / `run.steer()` / `run.cancel()` 用于后续输入与取消。

### 对话事件记录（`/showcase conversation`，AstrBot >= 4.30.0）

`/showcase conversation` 在当前对话中写入一条插件自定义事件，并读回对话对象：

```python
event_id = await conversations.append_plugin_event(
    "showcase.demo", {"umo": umo, "at": ...}, cid=cid
)
conversation = await conversations.get_conversation(umo, cid)
```

`append_plugin_event` 与 `append_message` 使用 4.30.0 起的对话事件日志接口：插件事件与对话一起保存，
但不进入模型上下文；`append_message` 会以 `user` 角色追加模型可见消息。旧版本没有这些接口时，
`/showcase conversation` 会返回升级提示。

### ChatUI 交互卡片（`/showcase chat-view`，AstrBot >= 4.30.0）

`/showcase chat-view` 通过 `event.view_result()` 创建一个名为 `showcase_counter` 的消息交互组件：

- `metadata.yaml` 的 `views` 声明 `target: chat_message`、`version: 1` 与允许的 `actions`；
- 页面文件位于 `views/showcase_counter/index.html` 与 `app.js`，前端使用
  `bridge.view.subscribe()` 读取 `data`，通过 `bridge.view.action()` 提交操作；
- 后端用 `@filter.ui_action("showcase:view:increment")` / `@filter.ui_action("showcase:view:reset")`
  处理回调，`event.get_ui_interaction()` 返回 `action_id`、`data` 与当前 `view` 快照；
- 更新卡片时调用 `event.view_result(data={"count": ...})`（省略 `name`）或 `event.view_result(name=..., text=...)`（创建新卡片）；
- 不支持交互视图的平台会自动使用创建时传入的 `text` 作为文字回退。

### ChatUI 工作台（`/showcase workbench`，AstrBot >= 4.30.0）

`metadata.yaml` 中还声明了一个 `target: chat_workbench_with_launcher` 的视图 `showcase_workbench`：

- `/showcase workbench` 通过 `event.view_result()` 在 ChatUI 工作台打开该页面；
- 用户也可从工作台「＋」入口打开常驻页面，此时页面收到当前 `sessionId`；
- 从工作台「＋」打开（没有 `context.view`）时，页面演示 `bridge.chat.fill()` 与
  `bridge.chat.send()`；从消息/命令打开（有 `context.view`）时，通过 `bridge.view.subscribe()`
  读取 `data`，聊天控制按钮被禁用；
- 旧版本或非 ChatUI 宿主会回退为普通页面/文字，`/showcase workbench` 在缺少
  `event.view_result` 时返回升级提示。

### 插件间服务（`service_protocol.py` + `/showcase service`，AstrBot >= 4.30.4）

本插件在 `service_protocol.py` 中声明 `@service_contract("showcase-echo")` 的 `ShowcaseEchoService` 契约，
实现位于 `showcase/services.py`，`initialize()` 中调用 `context.service.provide(...)` 登记。命令
`/showcase service <文本>` 通过 `context.service.require(plugin_id=..., service_id=...)` 获取句柄并调用 `echo()`。
失败时抛出 `ServiceUnavailableError`，示例中会返回文字提示。

`metadata.yaml` 的 `dependencies`（按 `author/name` 声明版本范围）需要依赖另一个提供方插件；本示例不声明外部依赖，
以免影响加载，语法见官方指南「插件间服务调用」。

### 插件热重载（`/showcase reload`，AstrBot >= 4.30.4）

管理员可执行 `/showcase reload <插件名>`，通过 `await context.reload_star(name)` 重载指定插件并检查返回值
`(ok, error)`。为避免中断当前指令，本示例拒绝重载自身。

### 版本兼容与能力探测（`/showcase version`、`/showcase storage`）

`/showcase version` 返回当前 AstrBot Core 版本，并逐项探测运行环境中的扩展点能力：

- 4.30.5+ 使用 `astrbot.api.util.get_astrbot_version()`，更早版本回退到 `astrbot.__version__`；
- 显示 `context.agent`、`context.service`、`context.storage`、`context.reload_star`、`context.decision`、
  `context.conversations`、`conversations.append_plugin_event`、`context.get_locale`、
  `event.view_result`、`filter.ui_action` 是否可用；
- 如果能够访问到 `context._star_manager`，额外显示配置 Schema 文件名偏好（内部字段，用于辅助判断是否为
  4.30.5 之后的 master 构建）。

`/showcase storage` 仅在 `context.storage` 可用时写入并读取插件级 KV；AstrBot 4.30.5 正式版及更早版本会返回
升级提示。兼容策略如下：

| 功能 | 最低版本 | 低版本表现 |
| --- | --- | --- |
| 公共 agent / 工具导入 | 4.30.0 | 自动回退到 `astrbot.core.*` 内部模块导入 |
| `context.agent.run_turn` | 4.30.0 | `/showcase agent-run` 返回升级提示 |
| ChatUI 交互视图、`@filter.ui_action` | 4.30.0 | `/showcase chat-view` 返回升级提示；回调装饰器退化为空装饰器，不注册 |
| `context.conversations` | 4.30.0 | 回退到 `context.conversation_manager` |
| `conversations.append_plugin_event` / `append_message` | 4.30.0 | `/showcase conversation` 返回升级提示；`/showcase history` 仍可用 |
| `context.get_locale` | 4.30.0 | 回退到 `zh-CN`；`/showcase locale` 与 `/showcase i18n` 仍可用，前者附加升级提示 |
| `context.decision` | 4.29.4 | `/showcase decision` 返回升级提示（旧版本无该服务） |
| ChatUI 工作台 `chat_workbench_with_launcher` | 4.30.0 | `/showcase workbench` 返回升级提示；旧版页面服务可能将其当普通视图发现 |
| `context.service` 插件间服务 | 4.30.4 | `initialize()` 跳过服务发布；`/showcase service` 返回升级提示 |
| `context.reload_star` | 4.30.4 | `/showcase reload` 返回升级提示 |
| `get_astrbot_version()` | 4.30.5 | 回退到 `astrbot.__version__` |
| `context.storage` | 4.30.5 之后的 master / 下一正式版本 | `/showcase storage` 返回升级提示；其余功能不受影响 |
| `config.schema.json` 优先读取 | 4.30.5 之后的 master / 下一正式版本 | 插件仍保留 `_conf_schema.json`，配置页在两个版本上均可加载 |

### 多轮会话（`showcase/wizard.py` + `/showcase wizard`）

`@session_waiter(timeout=...)` 装饰的处理函数会在会话期间接管后续消息：AstrBot 内置插件里
优先级最高的 `handle_session_control_agent` 会把命中会话的消息转给它并 `event.stop_event()`，
所以向导进行中不会有别的插件或 LLM 插话。处理器用 `controller.keep()` 续下一轮、
`controller.stop()` 结束，超时会抛 `TimeoutError`。本插件按配置动态创建 waiter，所以超时时间可调。

### 定时任务（`showcase/cron.py` + `/showcase cron`）

用 `context.cron_manager.add_basic_job(cron_expression=..., handler=..., payload=...)` 注册作业，
到点推送到指定会话。两个约定要注意：**handler 是以 `handler(**payload)` 调用的**，所以参数名要和
payload 的 key 对上；**handler 只在内存里**，`persistent=True` 的作业重启后还在数据库里但处理函数没了，
需要在插件加载时重新注册（本示例用非持久化作业，避免这种空转）。

### 主动推送（`showcase/push.py` + `/showcase push`）

`initialize()` 里 `asyncio.create_task` 起一个循环，`/showcase push on` 把当前会话的 umo 写进 KV，
循环到点用 `context.send_message(umo, chain)` 主动发消息。**`terminate()` 里必须取消任务**，
否则插件热重载会留下重复的推送循环 —— 这是后台任务类插件最容易踩的坑。
如果只是"按固定时间点做事"，优先用上面的 cron，而不是自己写 sleep 循环。

### 插件提供的平台适配器（`platform_demo.py` + `/showcase adapter`）

插件可以接入 AstrBot 官方适配器之外的平台（官方文档：`docs/zh/dev/plugin-platform-adapter.md`）。
本插件用 `showcase_fake` 这个"假平台"演示注册链路 —— 它不连接任何外部服务：

1. `@register_platform_adapter(...)` 把类写进 `platform_registry`（`astrbot/core/platform/register.py:58`）；
2. Dashboard 生成配置元数据时遍历这张表，把 `default_config_tmpl` 并进
   `platform_group.metadata.platform.config_template`（`astrbot/dashboard/services/config_service.py:957-961`），
   而 WebUI「创建机器人 → 消息平台类别」下拉框读的正是它
   （`dashboard/src/components/platform/AddNewPlatform.vue:891`）—— 所以**加载本插件后，那个下拉框里会多出
   「Showcase Fake Platform」**；
3. 在 WebUI 里选中它、填好参数保存（记得打开「启用」），核心才实例化并 `run()`
   （`astrbot/core/platform/manager.py:237`，顺便会触发本插件的 `on_platform_loaded` 钩子）。

装饰器参数里的几个"演示点"：

| 参数 | 作用 |
| --- | --- |
| `default_config_tmpl` | 表单预填值；`type` / `enable` / `id` 会被自动补上（`register.py:35-41`），`enable` 默认 `False` |
| `config_metadata` | 决定表单长什么样；不提供就退化成裸键值对编辑框。字段会并进**所有适配器共用**的 `items` 表，命名别太通用 |
| `i18n_resources` | 表单文案的多语言；给了它之后 `config_metadata` 里的 `description`/`hint`/`labels` 会被替换成 i18n key（`config_service.py:1092-1112`） |
| `logo_path` | 相对**适配器类所在文件**的目录解析（`config_service.py:1043`），所以本模块放在插件根目录，写 `logo.png` 即可 |
| `support_streaming_message` | 假平台不支持真流式，声明为 `False` |

拿到实例后（`context.get_platform("showcase_fake")`，按 `meta().name` 查，见 `astrbot/core/star/context.py:882`）：

- `/showcase adapter status` —— 报告是否已注册、实例是否已创建，没创建时给出 WebUI 操作步骤；
- `/showcase adapter inject <文本>` —— 造一条假的私聊消息丢进事件队列，让它走完整管线。
  私聊默认不需要唤醒前缀（`core/pipeline/waking_check/stage.py:159-168`），所以普通文本会真的调用模型；
  想省 token 就注入 `/showcase hello` 这类指令；
- `/showcase adapter log` —— 看假平台"发出"的消息（`send()` 把回复记进内存环形缓冲，真实适配器在这里调平台 SDK）。

这个 API 本身很老（`register_platform_adapter` 自 **v3.4.0** 就有），但几个装饰器参数是后加的：
`logo_path` 要 4.3.0、`support_proactive_message` 要 4.14.1、`config_metadata` 与 `i18n_resources`
要 **4.16.0**（按各 tag 的发布日期逐个反查）。本插件的 `astrbot_version` 下限（`>=4.29.4`）已经覆盖，
不需要为它调整。

### 交互按钮（`/showcase button`，AstrBot >= 4.29.4）

`/showcase button` 发**两排**按钮：

- 第一排：`default` / `primary` / `success` / `danger` 四种样式各一个，共用通配处理器 `@filter.button_action()`，
  点哪个都会回显样式名与 `data`；
- 第二排：一个**回调按钮**（`showcase:confirm`，120 秒有效期）+ 一个**链接按钮**（文档）。
  点「确认」走 `@filter.button_action("showcase:confirm")`，回复里带上 `action_id` / `data` / 来源消息 ID。

组件与约定：

| 用法 | 说明 |
| --- | --- |
| `ActionRow(buttons=[...], action_timeout=120, fallback_text="...")` | 一排按钮；`action_timeout` 是**回调**按钮的有效期（秒，从首次发送开始计时，同一排共享），`fallback_text` 给不支持按钮的平台 |
| `Button(id=..., label=..., action=Button.CallbackAction(data={...}), style=Button.Style.PRIMARY)` | 回调按钮；`data` 必须能 JSON 序列化，点击后从 `interaction.data` 读 |
| `Button(action=Button.UrlAction(url="https://..."))` | 链接按钮：只跳转，不触发回调，也不受 `action_timeout` 限制 |
| `@filter.button_action("插件:动作")` | 只匹配指定 ID；不写 ID 则匹配**所有**按钮回调（通配处理器要自己按 ID 前缀过滤，别误伤其他插件） |
| `event.get_button_interaction()` | 取 `action_id` / `data` / `interaction_id` / `source_message_id` |

样式与平台落地（`Button.Style` 共 4 种，映射各不相同）：

| 平台 | default | primary | success | danger |
| --- | --- | --- | --- | --- |
| WebChat / Discord / KOOK / Satori | 灰 / secondary | 蓝 / primary | 绿 / success | 红 / danger |
| QQ 官方机器人 | 灰 | 蓝 | 绿 | **灰（等同 default）** |
| 飞书 / Slack | 默认 | primary | **primary** | danger |
| 钉钉 | gray | blue | green | red |
| 企业微信 / 企业微信 AI Bot | 各自编号映射，4 种都有 | | | |
| Telegram / LINE | 不处理颜色 | | | |
| Mattermost | 原样透传 4 种（URL 按钮显示为普通链接） | | | |

注意事项：

- 按钮点击是**独立事件**，既不会触发 `/showcase` 指令，也不走唤醒前缀判断；核心只会把事件派发给带 `ButtonActionFilter` 的处理器
  （`astrbot/core/pipeline/waking_check/stage.py:212-217`），所以普通指令不会因为按钮点击被误触发。
- 过期语义由核心处理：超时后的点击会提示“按钮已过期”，不会进插件；`action_timeout` 必须有限且大于 0，默认 `None` 表示不限时。
- 各平台支持度不同：QQ 官方机器人 / Telegram / 飞书 / 钉钉 / Discord / Slack / LINE / KOOK / Satori / 企业微信 / WebChat 支持回调按钮；
  OneBot v11、Misskey、微信公众号、微信个人号只会**文字回退**。完整表见 `docs/zh/dev/star/guides/send-message.md:96-100`。
- QQ 官方机器人有硬限制（`qqofficial_message_event.py:1000` 起）：最多 5 行、每行最多 5 个按钮、按钮 ID 必须非空且唯一、
  `data` 序列化后 ≤ 1024 字节；`Style.DANGER` 在 QQ 上映射成默认样式。用前要在 QQ 开放平台给机器人开通「按钮 / 内联键盘」权限。
- 一个消息里的按钮 ID 必须唯一（QQ 会直接报错），所以“四种样式预览”用了四个不同 ID + 一个通配处理器，而不是同一个 ID 复用。
- 按钮点击后仍保留在原消息中；如需更新按钮，需要发送一条新消息。

### 会实际改变行为的事件钩子

`enabled_features` 勾选 `hooks` 后，大部分钩子仅写入日志（用于观察触发顺序），但以下两个会按配置实际修改行为：

- `on_llm_request`：设置 `inject_context` 后往每次请求追加一条**临时上下文**
  （`extra_user_content_parts` + `mark_as_temp()`）—— 不写入历史、不破坏 system prompt 的缓存前缀，
  比直接拼 `system_prompt` 更好。
- `on_decorating_result`：设置 `reply_prefix` 后给所有回复加前缀；`/showcase extras <内容>`
  挂在事件上的内容也会在这里被读出来追加（演示 `set_extra`/`get_extra` 跨 handler 传值）。

### 插件自带的 Skill（`skills/showcase-guide/`）

插件可以在自己目录下放 `skills/<名字>/SKILL.md`（或直接 `skills/SKILL.md`，名字取插件目录名），
AstrBot 会把它纳入 Skill Manager，在 WebUI 的「插件 → 技能」里作为**只读来源**展示：可以启用/停用，
但不能从本地 Skills 页编辑或删除，插件卸载/更新时随插件文件变化。本插件的 SKILL.md 写的是
"这个插件有哪些能力、某个扩展点在哪实现"，用来演示插件如何把领域知识交给模型。

### 测试与 CI（`tests/` + `.github/workflows/ci.yml`）

- `tests/test_rules.py`：**纯逻辑单测**，只 import `showcase/rules.py`，不依赖 AstrBot，
  所以在 CI 上直接跑（相似度口径、正则优先级、大小写敏感、无效正则这些最容易写错的地方都在这里回归）。
- `tests/test_plugin.py`：**集成测试**，需要本机装好 AstrBot；没装（或装坏了）时整份文件跳过，
  覆盖注册面、配置读取、i18n、各条指令的核心行为、向导状态机、cron 调用约定等。
- CI 跑 `ruff check` + `ruff format --check` + `pytest`；集成测试在 CI 上自动跳过。

本地跑：

```bash
ruff check . && ruff format --check .
pytest                      # 纯逻辑测试必跑；集成测试视环境自动跳过
```

### 状态作用域怎么选（`/showcase memo`）

| 存法 | 作用域 | 适合 |
| --- | --- | --- |
| `sp.session_put/get/remove(umo, ...)` | 单个会话 | 跟人/群走的状态，如向导进度、临时开关 |
| `put_kv_data/get_kv_data(key, ...)` | 整个插件共享 | 跨会话的配置性数据，如推送订阅列表 |
| `sp.global_*` | AstrBot 全局 | 多个插件之间共享 |

`/showcase memo set|get|del` 会把同名的会话级值与插件级值一起打印出来，方便直观对比。

### 其他常用 API

`/showcase react`（`event.react`）、`/showcase typing`（`send_typing` / `stop_typing`）、
`/showcase silent`（`should_call_llm(False)` 拦下后续 LLM 处理）、
`/showcase-recall`（`@filter.platform_adapter_type(AIOCQHTTP)` + `event.bot.api.call_action`，平台原生调用）。
这四条均包含「平台不支持时返回提示信息」的兜底处理，不会因适配器差异直接报错。

## 九、4.29 与 4.30 新增扩展点及覆盖情况

下表汇总 AstrBot 4.29.0~4.30.5 新增的插件扩展点及本分支的演示情况。

| 能力 | 引入版本 | 本分支情况 |
| --- | --- | --- |
| 交互按钮 | **4.29.4**（PR #9809） | **已演示**：`/showcase button`，见第八节 |
| `subtitles` | 4.29.1 | **已演示**：`log_level` 的四个选项各带一句副标题，只影响展示 |
| `_special: umo` / `_special: sender_id` | 4.29.4 | **已演示**：`demo_umo`（`string`，存单个 UMO）与 `demo_sender`（`list`，存用户 ID），值只回显 |
| 判断模型 `context.decision` | 4.29.4 | **已演示**：`/showcase decision` 调用 `context.decision.yes_no()`；需配置判断提供商 |
| 编程式 agent | **4.30.0** | **已演示**：`/showcase agent-run` 调用 `context.agent.run_turn()`；`context.agent`（`AgentService`）与公共类型模块 `astrbot.api.agents` 见第八节 |
| 公共 agent / 工具导入 | **4.30.0** | **已迁移**：`astrbot.api` 导出 `FunctionTool` / `ToolExecResult` / `ToolSet`；`astrbot.api.agents` 导出 `AstrAgentContext`、`ContextWrapper` 及运行时类型 |
| 消息交互组件（ChatUI 卡片） | **4.30.0** | **已演示**：`/showcase chat-view`、`views/showcase_counter/`、`metadata.yaml` 的 `views`（`target: chat_message`）、`event.view_result()` 与 `@filter.ui_action` |
| 会话 API 改名 | **4.30.0** | **已使用**：`/showcase history` 使用 `context.conversations`；`context.conversation_manager` 仍为兼容别名 |
| 对话事件日志 | **4.30.0** | **已演示**：`/showcase conversation` 使用 `context.conversations.append_plugin_event()` 与 `get_conversation()` |
| ChatUI 工作台视图 | **4.30.0** | **已演示**：`metadata.yaml` 的 `showcase_workbench`（`chat_workbench_with_launcher`）与 `/showcase workbench`；页面演示 `bridge.chat.fill` / `send` |
| 系统语言查询 | **4.30.0** | **已演示**：`/showcase locale` 与 `/showcase i18n`（默认）通过 `context.get_locale()` 按会话系统语言返回文案；旧版本回退 `zh-CN` |
| 折叠分组 | **4.30.0** | **已演示**：`advanced` 分组带 `collapsed: true`（PR #11067） |
| agent 结束原因 | **4.30.0** | `ContextWrapper.run_end_reason` 取 `completed` / `error` / `cancelled` / `max_steps`，`run_error` 是错误描述（`core/agent/run_context.py:20-24`）；本示例未单独输出 |
| 插件市场分类字段 | **4.30.0** | **已声明**：`metadata.yaml` 的 `category: utility`（市场侧） |
| 类型化插件服务 | **4.30.4** | **已演示**：`context.service.provide()` / `require()` + `service_protocol.py`；`attach()` / `requires_services` 见官方指南「插件间服务调用」 |
| 插件依赖版本约束 | **4.30.4** | **未声明**：需要另一个提供方插件；`metadata.yaml` 中保留了 `dependencies` 语法注释 |
| 插件热重载 | **4.30.4** | **已演示**：管理员命令 `/showcase reload <插件名>` 调用 `context.reload_star()` |
| 运行版本查询 | **4.30.5** | **已演示**：`/showcase version` 在 4.30.5+ 调用 `get_astrbot_version()`，旧版本回退到 `astrbot.__version__` 并显示能力探测结果 |

以下能力位于 `master`、晚于 **4.30.5**，尚未发版，暂无法通过 `astrbot_version` 约束：

| 能力 | 状态 | 说明 |
| --- | --- | --- |
| 插件级 KV 存储 | 未发版 | `context.storage`（`PluginStorage`），绑定当前插件的 KV 句柄；`/showcase storage` 已按能力探测演示，4.30.5 正式版不可用，当前 master 可用 |
| 配置 Schema 文件名 | 未发版 | 优先读取 `config.schema.json`，`_conf_schema.json` 仍兼容；本插件保留 `_conf_schema.json`，`/showcase version` 可探测管理器偏好（内部字段） |

## 鸣谢

- 模板来源：[Soulter/helloworld](https://github.com/Soulter/helloworld)（AGPL-3.0）
- 开发文档：[AstrBot 插件开发](https://docs.astrbot.app/dev/star/plugin-new.html)

本仓库基于上述模板改造，遵循原仓库的 AGPL-3.0 许可。
