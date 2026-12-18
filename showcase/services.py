"""插件间服务的示例实现（AstrBot 4.30.4+）。"""

from __future__ import annotations

from ..service_protocol import ShowcaseEchoService


class ShowcaseEchoServiceImpl(ShowcaseEchoService):
    """``ShowcaseEchoService`` 的同步内存实现。"""

    async def echo(self, text: str) -> str:
        """返回带插件前缀的回显文本。

        Args:
            text: 需要回显的文本。

        Returns:
            带 ``[showcase]`` 前缀的文本。
        """
        return f"[showcase] {text}"
