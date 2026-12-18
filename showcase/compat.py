"""跨 AstrBot 版本的兼容辅助函数。"""

from __future__ import annotations

from typing import Any


def get_core_version() -> str:
    """返回当前运行的 AstrBot Core 版本。

    ``astrbot.api.util.get_astrbot_version`` 自 4.30.5 起提供；更早版本回退到
    ``astrbot.__version__``。

    Returns:
        PEP 440 版本字符串。
    """
    try:
        from astrbot.api.util import get_astrbot_version
    except ImportError:
        from astrbot import __version__

        return __version__
    return get_astrbot_version()


def supports_storage_handle(context: Any) -> bool:
    """判断 ``context.storage`` 是否可用。

    ``context.storage`` 位于 AstrBot 4.30.5 之后的 master 提交中，尚未进入
    4.30.5 正式版。这里只检查类型上的属性，避免在插件作用域之外触发 property。

    Args:
        context: 插件上下文。

    Returns:
        类型上是否存在 ``storage`` 属性。
    """
    return hasattr(type(context), "storage")


async def get_session_locale(context: Any, umo: str) -> str:
    """读取当前会话的系统语言。

    ``context.get_locale(umo)`` 自 AstrBot 4.30.0 起提供，返回 ``zh-CN`` 或
    ``en-US``（读取 ``platform_settings.locale``，与 WebUI 界面语言无关）。
    更早版本或读取失败时回退到 ``zh-CN``。

    Args:
        context: 插件上下文。
        umo: 统一消息来源，用于解析会话实际生效的配置。

    Returns:
        语言代码。
    """
    get_locale = getattr(context, "get_locale", None)
    if get_locale is None:
        return "zh-CN"
    try:
        locale = await get_locale(umo)
    except Exception:  # noqa: BLE001 - 语言探测失败时保持可用
        return "zh-CN"
    return locale if isinstance(locale, str) and locale else "zh-CN"


def upgrade_hint(feature: str, required: str) -> str:
    """生成能力不可用时的升级提示。

    Args:
        feature: 功能名称。
        required: 所需版本或版本范围说明。

    Returns:
        包含当前运行版本与升级建议的文本。
    """
    return (
        f"{feature} 需要 AstrBot {required}，"
        f"当前运行版本为 {get_core_version()}，请升级 AstrBot。"
    )
