"""插件间服务契约（AstrBot 4.30.4+）。

服务提供方在 ``initialize()`` 中调用 ``context.service.provide((契约, 实现))``，
消费方通过 ``context.service.require(plugin_id=..., service_id=...)`` 获取句柄。
契约使用 ``@service_contract`` 声明服务 ID，公开方法必须是异步方法并保留文档字符串。
"""

from __future__ import annotations

from typing import Protocol

from astrbot.api.star import service_contract


@service_contract("showcase-echo")
class ShowcaseEchoService(Protocol):
    """Showcase 提供的文本回显服务。"""

    async def echo(self, text: str) -> str:
        """返回带插件前缀的回显文本。

        Args:
            text: 需要回显的文本。

        Returns:
            带 ``[showcase]`` 前缀的文本。
        """
        ...
