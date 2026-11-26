# Plugin OS 开发者手册 (Developer Guide)

欢迎来到 Plugin OS。本手册是你开发 Core Plugin、Sub Plugin 以及 TUI Plugin 的唯一指南。Plugin OS 是一个基于进程隔离、IPC 通信和强类型契约的微内核架构。在这里，你的代码运行在安全的独立沙箱中，通过 `ctx` 与宿主及其他插件交互。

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

    async def on_shutdown(self) -> None:
        """子进程即将被销毁前的最后清理。"""
        pass

    async def on_config_change(self, new_config: dict) -> None:
        """配置热重载时触发（由宿主的 LifecycleManager 触发）。"""
        pass
```

## 3. 核心 API：`ctx` 上下文

宿主在 `on_enable` 时注入 `PluginContext`，它是你与外界交互的唯一通道。

### 3.1 服务获取 `ctx.get_service()`

Plugin OS 的 Internal 模块（如 Storage）采用服务发现机制。你通过服务名称获取代理对象。

```python
storage = ctx.get_service("storage")
if storage:
    await storage.set("key", "value")
```

### 3.2 日志 `ctx.get_service("logger")`

日志会被自动序列化为 JSON 并发送给宿主。**严禁使用 `print()`，否则会触发安全违规。**
Plugin OS 提供了强类型的 `LogExtra` 来做审计扩展。如果 `LogExtra` 内部包含 `password`, `token` 等敏感词，宿主会自动将其脱敏为 `[REDACTED]`。

```python
from dataclasses import dataclass
from plugin_os_sdk import LogExtra

@dataclass
class LoginLog(LogExtra):
    user_id: str
    ip: str

logger = ctx.get_service("logger")
logger.info("User logged in", extra=LoginLog(user_id="123", ip="127.0.0.1"))
```

### 3.3 跨插件调用与能力发现

如果明确知道目标插件 ID，可以直接 `call`：

```python
result = await ctx.call("database_sub", "query_user", {"id": 123}, timeout=5.0)
```

如果你只关心“能力”而不关心“谁提供”，请使用 `resolve_capability`：

```python
auth_proxy = ctx.resolve_capability("verify", domain="auth")
if auth_proxy:
    result = await auth_proxy.call("verify", {"token": "abc"})
```

### 3.4 事件总线 (Event Bus)

支持跨插件的发布-订阅模式：

```python
# 发布事件
await ctx.emit("user.updated", {"user_id": 123})

# 订阅事件
async def on_user_update(source: str, payload: dict):
    logger.info(f"User updated by {source}: {payload}")
await ctx.subscribe("user.updated", on_user_update)
```

## 4. 异常处理规范 (极其重要)

**绝不允许静默吞噬异常**（如 `except Exception: pass`）。
所有被捕获的异常，必须根据其影响面进行处理：

1. **致命异常**：抛出异常，让 Runner 或宿主接管。
2. **可降级异常**：精准捕获特定异常（如 `OSError`），记录日志并向用户暴露降级提示。

```python
try:
    with open("/data/config.json", "r") as f:
        data = f.read()
except OSError as e:
    # 精准捕获，并记录错误，如果文件读取失败不能导致整个插件崩溃
    logger.error(f"Failed to read config file: {e}")
    data = "{}" # 降级到默认配置
```

## 5. 开发 TUI (Terminal UI) 插件

Plugin OS 支持开发直接接管终端的 TUI 插件（如 `core_tui`）。由于 TUI 框架（如 Textual）需要独占终端的 `stdin` 和 `stdout`，TUI 插件的运行模式与普通插件有所不同。

### 5.1 运行机制

- **数据面 (IPC)**：完全可用。你可以正常使用 `ctx.get_service("storage")` 和 `ctx.call()`。
- **控制面**：宿主的 `shutdown` 指令通过 IPC 发送，TUI 插件会自动拦截并退出。
- **日志面**：禁止使用 stdout 打印日志。`ctx.get_service("logger")` 返回一个本地内存队列的 `TuiLocalLogger`，它会将日志存入本地文件，并允许 UI 组件轮询拉取。

### 5.2 示例代码

```python
from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, RichLog
from plugin_os_sdk import BasePlugin, PluginContext, TuiLocalLogger

class MyDashboard(App):
    def __init__(self, ctx: PluginContext):
        super().__init__()
        self.ctx = ctx
        # Tui 专属的本地内存 Logger
        self.logger: TuiLocalLogger = ctx.get_service("logger")

    def compose(self) -> ComposeResult:
        yield Header()
        yield RichLog(id="log-panel")
        yield Footer()

    def on_mount(self):
        self.logger.info("Dashboard mounted.")
        # 定时从 Logger 中拉取日志渲染到 UI 面板
        self.set_interval(0.1, self.refresh_logs)

    def refresh_logs(self):
        panel = self.query_one("#log-panel", RichLog)
        for log in self.logger.pop_logs():
            panel.write(f"[{log['timestamp']}] {log['message']}")

class TuiPlugin(BasePlugin):
    async def on_enable(self, ctx: PluginContext):
        self.app = MyDashboard(ctx)

    async def run(self):
        # run() 方法会被 Runner 自动调用，接管终端
        await self.app.run_async()
```

## 6. 权限与沙箱约束

Plugin OS 采用 OS 级别的沙箱隔离。所有的权限（网络、文件读写）都必须在 `plugin.toml` 中显式声明。
**注意**：`Storage` 服务不占用 `fs_read` / `fs_write` 权限，因为它是通过宿主的内存或宿主的数据库进行操作，物理上并未访问你沙箱内的文件系统。

```toml
[permissions]
network = true # 允许网络（或者配置 allowlist 对象）
fs_read = ["/data/my_plugin"] # 允许读取此目录
fs_write = [] # 不允许写入任何目录
```
