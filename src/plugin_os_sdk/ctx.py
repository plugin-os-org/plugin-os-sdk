from __future__ import annotations
import asyncio
from typing import Any, Protocol, Callable, Awaitable, runtime_checkable

@runtime_checkable
class CapabilityProxy(Protocol):
    async def call(self, method: str, params: dict[str, Any] | None = None, timeout: float | None = None) -> Any: ...

@runtime_checkable
class StorageFacade(Protocol):
    async def get(self, key: str) -> Any | None: ...
    async def get_many(self, keys: list[str]) -> dict[str, Any]: ...
    async def set(self, key: str, value: Any, idempotency_key: str | None = None) -> None: ...
    async def set_many(self, items: dict[str, Any]) -> None: ...
    async def list(self, prefix: str) -> list[str]: ...
    async def delete(self, key: str) -> None: ...

@runtime_checkable
class LoggerFacade(Protocol):
    def debug(self, message: str, extra: Any | None = None) -> None: ...
    def info(self, message: str, extra: Any | None = None) -> None: ...
    def warning(self, message: str, extra: Any | None = None) -> None: ...
    def error(self, message: str, extra: Any | None = None) -> None: ...

@runtime_checkable
class FsFacade(Protocol):
    def read(self, path: str) -> bytes: ...
    def write(self, path: str, data: bytes) -> None: ...

@runtime_checkable
class NetFacade(Protocol):
    async def request(self, url: str, method: str = "GET", headers: dict[str, str] | None = None, body: str | None = None) -> dict[str, Any]: ...

class PluginContext(Protocol):
    """插件在 on_enable 时拿到的上下文。"""
    plugin_id: str
    config: dict[str, Any]

    def get_service(self, name: str) -> Any | None:
        """获取 Internal 服务代理（如 'logger', 'storage', 'metrics'）。"""
        ...

    async def call(self, target: str, method: str, params: dict[str, Any] | None = None, timeout: float = 30.0) -> Any: ...
    async def emit(self, topic: str, payload: dict[str, Any]) -> None: ...
    async def subscribe(self, topic: str, handler: Callable[[str, dict[str, Any]], Awaitable[None]]) -> None: ...
    def resolve_capability(self, capability: str, domain: str | None = None) -> CapabilityProxy | None: ...

class BasePlugin:
    """插件基类。子类实现生命周期钩子，不直接操作宿主内部对象。"""
    async def on_enable(self, ctx: PluginContext) -> None:
        """注册路由、订阅事件、启动后台任务。"""
        pass

    async def on_disable(self) -> None:
        """释放 on_enable 中获取的资源。"""
        pass

    async def on_shutdown(self) -> None:
        """子进程退出前的最后清理。"""
        pass

    async def on_config_change(self, new_config: dict[str, Any]) -> None:
        """配置热重载时触发（需配合 LifecycleManager 的控制面指令）。"""
        pass