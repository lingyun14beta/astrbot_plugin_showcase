"""集成测试：需要本机安装 AstrBot（没装时整个文件会被跳过）。

CI 上跑不了这部分（装 AstrBot 太重），所以纯逻辑单测放在 ``tests/test_rules.py``，
这里覆盖"插件能不能被加载、扩展点有没有注册上、各条指令的核心行为对不对"。

本地跑法（在装好 AstrBot 的环境里）：

    pytest tests/test_plugin.py -q
"""

from __future__ import annotations

import asyncio
import importlib
import json
import sys
import tempfile
import types
from pathlib import Path

import pytest

try:  # 没装 AstrBot（或装坏了）时整份文件跳过，纯逻辑测试仍在 tests/test_rules.py 里跑
    from astrbot.api.event import MessageChain
    from astrbot.api.message_components import ActionRow, Button, Plain
    from astrbot.core.config.astrbot_config import AstrBotConfig
    from astrbot.core.platform.register import platform_registry
    from astrbot.core.star.star import star_map
    from astrbot.core.star.star_handler import star_handlers_registry
except Exception as exc:  # noqa: BLE001 - 任何导入失败都视为"环境不具备"
    pytest.skip(
        f"需要可用的 AstrBot 环境才能跑集成测试：{exc}", allow_module_level=True
    )

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT.parent))
MODULE = importlib.import_module(f"{PLUGIN_ROOT.name}.main")
PLATFORM_MODULE = importlib.import_module(f"{PLUGIN_ROOT.name}.platform_demo")
MODULE_NAME = MODULE.__name__
FAKE_ADAPTER = PLATFORM_MODULE.ADAPTER_NAME

SCHEMA = json.loads((PLUGIN_ROOT / "_conf_schema.json").read_text(encoding="utf-8-sig"))
ALL_FEATURES = ["hooks", "llm_tool", "web_api", "storage", "message", "agent", "push"]


class FakeCronManager:
    """记录 cron 调用，不真的排程。"""

    def __init__(self) -> None:
        self.added: list[dict] = []
        self.ran: list[str] = []
        self.deleted: list[str] = []
        self.jobs: list = []

    async def add_basic_job(self, **kwargs):
        self.added.append(kwargs)
        job = types.SimpleNamespace(
            job_id="job0001abcd",
            name=kwargs["name"],
            cron_expression=kwargs["cron_expression"],
            enabled=True,
        )
        self.jobs.append(job)
        return job

    async def list_jobs(self, job_type=None):
        return list(self.jobs)

    async def run_job_now(self, job_id):
        self.ran.append(job_id)

    async def delete_job(self, job_id):
        self.deleted.append(job_id)
        self.jobs = [job for job in self.jobs if job.job_id != job_id]


class FakeConversationManager:
    def __init__(self) -> None:
        self.cid: str | None = None
        self.rows: list[str] = []
        self.total = 0
        self.plugin_events: list[tuple[str, dict, str]] = []
        self.conversation = types.SimpleNamespace(title="演示对话", history="[]")

    async def get_curr_conversation_id(self, umo):
        return self.cid

    async def get_human_readable_context(
        self, umo, conversation_id, page=1, page_size=10
    ):
        return self.rows[:page_size], self.total

    async def append_plugin_event(self, event_type, data, *, cid, event_id=None):
        self.plugin_events.append((event_type, data, cid))
        return "event-0001"

    async def get_conversation(self, umo, cid):
        return self.conversation


class FakeDecisionService:
    """记录 decision.yes_no 调用并返回固定结果。"""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.answer = True

    async def yes_no(self, **kwargs):
        self.calls.append(kwargs)
        return self.answer


class FakeServiceHandle:
    """插件间服务的假句柄。"""

    async def echo(self, text: str) -> str:
        return f"[showcase] {text}"


class FakeServiceRegistry:
    """记录 provide/require 调用，不经过真实的 ContextVar 生命周期。"""

    def __init__(self) -> None:
        self.provided: list[tuple[type, object]] = []
        self.required: list[tuple[str, str]] = []

    def provide(self, *registrations):
        self.provided.extend(registrations)

    async def require(self, plugin_id: str, service_id: str, timeout: float = 5):
        self.required.append((plugin_id, service_id))
        if plugin_id != MODULE.PLUGIN_ID or service_id != MODULE.SERVICE_ID:
            from astrbot.api.star import ServiceUnavailableError

            raise ServiceUnavailableError(f"{plugin_id}:{service_id}")
        return FakeServiceHandle()


class FakeAgentService:
    """记录 run_turn 调用并立即返回一个已完成的结果。"""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def run_turn(self, **kwargs):
        self.calls.append(kwargs)
        return types.SimpleNamespace(
            result=self._result,
        )

    async def _result(self):
        return types.SimpleNamespace(status=types.SimpleNamespace(value="completed"))


