import os
import sys
from .localization import LocalizationManager

# 全局变量
global local
lang = 'en_us'  # 'en_us' for English and 'zh_cn' for chinese
#获取资源的绝对路径，兼容开发环境和PyInstaller打包环境
base = getattr(sys, "_MEIPASS", os.path.abspath("."))
local_dir = os.path.join(base, 'Modules', 'Simple_Localization',
                         'localization')
local = LocalizationManager(local_dir, lang)
