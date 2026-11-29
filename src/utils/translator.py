# src/utils/translator.py
"""
Qt QTranslator 统一管理

负责加载/切换 .qm 翻译文件，应用级只保留一个实例。
GUI Widget 通过 self.tr() 获取翻译，非 QObject 通过 QCoreApplication.translate()。

热切换流程:
    1. 用户在设置中选择语言并保存
    2. 调用 set_language(language)
    3. 替换 QCoreApplication 上的 translator
    4. Qt 自动广播 LanguageChange 事件
    5. 各 Widget 的 changeEvent 被触发 -> 刷新界面文字

占位符:
    PySide6 的 tr() 返回 Python str (无 QString.arg)，
    本模块 monkey-patch 了 QObject.tr 使其天然支持 %1/%2 占位符替换：

        self.tr("任务 '%1' 已创建", task_name)
        self.tr("任务 '%1': %2", name, status)
"""

from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, QTranslator

from .path_utils import get_locales_dir

_INSTANCE: QTranslator | None = None
_CURRENT_LANG: str = "zh_cn"
_TRANSLATIONS = {}


def _patch_qobject_tr():
    """让 self.tr(source, *args) 自动替换 %1/%2 占位符"""

    def _smart_tr(self, source, *args):
        ctx = self.__class__.__name__
        result = QCoreApplication.translate(ctx, source)
        for i, arg in enumerate(args, 1):
            result = result.replace(f"%{i}", str(arg))
        return result

    QObject.tr = _smart_tr


_patch_qobject_tr()


def get_translations_dir() -> Path:
    return get_locales_dir()


def discover_available_languages() -> dict:
    """扫描 locales 目录，发现所有可用的 .qm 文件"""
    global _TRANSLATIONS
    qm_dir = get_translations_dir()
    _TRANSLATIONS.clear()

    if not qm_dir.exists():
        return _TRANSLATIONS

    for qm_file in qm_dir.glob("*.qm"):
        lang_code = qm_file.stem.lower()
        _TRANSLATIONS[lang_code] = qm_file

    return _TRANSLATIONS


def is_language_available(lang_code: str) -> bool:
    if not _TRANSLATIONS:
        discover_available_languages()
    return lang_code.lower() in _TRANSLATIONS


def _sync_module_translator(lang_code: str):
    """将 Translator 的语言切换同步到 ModuleTranslationManager (无 Qt 依赖)"""
    try:
        from .module_translator import module_translation
        module_translation.change_language(lang_code)
    except Exception as e:
        print(f"Warning: cannot sync ModuleLocalization: {e}")


def set_language(lang_code: str) -> bool:
    """
    切换应用语言。

    Args:
        lang_code: 语言代码 (如 "zh_cn", "en_us")

    Returns:
        True 表示切换成功（Qt 已自动广播 LanguageChange 事件）
    """
    global _INSTANCE, _CURRENT_LANG

    lang_code = lang_code.lower()

    if lang_code == _CURRENT_LANG:
        return True

    if not is_language_available(lang_code):
        if lang_code != "zh_cn":
            return False

    app = QCoreApplication.instance()
    if app is None:
        return False

    if _INSTANCE is not None:
        app.removeTranslator(_INSTANCE)

    _INSTANCE = QTranslator()

    if lang_code == "zh_cn":
        _CURRENT_LANG = lang_code
        _sync_module_translator(lang_code)
        return True

    qm_path = _TRANSLATIONS.get(lang_code)
    if qm_path and _INSTANCE.load(str(qm_path)):
        app.installTranslator(_INSTANCE)
        _CURRENT_LANG = lang_code
        _sync_module_translator(lang_code)
        return True

    _INSTANCE = None
    _CURRENT_LANG = "zh_cn"
    _sync_module_translator("zh_cn")
    return False


def get_current_language() -> str:
    return _CURRENT_LANG


def init_default_translator(default_lang: str = "zh_cn") -> None:
    """应用启动时调用：扫描并加载默认语言"""
    discover_available_languages()
    set_language(default_lang)


def tr(context: str, source: str, *args) -> str:
    """
    非 QObject 类也能使用的翻译便捷函数，同样支持 %1/%2 占位符。

        from src.utils.translator import tr
        msg = tr("LogArchiveManager", "压缩任务 '%1' 开始", name)
    """
    result = QCoreApplication.translate(context, source)
    for i, arg in enumerate(args, 1):
        result = result.replace(f"%{i}", str(arg))
    return result