class FakeContext:
    """记录注册动作的假 Context。"""

    def __init__(self) -> None:
        self.web_apis: list[str] = []
        self.tools: list = []
        self.calls: list[tuple[str, str]] = []
        self.outgoing: list[str] = []
        self.platforms: dict[str, object] = {}
        self.manager = types.SimpleNamespace(func_list=[])
        self.cron_manager = FakeCronManager()
        self.conversations = FakeConversationManager()
        self.conversation_manager = self.conversations
        self.service = FakeServiceRegistry()
        self.agent = FakeAgentService()
        self.reloads: list[str] = []
        self.reload_result: tuple[bool, str | None] = (True, None)
        self.locale = "zh-CN"
        self.decision = FakeDecisionService()

    def get_platform(self, platform_type):
        """只按平台类型（meta().name）查找，和真实 Context 的字符串分支一致。"""
        return self.platforms.get(platform_type)

    def register_web_api(self, route, handler, methods, desc):
        self.web_apis.append(route)

    def add_llm_tools(self, *tools):
        self.tools.extend(tools)

    def get_llm_tool_manager(self):
        return self.manager

    async def activate_llm_tool_async(self, name):
        self.calls.append(("activate", name))
        return True

    async def deactivate_llm_tool_async(self, name):
        self.calls.append(("deactivate", name))
        return True

    async def send_message(self, umo, chain):
        self.outgoing.append(umo)
        return True

    async def reload_star(self, name):
        self.reloads.append(name)
        return self.reload_result

    async def get_locale(self, umo=None):
        return self.locale


class FakeStorage:
    """模拟 ``context.storage``（AstrBot 4.30.5 之后的 master）。"""

    def __init__(self) -> None:
        self.data: dict[str, object] = {}

    async def get(self, key, default=None):
        return self.data.get(key, default)

    async def set(self, key, value):
        self.data[key] = value

    async def keys(self):
        return sorted(self.data)


class FakeContextWithStorage(FakeContext):
    """带 ``storage`` 属性的假 Context，用于测试能力探测分支。"""

    def __init__(self) -> None:
        super().__init__()
        self._storage = FakeStorage()

    @property
    def storage(self):
        return self._storage


class FakeSp:
    """替代 astrbot.api.sp 的内存实现。"""

    def __init__(self) -> None:
        self.data: dict[tuple[str, str], object] = {}

    async def session_put(self, umo, key, value):
        self.data[(umo, key)] = value

    async def session_get(self, umo, key, default=None):
        return self.data.get((umo, key), default)

    async def session_remove(self, umo, key):
        self.data.pop((umo, key), None)


class FakeEvent:
    def __init__(self, text: str = "", umo: str = "test:private:m1") -> None:
        self._text = text
        self.unified_msg_origin = umo
        self.message_str = text
        self.reacted: list[str] = []
        self.typing: list[str] = []
        self.llm_flags: list[bool] = []
        self.extras: dict[str, object] = {}
        self.sent: list[str] = []
        self.streamed: list = []
        self.request_kwargs: dict = {}
        self.message_obj = types.SimpleNamespace(message_id=12345)
        self._result = types.SimpleNamespace(chain=[])
        self._interaction = None
        self._ui_interaction = None

    def set_button_interaction(
        self, action_id: str, data=None, message_id: str = "m-1"
    ):
        self._interaction = types.SimpleNamespace(
            action_id=action_id,
            data=data,
            interaction_id="i-1",
            source_message_id=message_id,
        )
        return self

    def get_message_str(self) -> str:
        return self._text

    def get_platform_name(self) -> str:
        return "test-platform"

    def plain_result(self, text):
        return text

    def image_result(self, url_or_path):
        return f"IMAGE:{url_or_path}"

    def chain_result(self, chain):
        return {"chain": list(chain)}

    def get_button_interaction(self):
        return self._interaction

    def set_ui_interaction(self, action_id: str, data=None, view_data=None):
        self._ui_interaction = types.SimpleNamespace(
            action_id=action_id,
            data=data,
            view=types.SimpleNamespace(data=view_data or {}),
        )
        return self

    def get_ui_interaction(self):
        return self._ui_interaction

    def view_result(self, **kwargs):
        return types.SimpleNamespace(**kwargs)

    def set_extra(self, key, value):
        self.extras[key] = value

    def get_extra(self, key, default=None):
        return self.extras.get(key, default)

    def get_result(self):
        return self._result

    def request_llm(self, **kwargs):
        self.request_kwargs = kwargs
        return "REQUEST_SENTINEL"

    async def react(self, emoji):
        self.reacted.append(emoji)

    async def send_typing(self):
        self.typing.append("start")

    async def stop_typing(self):
        self.typing.append("stop")

    def should_call_llm(self, flag):
        self.llm_flags.append(flag)

    async def send(self, chain):
        self.sent.append(str(chain))

    async def send_streaming(self, generator, use_fallback=False):
        self.streamed = [chunk async for chunk in generator]


