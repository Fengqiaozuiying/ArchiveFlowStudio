"""图像转换模块定义。

旧核心中的图像转换仍由 CC 执行，本适配器先提供独立的配置和扩展点，
避免在配置协议建立前重复处理文件。
"""

from .module_api import ModuleDefinition, SettingDefinition


def execute(manager, settings):
    manager.logger.debug("图像转换已由兼容的 CC 流程处理")


MODULE = ModuleDefinition(
    name="image_conversion",
    display_name="图像转换",
    description="将匹配到的图像转换为指定格式。",
    settings=[
        SettingDefinition("patterns", "正则匹配字符串数组", "list", []),
        SettingDefinition("format",
                          "转换格式",
                          "choice",
                          "png",
                          choices=["png", "jpg"]),
    ],
    execute=execute,
    order=20,
    version="1.0",
)
