"""核心模块协议和发现器。

模块只依赖一个管理器上下文，因此后续模块可以独立加入此目录，
而不需要修改主流程。

模块可以导出一个固定名称的 paraCheck 函数来做自定义参数校验:
    def paraCheck(module_def: ModuleDefinition, values: dict) -> list[ValidationError]:
        ...
"""

from dataclasses import dataclass, field
import importlib
import json
import pkgutil
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional


@dataclass(frozen=True)
class SettingDefinition:
    """一个可被全局设置和任务设置共同使用的参数定义。"""

    key: str
    label: str
    value_type: str = "string"
    default: Any = None
    required: bool = False
    description: str = ""
    choices: List[str] = field(default_factory=list)
    schema: List["SettingDefinition"] = field(default_factory=list)
    item_label: str = ""
    add_label: str = "+ 添加"
    path_mode: str = "directory"


@dataclass
class ValidationError:
    """校验错误，携带 key 用于 UI 高亮定位。"""

    key: str
    message: str
    module: str = ""


ParaCheckFunc = Callable[["ModuleDefinition", Dict[str, Any]],
                         List[ValidationError]]


@dataclass
class ModuleDefinition:
    """处理模块的元数据、校验和执行入口。"""

    name: str
    display_name: str
    description: str
    settings: List[SettingDefinition]
    execute: Callable[[Any, Dict[str, Any]], Any]
    order: int = 100
    version: str = "1.0"
    module_translations: Optional[Dict[str, str]] = None
    paraCheck: Optional[ParaCheckFunc] = None

    @property
    def defaults(self) -> Dict[str, Any]:
        d = {setting.key: setting.default for setting in self.settings}
        d.setdefault("enabled", True)
        return d

    def validate(
            self,
            values: Optional[Dict[str, Any]] = None) -> List[ValidationError]:
        """调用模块自定义的 paraCheck 进行参数校验。

        没有 paraCheck 时返回空列表。paraCheck 抛出的异常会被捕获并转换为
        一条 key="" 的 ValidationError。
        """
        if self.paraCheck is None:
            return []
        values = values or {}
        try:
            raw = self.paraCheck(self, values) or []
        except Exception as exc:
            return [
                ValidationError(
                    key="",
                    message=f"paraCheck 执行异常: {exc}",
                    module=self.name,
                )
            ]
        errors: List[ValidationError] = []
        for item in raw:
            if isinstance(item, ValidationError):
                if not item.module:
                    item = ValidationError(
                        key=item.key,
                        message=item.message,
                        module=self.name,
                    )
                errors.append(item)
        return errors