def build(features=None, context_cls=FakeContext, **overrides):
    """按给定特性开关实例化插件，并把 KV 换成内存实现。"""
    config = AstrBotConfig(
        config_path=str(Path(tempfile.mkdtemp()) / "cfg.json"), schema=SCHEMA
    )
    config["enabled_features"] = list(
        features if features is not None else ALL_FEATURES
    )
    for key, value in overrides.items():
        config[key] = value
    context = context_cls()
    plugin = MODULE.ShowcasePlugin(context=context, config=config)
    star_map[MODULE_NAME].star_cls = plugin
    star_map[MODULE_NAME].name = PLUGIN_ROOT.name

    kv: dict[str, object] = {}

    async def put(key, value):
        kv[key] = value

    async def get(key, default=None):
        return kv.get(key, default)

    async def delete(key):
        kv.pop(key, None)

    plugin.put_kv_data, plugin.get_kv_data, plugin.delete_kv_data = put, get, delete
    return plugin, context


def collect(handler):
    """把指令 handler 的产出收集成列表（兼容 async generator 与 coroutine）。"""
    if hasattr(handler, "__anext__"):

        async def run():
            return [item async for item in handler]

    else:

        async def run():
            return [await handler]

    return asyncio.run(run())


# ---------------- 注册面 ----------------


def test_web_api_路由已注册():
    _, context = build()
    assert context.web_apis == [
        f"/{PLUGIN_ROOT.name}/ping",
        f"/{PLUGIN_ROOT.name}/state",
        f"/{PLUGIN_ROOT.name}/commands",
        f"/{PLUGIN_ROOT.name}/kv",
        f"/{PLUGIN_ROOT.name}/upload",
        f"/{PLUGIN_ROOT.name}/download",
        f"/{PLUGIN_ROOT.name}/stream",
    ]


def test_勾选agent时注册类式工具():
    _, context = build()
    assert [tool.name for tool in context.tools] == [
        "showcase_status",
        "showcase_slow_report",
    ]


def test_后台任务型工具的声明():
    plugin, _ = build()
    assert plugin.slow_tool.is_background_task is True
    assert plugin.status_tool.is_background_task is False


def test_未勾选agent时不注册类式工具():
    _, context = build(["hooks"])
    assert context.tools == []


def test_所有handler都在主模块注册():
    names = {
        md.handler_name
        for md in star_handlers_registry
        if md.handler_module_path == MODULE_NAME
    }
    for expected in (
        "showcase_hello",
        "showcase_wizard",
        "showcase_push_on",
        "showcase_recall",
        "showcase_cron_add",
        "showcase_pipeline",
        "showcase_history",
        "showcase_version",
        "showcase_service",
        "showcase_reload",
        "showcase_chat_view",
        "showcase_chat_view_increment",
        "showcase_agent_run",
    ):
        assert expected in names
    # 子模块里不允许出现被装饰的 handler（star_map 索引会找不到）
    others = [
        md.handler_name
        for md in star_handlers_registry
        if md.handler_module_path != MODULE_NAME
        and md.handler_module_path.startswith(PLUGIN_ROOT.name)
    ]
    assert others == []


# ---------------- 配置与 i18n ----------------


def test_读取配置与默认值():
    plugin, _ = build()
    assert plugin.enabled is True
    assert plugin.cooldown_seconds == 5
    assert plugin.session_timeout_seconds == 30
    assert plugin.push_interval == 60
    assert plugin.max_lines == 25
    assert plugin.cron_expression == "*/30 * * * *"
    assert plugin.reply_prefix == ""
    assert plugin.inject_context is False


def test_配置摘要行数与截断():
    plugin, _ = build()
    plugin.config["advanced"]["max_lines"] = 25
    plugin.max_lines = 25
    full = str(collect(plugin.showcase_config(FakeEvent()))[0])
    assert "已截断" not in full
    assert "advanced.rule_limit" in full
    assert "cron_expression" in full
    assert "demo_umo" in full and "demo_sender" in full
    assert "advanced.collapsed" in full

    plugin, _ = build()
    plugin.config["advanced"]["max_lines"] = 5
    plugin.max_lines = 5
    short = str(collect(plugin.showcase_config(FakeEvent()))[0])
    assert "已截断" in short
    assert len(short.splitlines()) == 6  # 5 行正文 + 1 行截断提示


@pytest.mark.parametrize("locale", ["zh-CN", "en-US", "ja-JP"])
def test_i18n取词(locale):
    plugin, _ = build()
    assert plugin._t("metadata.display_name", locale, "缺") != "缺"
    assert plugin._t("views.showcase.title", locale, "缺") != "缺"
    assert plugin._t("views.showcase_counter.title", locale, "缺") != "缺"


def test_i18n缺失时回退():
    plugin, _ = build()
    assert plugin._t("metadata.display_name", "xx-XX", "回退值") == "回退值"


# ---------------- 指令行为 ----------------


def test_小交互API():
    plugin, _ = build()
    event = FakeEvent()
    collect(plugin.showcase_react(event))
    assert event.reacted == ["🫡"]

    event = FakeEvent()
    collect(plugin.showcase_silent(event, "只回这一句"))
    assert event.llm_flags == [False]


