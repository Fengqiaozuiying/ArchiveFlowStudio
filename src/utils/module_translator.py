# src/utils/module_translator.py
"""
模块本地化工具 - 专为 ArchiveManager 和 Module 设计

与 Qt Translator 互补:
    - Translator      → GUI (QWidget), 基于 .qm 文件
    - ModuleTranslator → ArchiveManager + Module, 基于 JSON, 无 Qt 依赖

设计要点:
    1. 无 Qt 依赖 — run_command_line_mode 不需载入 PySide6
    2. 模块注册 — 每个模块提供 MODULE_TRANSLATIONS (key→fallback_value),
       registry.discover() 时自动注册. 运行时 JSON 中找不到 key 时使用 fallback.
    3. JSON 按模块划分 — key 采用 module_name.subkey 格式, 用户可在 JSON 中
       覆盖任意模块翻译, 未覆盖的部分使用注册时的 fallback.
    4. 回调通知 — change_language() 触发所有注册的 callback, GUI 可订阅并刷新模块显示名.
"""

import json
from pathlib import Path
from typing import Callable, Dict, List, Optional

from .constants import DEFAULT_LANGUAGE
from .path_utils import get_locales_dir


class ModuleTranslationManager:
    """
    模块本地化管理器

    用法:
        # 在 module_api 或模块发现时
        m_tr.register_module_translations("archive", {
            "AR_Start": "压缩任务开始执行...",   # fallback 值
            "AR_Stop": "压缩任务停止",
        })

        # 在模块内使用 (和原来一样)
        from src.utils.module_translator import module_translation as m_tr
        ctx.log(local["AR_Start"])
        ctx.log(local["archive.AR_Start"])   # 也可以带模块前缀

        # 切换语言
        module_translation.change_language("en_us")

        # 订阅语言变化
        def on_lang(lang):
            print(f"Language changed to {lang}")
        module_translation.add_change_language_callback(on_lang)
    """

    def __init__(self,
                 folder_path: Optional[str] = None,
                 language: str = DEFAULT_LANGUAGE):
        if folder_path is None:
            folder_path = str(get_locales_dir())

        self.folder_path = Path(folder_path)
        self.available_languages: List[str] = []
        self.language = language

        self._data: Dict[str, str] = {}
        self._fallback: Dict[str, str] = {}
        self._module_registry: Dict[str, Dict[str, str]] = {}
        self._callbacks: List[Callable[[str], None]] = []

        self._load_available_languages()
        self._check_bijectivity()
        self.change_language(language)

    # ------------------------------------------------------------------
    # 文件扫描
    # ------------------------------------------------------------------

    def _load_available_languages(self):
        if not self.folder_path.exists():
            self.folder_path.mkdir(parents=True, exist_ok=True)

        self.available_languages = []
        for file in self.folder_path.iterdir():
            if file.suffix == '.json':
                self.available_languages.append(file.stem)

    def _check_bijectivity(self):
        if len(self.available_languages) <= 1:
            return

        keys_list = []
        for lang in self.available_languages:
            file_path = self.folder_path / f"{lang}.json"
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    keys_list.append(set(data.keys()))

        if keys_list:
            base_keys = keys_list[0]
            for keys in keys_list[1:]:
                if keys != base_keys:
                    missing = base_keys - keys
                    extra = keys - base_keys
                    if missing:
                        print(f"警告: 语言文件 {base_keys} 缺少 {missing}")
                    if extra:
                        print(f"警告: 语言文件 {base_keys} 多余 {extra}")

    # ------------------------------------------------------------------
    # 模块注册
    # ------------------------------------------------------------------

    def register_module_translations(self, module_name: str,
                                     translations: Dict[str, str]):
        """
        注册模块翻译。

        Args:
            module_name: 模块名 (对应 ModuleDefinition.name)
            translations: {key: fallback_value} 字典
                key 可以是扁平的 (如 "AR_Start") 或带前缀的 (如 "archive.AR_Start")
                如果 JSON 中找不到对应 key, 就使用 fallback_value
        """
        self._module_registry[module_name] = dict(translations)

        for key, fallback_value in translations.items():
            if '.' not in key:
                full_key = f"{module_name}.{key}"
            else:
                full_key = key
            self._fallback[full_key] = fallback_value
            self._fallback[key] = fallback_value

    def unregister_module(self, module_name: str):
        """取消注册模块翻译"""
        if module_name in self._module_registry:
            translations = self._module_registry.pop(module_name)
            for key in translations:
                full_key = f"{module_name}.{key}" if '.' not in key else key
                self._fallback.pop(full_key, None)
                self._fallback.pop(key, None)

    # ------------------------------------------------------------------
    # 回调注册
    # ------------------------------------------------------------------

    def add_change_language_callback(self, callback: Callable[[str], None]):
        """注册语言切换回调"""
        if callback not in self._callbacks:
            self._callbacks.append(callback)

    def remove_change_language_callback(self, callback: Callable[[str], None]):
        """注销语言切换回调"""
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    # ------------------------------------------------------------------
    # 核心 API
    # ------------------------------------------------------------------

    def change_language(self, language: str):
        """
        切换当前语言, 然后通知所有注册的回调.
        """
        if language not in self.available_languages:
            language = self.available_languages[
                0] if self.available_languages else DEFAULT_LANGUAGE

        self.language = language
        self.refresh()

        for cb in list(self._callbacks):
            try:
                cb(self.language)
            except Exception as e:
                print(f"ModuleTranslator callback error: {e}")

    def refresh(self):
        """重新加载当前语言 JSON 文件"""
        self._data = {}
        file_path = self.folder_path / f"{self.language}.json"
        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._data = {}

    def __getitem__(self, key: str) -> str:
        return self.get(key)

    def get(self, key: str, default: Optional[str] = None) -> str:
        """
        获取翻译字符串, 带多级 fallback:
            1. JSON 中直接匹配 (module_name.subkey 或扁平 key)
            2. JSON 中匹配 "module_name.subkey" (如果 key 是扁平的)
            3. 注册时的 fallback 值
            4. 返回 key 本身 (或 default)
        """
        if key in self._data:
            return self._data[key]

        if '.' not in key:
            for mod_name, translations in self._module_registry.items():
                if key in translations:
                    full_key = f"{mod_name}.{key}"
                    if full_key in self._data:
                        return self._data[full_key]
                    break

        if key in self._fallback:
            return self._fallback[key]

        if default is not None:
            return default
        return key

    # ------------------------------------------------------------------
    # 工具
    # ------------------------------------------------------------------

    def get_all_keys(self) -> List[str]:
        """获取所有已注册的 key (JSON + fallback)"""
        keys = set(self._data.keys())
        keys.update(self._fallback.keys())
        return sorted(keys)

    def get_module_keys(self, module_name: str) -> Dict[str, str]:
        """获取指定模块的所有翻译 (JSON + fallback 合并)"""
        result = {}
        for key, fallback_val in self._module_registry.get(module_name,
                                                           {}).items():
            full_key = f"{module_name}.{key}" if '.' not in key else key
            if full_key in self._data:
                result[key] = self._data[full_key]
            elif full_key in self._fallback:
                result[key] = self._fallback[full_key]
            else:
                result[key] = fallback_val
        return result

    def create_default_language_file(self, language: str = DEFAULT_LANGUAGE):
        """根据已注册的模块 fallback 创建/补全默认语言文件"""
        file_path = self.folder_path / f"{language}.json"
        existing = {}
        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    existing = json.load(f)
            except (json.JSONDecodeError, OSError):
                existing = {}

        merged = dict(existing)
        for mod_name, translations in self._module_registry.items():
            for key, fallback_val in translations.items():
                full_key = f"{mod_name}.{key}" if '.' not in key else key
                if full_key not in merged and key not in merged:
                    merged[full_key] = fallback_val

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)


# ------------------------------------------------------------------
# 全局单例
# ------------------------------------------------------------------

_module_translation_instance: Optional[ModuleTranslationManager] = None


def get_module_translator() -> ModuleTranslationManager:
    global _module_translation_instance
    if _module_translation_instance is None:
        _module_translation_instance = ModuleTranslationManager()
    return _module_translation_instance


def _init_module_translation_instance() -> ModuleTranslationManager:
    inst = ModuleTranslationManager()
    _module_translation_instance = inst
    return inst


module_translation: ModuleTranslationManager = _init_module_translation_instance(
)
