from .ctx import PluginContext

class TuiContext(PluginContext):
    """用于直接接管终端的 TUI 插件，通过 HTTP 与宿主通信。"""
    def __init__(self, plugin_id: str, host_url: str) -> None:
        self.plugin_id = plugin_id
        self.host_url = host_url
        self.config: dict = {}

    def get_service(self, name: str) -> None:
        return None