def test_会话级状态与插件级状态隔离():
    plugin, _ = build()
    MODULE.sp = FakeSp()
    try:
        collect(plugin.showcase_memo_set(FakeEvent("买牛奶", umo="u1"), "买牛奶"))
        assert MODULE.sp.data[("u1", "memo")] == "买牛奶"
        other = str(collect(plugin.showcase_memo_get(FakeEvent(umo="u2")))[0])
        assert "None" in other
        collect(plugin.showcase_memo_del(FakeEvent(umo="u1")))
        assert ("u1", "memo") not in MODULE.sp.data
    finally:
        MODULE.sp = importlib.import_module("astrbot.api").sp


def test_工具运行时开关():
    plugin, context = build()
    context.manager.func_list = [plugin.status_tool]
    collect(plugin.showcase_tools(FakeEvent(), "off"))
    assert context.calls == [("deactivate", "showcase_status")]


def test_推送订阅与退订():
    async def flow():
        plugin, _ = build(push_interval_seconds=30)
        event = FakeEvent(umo="test:private:P")
        await plugin.showcase_push_on(event).__anext__()
        targets = await plugin.push.targets()
        running = plugin.push.running
        await plugin.push.stop()
        return targets, running

    targets, running = asyncio.run(flow())
    assert targets == ["test:private:P"]
    assert running is True


def test_向导状态机():
    plugin, _ = build(session_timeout_seconds=15)
    controller = types.SimpleNamespace(kept=[], stopped=False)
    controller.keep = lambda timeout=0, reset_timeout=False: controller.kept.append(
        (timeout, reset_timeout)
    )
    controller.stop = lambda error=None: setattr(controller, "stopped", True)

    asyncio.run(plugin.wizard.handle(controller, FakeEvent("第一句", umo="u1")))
    assert controller.kept == [(15, True)]
    assert controller.stopped is False

    asyncio.run(plugin.wizard.handle(controller, FakeEvent("第二句", umo="u1")))
    assert controller.stopped is True


def test_agent未配置模型时给出提示():
    plugin, _ = build()
    out = str(collect(plugin.showcase_agent(FakeEvent(), "查询状态"))[0])
    assert "chat_provider_id" in out


def test_模糊过滤器对指令本身放行():
    plugin, _ = build()
    filter_instance = MODULE.FuzzyKeywordFilter()
    assert filter_instance.filter(FakeEvent("/showcase-fuzzy"), None) is True
    assert filter_instance.filter(FakeEvent("hello world"), None) is False


def test_消息规则命中与未命中():
    plugin, _ = build(
        rules=[{"__template_key": "keyword", "pattern": "报时", "reply": "现在是整点"}]
    )
    assert plugin._match_rules("帮我报时") == "现在是整点"
    assert plugin._match_rules("随便说说") is None


def test_pipeline交给会话管线():
    plugin, _ = build()
    event = FakeEvent()
    assert collect(plugin.showcase_pipeline(event, "你好")) == ["REQUEST_SENTINEL"]
    assert event.request_kwargs["prompt"] == "你好"


def test_history读取对话上下文():
    plugin, context = build()
    context.conversation_manager.cid = "cid-12345678"
    context.conversation_manager.rows = ["User: 你好", "Assistant: 你好呀"]
    context.conversation_manager.total = 2
    out = str(collect(plugin.showcase_history(FakeEvent()))[0])
    assert "User: 你好" in out
    assert "共 2 条" in out


def test_history无会话时给出提示():
    plugin, _ = build()
    out = str(collect(plugin.showcase_history(FakeEvent()))[0])
    assert "还没有对话记录" in out


def test_extras与钩子改写消息链():
    from astrbot.api.message_components import Plain

    plugin, _ = build(reply_prefix="【前缀】")
    event = FakeEvent()
    collect(plugin.showcase_extras(event, "附加说明"))
    assert event.get_extra("showcase_note") == "附加说明"

    event.get_result().chain.append(Plain("正文"))
    asyncio.run(plugin.on_decorating_result(event))
    texts = [getattr(component, "text", "") for component in event.get_result().chain]
    assert texts[0] == "【前缀】"
    assert any("附加说明" in text for text in texts)


def test_按需注入临时上下文():
    plugin, _ = build(inject_context=True)
    req = types.SimpleNamespace(prompt="hi", contexts=[], extra_user_content_parts=[])
    asyncio.run(plugin.on_llm_request(FakeEvent(), req))
    assert len(req.extra_user_content_parts) == 1

    plugin, _ = build()
    req2 = types.SimpleNamespace(prompt="hi", contexts=[], extra_user_content_parts=[])
    asyncio.run(plugin.on_llm_request(FakeEvent(), req2))
    assert req2.extra_user_content_parts == []