class ModuleRegistry:
    """发现并按配置顺序提供核心模块。"""

    _global_cache: Optional[Dict[str, ModuleDefinition]] = None
    _global_order: Optional[List[str]] = None

    def __init__(self, package_name: str = __package__):
        self.package_name = package_name
        self._modules: Dict[str, ModuleDefinition] = {}

    @classmethod
    def invalidate_cache(cls):
        cls._global_cache = None
        cls._global_order = None

    def discover(self) -> List[ModuleDefinition]:
        if ModuleRegistry._global_cache is not None and ModuleRegistry._global_order is not None:
            self._modules = dict(ModuleRegistry._global_cache)
            self._module_order = list(ModuleRegistry._global_order)
            return self.modules()

        package = importlib.import_module(self.package_name)
        for info in pkgutil.iter_modules(package.__path__):
            if info.name.startswith("_") or info.name == "module_api":
                continue
            module = importlib.import_module(
                f"{self.package_name}.{info.name}")
            definition = getattr(module, "MODULE", None)
            if isinstance(definition, ModuleDefinition):
                if definition.paraCheck is None:
                    custom = getattr(module, "paraCheck", None)
                    if callable(custom):
                        definition.paraCheck = custom
                self._modules[definition.name] = definition
                self._register_module_translations(definition)
        self._load_default_settings()
        self._load_module_order()

        ModuleRegistry._global_cache = dict(self._modules)
        ModuleRegistry._global_order = list(self._module_order)
        return self.modules()

    def _register_module_translations(self, definition: ModuleDefinition):
        """将模块的 module_translations (或全局 MODULE_TRANSLATIONS) 注册到 ModuleTranslationManager."""
        translations = definition.module_translations

        if translations is None:
            module_obj = None
            for mod_name, mod_def in self._modules.items():
                if mod_def is definition:
                    try:
                        module_obj = importlib.import_module(
                            f"{self.package_name}.{mod_name}")
                        break
                    except Exception:
                        break

            if module_obj is not None:
                module_trans = getattr(module_obj, "MODULE_TRANSLATIONS", None)
                if isinstance(module_trans, dict):
                    translations = module_trans

        if translations:
            try:
                from ...utils.module_translator import module_translation
                module_translation.register_module_translations(
                    definition.name, translations)
            except Exception:
                pass

    @property
    def _order_path(self) -> Path:
        return Path(__file__).resolve(
        ).parents[2] / "resources" / "configs" / "modules" / "_Order.json"

    def _load_module_order(self) -> List[str]:
        """读取模块顺序，并将当前未记录的模块追加到末尾。"""
        path = self._order_path
        order = []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            order = data.get("order", []) if isinstance(data, dict) else data
            if not isinstance(order, list):
                order = []
        except (OSError, ValueError, TypeError):
            order = []

        module_names = list(self._modules)
        normalized = [
            name for name in order
            if isinstance(name, str) and name in self._modules
        ]
        normalized.extend(name for name in module_names
                          if name not in normalized)
        if normalized != order or not path.exists():
            self.save_module_order(normalized)
        self._module_order = normalized
        return normalized

    def save_module_order(self, order: Iterable[str]) -> List[str]:
        """保存模块顺序，返回实际保存的模块名列表。"""
        available = set(self._modules)
        normalized = []
        for name in order:
            if name in available and name not in normalized:
                normalized.append(name)
        normalized.extend(name for name in self._modules
                          if name not in normalized)
        path = self._order_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"order": normalized},
                                   ensure_ascii=False,
                                   indent=2),
                        encoding="utf-8")
        self._module_order = normalized
        return normalized

    def _load_default_settings(self,
                               config_dir: Optional[Path] = None) -> None:
        """从全局配置覆盖模块内置默认值，配置不存在时保持内置值。"""
        if config_dir is None:
            config_dir = Path(__file__).resolve(
            ).parents[2] / "resources" / "configs" / "modules"
        for name, definition in self._modules.items():
            config_path = config_dir / f"{name}.json"
            try:
                data = json.loads(config_path.read_text(encoding="utf-8"))
                values = data.get("settings", data)
            except (OSError, ValueError, AttributeError):
                continue
            if not isinstance(values, dict):
                continue
            for setting in definition.settings:
                if setting.key in values:
                    setting_index = definition.settings.index(setting)
                    definition.settings[setting_index] = SettingDefinition(
                        key=setting.key,
                        label=setting.label,
                        value_type=setting.value_type,
                        default=values[setting.key],
                        required=setting.required,
                        description=setting.description,
                        choices=setting.choices,
                        path_mode=setting.path_mode,
                    )

    def modules(
            self,
            order: Optional[Iterable[str]] = None) -> List[ModuleDefinition]:
        if order is None:
            order = getattr(self, "_module_order", None)
        if order is not None:
            requested = {name: index for index, name in enumerate(order)}
            return sorted(
                self._modules.values(),
                key=lambda item:
                (requested.get(item.name,
                               len(requested) + item.order), item.name))
        if order is None:
            return sorted(self._modules.values(),
                          key=lambda item: (item.order, item.name))
        requested = {name: index for index, name in enumerate(order)}
        return sorted(self._modules.values(),
                      key=lambda item:
                      (requested.get(item.name,
                                     len(requested) + item.order), item.name))

    def get(self, name: str) -> ModuleDefinition:
        return self._modules[name]
