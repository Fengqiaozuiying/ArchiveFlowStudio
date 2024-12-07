from .localization import LocalizationManager
global local
lang = 'zh_cn'  # 'en_us' for English and 'zh_cn'for chinese
local_dir = r'.\LogFileAutoCleanZip\Simple_Localization\localization'
local = LocalizationManager(local_dir, lang)