def test_cron注册执行与删除():
    async def flow():
        plugin, context = build()
        job_id = await plugin.cron.add("test:private:C", "*/5 * * * *")
        listing = await plugin.cron.describe()
        ran = await plugin.cron.run_now()
        deleted = await plugin.cron.delete()
        return job_id, listing, ran, deleted, context

    job_id, listing, ran, deleted, context = asyncio.run(flow())
    manager = context.cron_manager
    assert manager.added[0]["cron_expression"] == "*/5 * * * *"
    assert manager.added[0]["payload"] == {"umo": "test:private:C"}
    assert "showcase-test:private:C" in listing
    assert ran is True and manager.ran == [job_id]
    assert deleted is True and manager.deleted == [job_id]


def test_cron回调按payload推送():
    async def flow():
        plugin, context = build()
        await plugin.cron.add("test:private:C", "*/5 * * * *")
        handler = context.cron_manager.added[0]["handler"]
        # CronJobManager 的调用约定是 handler(**payload)
        await handler(**context.cron_manager.added[0]["payload"])
        return context

    context = asyncio.run(flow())
    assert context.outgoing == ["test:private:C"]


def test_流式发送():
    plugin, _ = build()
    event = FakeEvent()
    collect(plugin.showcase_stream(event))
    assert [chain.get_plain_text() for chain in event.streamed] == [
        "流式第 1/3 块…",
        "流式第 2/3 块…",
        "流式第 3/3 块…",
    ]


def test_平台原生撤回():
    plugin, _ = build()
    event = FakeEvent()
    event.calls = []
    event.bot = types.SimpleNamespace(
        api=types.SimpleNamespace(
            call_action=lambda name, **kw: _record(event, name, kw)
        )
    )
    collect(plugin.showcase_recall(event))
    assert event.calls == [("delete_msg", {"message_id": 12345})]


async def _record(event, name, kwargs):
    event.calls.append((name, kwargs))
    return {"status": "ok"}


# ---------------- 特性开关（enabled_features） ----------------


def test_count_hook按特性开关放行():
    plugin, _ = build()
    assert plugin.count_hook("x", "hooks") is True
    assert plugin.count_hook("x", "llm_tool") is True
    assert plugin.hook_counts["x"] == 2

    plugin, _ = build(["message"])
    assert plugin.count_hook("x", "hooks") is False
    assert plugin.count_hook("x", "llm_tool") is False


def test_未勾选push时不订阅():
    async def flow():
        plugin, _ = build(["hooks"])
        await plugin.showcase_push_on(FakeEvent(umo="test:private:X")).__anext__()
        return await plugin.push.targets()

    assert asyncio.run(flow()) == []


def test_state未勾选storage时不写KV():
    plugin, _ = build(["hooks", "message"])
    written: list[str] = []
    plugin.put_kv_data = _recorder(written)
    out = str(collect(plugin.showcase_state(FakeEvent()))[0])
    assert written == []
    assert "未勾选 storage" in out


def _recorder(sink):
    async def put(key, value):
        sink.append(key)

    return put


def test_card使用本地路径渲染():
    plugin, _ = build()
    captured: dict = {}

    async def fake_render(tmpl, data, return_url=True, options=None):
        captured["return_url"] = return_url
        return "/tmp/fake.png"

    plugin.html_render = fake_render
    event = FakeEvent()
    out = collect(plugin.showcase_card(event))
    # 用本地路径而不是渲染端点 URL：平台不一定能访问后者
    assert captured["return_url"] is False
    assert str(out[0]) == "IMAGE:/tmp/fake.png"


# ---------------- 插件自带的平台适配器（platform_demo.py） ----------------


def test_假平台适配器已注册进平台注册表():
    assert MODULE.platform_demo.is_registered() is True
    entry = next(meta for meta in platform_registry if meta.name == FAKE_ADAPTER)
    tmpl = entry.default_config_tmpl
    # register_platform_adapter 自动补齐的三个键：type / enable / id
    assert tmpl["type"] == FAKE_ADAPTER
    assert tmpl["id"] == FAKE_ADAPTER
    assert tmpl["enable"] is False, "默认不启用：实例建好后还要手动打开"
    assert entry.adapter_display_name == "Showcase Fake Platform"
    assert entry.logo_path == "logo.png"
    assert entry.support_streaming_message is False
    assert set(entry.config_metadata) == {"token", "bot_name"}
    assert entry.config_metadata["token"]["secret"] is True
    assert entry.i18n_resources["en-US"]["bot_name"]["hint"]
    # 注销靠模块路径前缀匹配，必须落在本插件目录下
    assert entry.module_path.startswith(PLUGIN_ROOT.name)


