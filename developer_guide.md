# Plugin OS 开发者手册 (Developer Guide)

欢迎来到 Plugin OS。本手册是你开发 Core Plugin 与 Sub Plugin 的唯一指南。Plugin OS 是一个基于进程隔离、IPC 通信和强类型契约的微内核架构。

## 1. 目录结构与 Manifest 规范

每个插件必须包含一个 `plugin.toml` 定义自身的元数据、依赖和权限。

```toml
id = "my_plugin"
name = "My Awesome Plugin"
version = "1.0.0"
entry_module = "my_plugin.plugin"     # Python 模块路径
entry_class = "MyPlugin"              # 入口类名

[requires]
# 硬依赖：等待这些插件 ENABLED 后，本插件才启动
hard = ["database_sub"] 
# 软依赖：启动不阻塞，运行期动态解析能力
soft = ["capability:auth.verify_token"]

[provides]
# 声明本插件提供的能力，方便其他插件通过 resolve_capability 发现
capabilities = ["capability:my_feature.execute"]

[permissions]
# 沙箱权限（OS 级强制）
network = false
fs_read = ["/data/my_plugin"]
```

## 2. 插件基类与生命周期

你的插件入口必须继承自 `plugin_os_sdk.BasePlugin`。

```python
from plugin_os_sdk import BasePlugin, PluginContext

class MyPlugin(BasePlugin):
    async def on_enable(self, ctx: PluginContext) -> None:
        """插件启动时触发。此时宿主已完成握手，可以安全使用 ctx。"""
        self.ctx = ctx
        
    async def on_disable(self) -> None:
        """插件被主动停止时触发。用于释放内部资源。"""
        pass
```

## 3. 核心 API：`ctx` 上下文

宿主在 `on_enable` 时注入 `PluginContext`，它是你与外界交互的唯一通道。

### 3.1 日志 `ctx.get_service("logger")`

日志会被自动序列化为 JSON 并发送给宿主的 `loguru` 集群。**禁用 print()，否则会触发安全违规。**

```python
from dataclasses import dataclass
from plugin_os_sdk import LogExtra

@dataclass
class LoginLog(LogExtra):
    user_id: str
    ip: str

logger = ctx.get_service("logger")
logger.info("User logged in", extra=LoginLog(user_id="123", ip="127.0.0.1"))
# 如果 LogExtra 里包含 token, password 等敏感词，宿主会自动打码为 [REDACTED]
```

### 3.2 存储 `ctx.get_service("storage")`

基于私有命名空间的键值对存储。宿主的 SQLite 保证了并发安全，并提供了 LRU 缓存穿透。

```python
storage = ctx.get_service("storage")
await storage.set("user:123", {"name": "Alice", "role": "admin"})
user = await storage.get("user:123")
```

### 3.3 跨插件能力 `ctx.resolve_capability`

获取其他 Sub Plugin 提供的远程代理（CapabilityProxy）。

```python
auth_proxy = ctx.resolve_capability("verify", domain="auth")
if auth_proxy:
    result = await auth_proxy.call("verify", {"token": "abc"})
```

## 4. 异常处理与超时

- 跨插件调用默认超时为 30 秒，可通过 `timeout` 参数覆盖。
- 如果目标插件崩溃或网络断开，调用会抛出 `Exception("Connection closed")` 或 `TimeoutError`。你的业务代码需要妥善捕获。
