from .localization import LocalizationManager
global local
lang = 'en_us'  # 'en_us' for English and 'zh_cn'for chinese
local_dir = r'.\Modules\Simple_Localization\localization'
local = LocalizationManager(local_dir, lang)