def test_假平台能注入消息并记录发出的内容():
    async def flow():
        queue: asyncio.Queue = asyncio.Queue()
        adapter = PLATFORM_MODULE.ShowcaseFakePlatform(
            {
                "id": FAKE_ADAPTER,
                "type": FAKE_ADAPTER,
                "enable": True,
                "token": "demo-token",
                "bot_name": "demo-bot",
            },
            {},
            queue,
        )
        assert adapter.meta().name == FAKE_ADAPTER
        assert adapter.meta().id == FAKE_ADAPTER

        # run() 是平台主循环：核心会把它包成 task，这里验证 terminate() 能让它正常退出
        task = asyncio.create_task(adapter.run())
        await asyncio.sleep(0)

        umo = adapter.inject("hello")
        assert umo == f"{FAKE_ADAPTER}:FriendMessage:showcase-user"
        event = queue.get_nowait()
        assert event.message_str == "hello"
        assert event.message_obj.self_id == "demo-bot"
        assert event.get_sender_id() == "showcase-user"

        # 事件“发消息”= 适配器把内容记下来（真实适配器在这里调平台 SDK）
        await event.send(MessageChain([Plain(text="pong")]))
        assert "pong" in adapter.outbox_text()

        await adapter.terminate()
        await asyncio.wait_for(task, timeout=1)
        assert adapter.injected == 1

    asyncio.run(flow())


def test_adapter指令在实例缺失时给出创建指引():
    plugin, context = build()
    assert context.platforms == {}
    out = str(collect(plugin.showcase_adapter_status(FakeEvent()))[0])
    assert "平台实例：还没有" in out
    assert "消息平台类别" in out
    for handler, args in (
        (plugin.showcase_adapter_inject, ("你好",)),
        (plugin.showcase_adapter_log, ()),
    ):
        assert "假平台还没有实例" in str(collect(handler(FakeEvent(), *args))[0])


def test_adapter指令在实例存在时正常工作():
    plugin, context = build()
    adapter = PLATFORM_MODULE.ShowcaseFakePlatform(
        {"id": FAKE_ADAPTER, "type": FAKE_ADAPTER, "enable": True}, {}, asyncio.Queue()
    )
    context.platforms[FAKE_ADAPTER] = adapter

    status = str(collect(plugin.showcase_adapter_status(FakeEvent()))[0])
    assert "平台实例：已创建（showcase_fake）" in status

    injected = str(
        collect(plugin.showcase_adapter_inject(FakeEvent(), "/showcase hello"))[0]
    )
    assert f"{FAKE_ADAPTER}:FriendMessage:showcase-user" in injected
    assert adapter.injected == 1

    log = str(collect(plugin.showcase_adapter_log(FakeEvent()))[0])
    assert "还没发出过消息" in log


def test_adapter指令找不到第三方平台实例时不误判():
    plugin, context = build()
    context.platforms[FAKE_ADAPTER] = types.SimpleNamespace(meta=lambda: None)
    out = str(collect(plugin.showcase_adapter_status(FakeEvent()))[0])
    assert "平台实例：还没有" in out


# ---------------- 交互按钮（feat/buttons 分支） ----------------


def test_button指令发的是四种样式加回调链接():
    plugin, _ = build()
    chain = collect(plugin.showcase_button(FakeEvent()))[0]["chain"]
    assert isinstance(chain[0], Plain)

    rows = [item for item in chain if isinstance(item, ActionRow)]
    assert len(rows) == 2

    # 第一排：四种样式各一个，全部是回调按钮
    styles = [button.style for button in rows[0].buttons]
    assert styles == [
        Button.Style.DEFAULT,
        Button.Style.PRIMARY,
        Button.Style.SUCCESS,
        Button.Style.DANGER,
    ]
    for button in rows[0].buttons:
        assert button.id.startswith(MODULE.BUTTON_ACTION_STYLE_PREFIX)
        assert isinstance(button.action, Button.CallbackAction)
        assert button.action.data == {"style": button.style.value}

    # 第二排：回调 + 链接，带有效期与回退文案
    assert rows[1].action_timeout == MODULE.BUTTON_TIMEOUT_SECONDS
    assert rows[1].fallback_text
    assert [button.id for button in rows[1].buttons] == [
        MODULE.BUTTON_ACTION_CONFIRM,
        MODULE.BUTTON_ACTION_DOCS,
    ]
    assert isinstance(rows[1].buttons[0].action, Button.CallbackAction)
    assert rows[1].buttons[0].action.data == {"demo": True}
    assert isinstance(rows[1].buttons[1].action, Button.UrlAction)
    assert rows[1].buttons[1].action.url.startswith("https://")


def test_button回显action_id与data():
    plugin, _ = build()
    event = FakeEvent().set_button_interaction(
        MODULE.BUTTON_ACTION_CONFIRM, {"demo": True}
    )
    out = str(collect(plugin.showcase_button_confirm(event))[0])
    assert MODULE.BUTTON_ACTION_CONFIRM in out
    assert "'demo': True" in out
    assert "m-1" in out


def test_button回调缺数据时不炸():
    plugin, _ = build()
    out = str(collect(plugin.showcase_button_confirm(FakeEvent()))[0])
    assert "没有收到按钮回调数据" in out


def test_通配按钮处理器只认本插件的样式前缀():
    plugin, _ = build()
    hit = FakeEvent().set_button_interaction(
        f"{MODULE.BUTTON_ACTION_STYLE_PREFIX}danger", {"style": "danger"}
    )
    out = str(collect(plugin.showcase_button_style(hit))[0])
    assert "danger" in out and "showcase:style:danger" in out

    # 别的插件/核心的按钮：静默忽略（不能抢答）
    other = FakeEvent().set_button_interaction("other_plugin:ok", {"x": 1})
    assert collect(plugin.showcase_button_style(other)) == []
    # 没有交互数据时同样静默
    assert collect(plugin.showcase_button_style(FakeEvent())) == []


# ---------------- AstrBot 4.30 新增扩展点 ----------------


def test_initialize提供类型化插件服务():
    plugin, context = build(["hooks"])
    asyncio.run(plugin.initialize())
    assert len(context.service.provided) == 1
    contract, implementation = context.service.provided[0]
    assert contract.__name__ == "ShowcaseEchoService"
    assert asyncio.run(implementation.echo("你好")) == "[showcase] 你好"


def test_service指令通过require调用服务():
    plugin, context = build(["hooks"])
    asyncio.run(plugin.initialize())
    out = str(collect(plugin.showcase_service(FakeEvent(), "你好"))[0])
    assert "[showcase] 你好" in out
    assert context.service.required == [(MODULE.PLUGIN_ID, MODULE.SERVICE_ID)]


def test_version指令读取当前版本():
    plugin, _ = build(["hooks"])
    out = str(collect(plugin.showcase_version(FakeEvent()))[0])
    assert "AstrBot Core 版本：" in out
    assert out.split("：", 1)[1].strip()
    assert "context.storage = 不可用" in out
    assert "context.agent = 可用" in out
    assert "context.get_locale = 可用" in out


def test_version指令在旧上下文显示不可用能力():
    plugin, context = build(["hooks"])
    monkeypatch = pytest.MonkeyPatch()
    try:
        del context.agent
        del context.service
        monkeypatch.delattr(FakeContext, "reload_star")
        out = str(collect(plugin.showcase_version(FakeEvent()))[0])
        assert "context.agent = 不可用" in out
        assert "context.service = 不可用" in out
        assert "context.reload_star = 不可用" in out
    finally:
        monkeypatch.undo()


def test_storage指令在不支持的版本提示升级():
    plugin, _ = build()
    out = str(collect(plugin.showcase_storage(FakeEvent()))[0])
    assert "需要 AstrBot" in out
    assert "4.30.5 之后" in out


def test_storage指令在支持的版本写入并读取():
    plugin, context = build(context_cls=FakeContextWithStorage)
    out = str(collect(plugin.showcase_storage(FakeEvent()))[0])
    assert "showcase_storage_demo" in out
    assert "当前插件 keys = ['showcase_storage_demo']" in out
    assert context._storage.data["showcase_storage_demo"]["umo"] == "test:private:m1"


def test_旧版本对不可用功能给出升级提示():
    plugin, context = build()
    monkeypatch = pytest.MonkeyPatch()
    try:
        del context.agent
        out = str(collect(plugin.showcase_agent_run(FakeEvent(), "任务"))[0])
        assert ">=4.30.0" in out

        del context.service
        out = str(collect(plugin.showcase_service(FakeEvent(), "文本"))[0])
        assert ">=4.30.4" in out

        monkeypatch.delattr(FakeContext, "reload_star")
        out = str(collect(plugin.showcase_reload(FakeEvent(), "other"))[0])
        assert ">=4.30.4" in out

        monkeypatch.delattr(FakeEvent, "view_result")
        out = str(collect(plugin.showcase_chat_view(FakeEvent()))[0])
        assert ">=4.30.0" in out

        del context.decision
        out = str(collect(plugin.showcase_decision(FakeEvent(), "问题"))[0])
        assert ">=4.29.4" in out

        monkeypatch.delattr(FakeConversationManager, "append_plugin_event")
        context.conversation_manager.cid = "cid-legacy"
        out = str(collect(plugin.showcase_conversation(FakeEvent()))[0])
        assert ">=4.30.0" in out
    finally:
        monkeypatch.undo()


def test_history在旧上下文回退conversation_manager():
    plugin, context = build(["hooks"])
    context.conversation_manager.cid = "cid-legacy"
    context.conversation_manager.rows = ["User: hi"]
    context.conversation_manager.total = 1
    del context.conversations
    out = str(collect(plugin.showcase_history(FakeEvent()))[0])
    assert "User: hi" in out


def test_locale指令按系统语言返回():
    plugin, context = build(["hooks"])
    context.locale = "en-US"
    out = str(collect(plugin.showcase_locale(FakeEvent()))[0])
    assert "locale = en-US" in out
    assert "plugin's English localization" in out

    context.locale = "zh-CN"
    out = str(collect(plugin.showcase_locale(FakeEvent()))[0])
    assert "locale = zh-CN" in out
    assert "简体中文文案" in out


def test_i18n指令默认使用系统语言():
    plugin, context = build(["hooks"])
    context.locale = "en-US"
    out = str(collect(plugin.showcase_i18n(FakeEvent()))[0])
    assert "system_locale = en-US" in out
    assert "locale = en-US" in out


def test_locale在旧版本回退中文():
    plugin, _ = build(["hooks"])
    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.delattr(FakeContext, "get_locale")
        out = str(collect(plugin.showcase_locale(FakeEvent()))[0])
        assert "locale = zh-CN" in out
        assert "简体中文文案" in out
        assert ">=4.30.0" in out
    finally:
        monkeypatch.undo()


def test_agent_run提交编程式输入():
    plugin, context = build()
    out = str(collect(plugin.showcase_agent_run(FakeEvent(), "查询状态"))[0])
    assert len(context.agent.calls) == 1
    call = context.agent.calls[0]
    assert call["umo"] == "test:private:m1"
    assert call["input_message"][0].text == "查询状态"
    assert call["metadata"] == {"showcase": {"command": "agent-run"}}
    assert "status=completed" in out


def test_reload指令调用reload_star():
    plugin, context = build(["hooks"])
    out = str(collect(plugin.showcase_reload(FakeEvent(), "other_plugin"))[0])
    assert context.reloads == ["other_plugin"]
    assert "已重载" in out

    collect(plugin.showcase_reload(FakeEvent(), MODULE.PLUGIN_NAME))
    assert context.reloads == ["other_plugin"]

    context.reload_result = (False, "boom")
    failed = str(collect(plugin.showcase_reload(FakeEvent(), "other_plugin"))[0])
    assert "boom" in failed


def test_decision指令调用判断模型():
    plugin, context = build(["hooks"])
    out = str(collect(plugin.showcase_decision(FakeEvent("问题"), "需要回复吗"))[0])
    assert len(context.decision.calls) == 1
    call = context.decision.calls[0]
    assert call["question"] == "需要回复吗"
    assert call["state"] == "问题"
    assert "判断结果：是" in out

    context.decision.answer = False
    out = str(collect(plugin.showcase_decision(FakeEvent(), "另一个问题"))[0])
    assert "判断结果：否" in out


def test_conversation指令写入插件事件():
    plugin, context = build(["hooks"])
    conversations = context.conversation_manager
    conversations.cid = "cid-12345678"
    conversations.conversation = types.SimpleNamespace(
        title="演示对话", history='[{"role": "user"}]'
    )
    out = str(collect(plugin.showcase_conversation(FakeEvent()))[0])
    assert len(conversations.plugin_events) == 1
    event_type, data, cid = conversations.plugin_events[0]
    assert event_type == "showcase.demo"
    assert data["umo"] == "test:private:m1"
    assert cid == "cid-12345678"
    assert "event_id=event-0001" in out
    assert "演示对话" in out
    assert "history 长度：18" in out


def test_conversation指令无对话时提示():
    plugin, _ = build(["hooks"])
    out = str(collect(plugin.showcase_conversation(FakeEvent()))[0])
    assert "还没有对话记录" in out


def test_workbench指令创建视图():
    plugin, _ = build(["hooks"])
    created = collect(plugin.showcase_workbench(FakeEvent()))[0]
    assert created.name == "showcase_workbench"
    assert created.data["note"]
    assert created.text


def test_chat_view创建与回调():
    plugin, _ = build()
    created = collect(plugin.showcase_chat_view(FakeEvent()))[0]
    assert created.name == MODULE.CHAT_VIEW_NAME
    assert created.data == {"count": 0}
    assert created.text

    increment_event = FakeEvent().set_ui_interaction(
        MODULE.CHAT_VIEW_ACTION_INCREMENT, {"amount": 2}, {"count": 3}
    )
    updated = collect(plugin.showcase_chat_view_increment(increment_event))[0]
    assert updated.data == {"count": 5}

    reset_event = FakeEvent().set_ui_interaction(
        MODULE.CHAT_VIEW_ACTION_RESET, {}, {"count": 5}
    )
    assert collect(plugin.showcase_chat_view_reset(reset_event))[0].data == {"count": 0}
    assert collect(plugin.showcase_chat_view_increment(FakeEvent())) == []


def test_metadata声明版本分类与视图():
    metadata = (PLUGIN_ROOT / "metadata.yaml").read_text(encoding="utf-8")
    assert 'astrbot_version: ">=4.29.4"' in metadata
    assert "category: utility" in metadata
    assert "name: showcase_counter" in metadata
    assert "target: chat_message" in metadata
    assert "name: showcase_workbench" in metadata
    assert "target: chat_workbench_with_launcher" in metadata
    assert (PLUGIN_ROOT / "views" / "showcase" / "index.html").is_file()
    assert (PLUGIN_ROOT / "views" / "showcase_counter" / "index.html").is_file()
    assert (PLUGIN_ROOT / "views" / "showcase_workbench" / "index.html").is_file()
