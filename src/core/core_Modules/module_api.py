"""核心模块协议和发现器。

模块只依赖一个管理器上下文，因此后续模块可以独立加入此目录，
而不需要修改主流程。

模块可以导出一个固定名称的 paraCheck 函数来做自定义参数校验:
    def paraCheck(module_def: ModuleDefinition, values: dict) -> list[ValidationError]:
        ...
"""

import importlib
import importlib.metadata
import importlib.util
import json
import logging
import os
import pkgutil
import re
import shutil
import stat
import sys
import tempfile
import threading
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ...utils.json_config import load_json_with_backup, write_json_atomic
from ...utils.path_utils import get_configs_dir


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
    grid: Optional[Tuple[int, ...]] = None
    visible_when: Optional[Tuple[str, Any]] = None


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
    execute: Callable[[Any, Any, Dict[str, Any]], Any]
    order: int = 100
    version: str = "1.0"
    author: str = ""
    source: str = "builtin"
    install_time: str = ""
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


_GRID_ALLOWED_TYPES = {
    "integer",
    "choice",
    "string",
    "boolean",
    "float",
    "number",
    "list",
    "path",
    "file",
    "folder",
    "int",
    "bool",
}


def group_settings_into_rows(
    settings: List["SettingDefinition"],
) -> List[List[Tuple["SettingDefinition", int, int, int]]]:
    """将 settings 按 grid 属性分组为行，返回行列表。

    每行是 [(setting, total_cols, col_index, span), ...]。
    grid 元组格式: (total_cols, col_index) 或 (total_cols, col_index, span)，
    span 默认为 1，表示该项跨越多少列。
    不在 grid 布局中的设置项（无 grid 或类型不支持）独占一行。
    """
    rows: List[List[Tuple["SettingDefinition", int, int, int]]] = []
    current_row: List[Tuple["SettingDefinition", int, int, int]] = []
    last_end_col = 0

    for setting in settings:
        grid = setting.grid
        vt = setting.value_type

        if grid is None or vt not in _GRID_ALLOWED_TYPES:
            if current_row:
                rows.append(current_row)
                current_row = []
                last_end_col = 0
            rows.append([(setting, 1, 1, 1)])
            continue

        if len(grid) == 2:
            total_cols, col_index = grid
            span = 1
        elif len(grid) == 3:
            total_cols, col_index, span = grid
        else:
            total_cols, col_index, span = 0, 0, 0

        if not (1 <= total_cols <= 4) or not (1 <= col_index <= total_cols) \
                or not (1 <= span <= total_cols) \
                or (col_index + span - 1) > total_cols:
            if current_row:
                rows.append(current_row)
                current_row = []
                last_end_col = 0
            rows.append([(setting, 1, 1, 1)])
            continue

        if col_index == 1 or col_index <= last_end_col:
            if current_row:
                rows.append(current_row)
            current_row = [(setting, total_cols, col_index, span)]
            last_end_col = col_index + span - 1
        else:
            current_row.append((setting, total_cols, col_index, span))
            last_end_col = col_index + span - 1

    if current_row:
        rows.append(current_row)

    return rows


def _get_resources_root() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).parent
        for candidate in [
                base / "resources",
                base / "_internal" / "resources",
        ]:
            if candidate.exists():
                return candidate
        return base / "resources"
    return Path(__file__).resolve().parents[2] / "resources"


def _get_builtin_modules_path() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        for candidate in [
                base / "src" / "core" / "core_Modules",
                base / "_internal" / "src" / "core" / "core_Modules",
                Path(sys.executable).parent / "_internal" / "src" / "core" /
                "core_Modules",
        ]:
            if candidate.exists():
                return candidate
        return base / "src" / "core" / "core_Modules"
    return Path(__file__).resolve().parent


class ModuleRegistry:
    """发现并管理模块（内置 + 用户安装），维护已加载模块的顺序。"""

    MAX_MODULE_PACKAGE_BYTES = 100 * 1024 * 1024
    MAX_MODULE_MEMBER_COUNT = 2_000
    MAX_MODULE_EXTRACTED_BYTES = 512 * 1024 * 1024

    _global_cache: Optional[Dict[str, ModuleDefinition]] = None
    _global_loaded: Optional[List[str]] = None
    _cache_lock = threading.RLock()

    def __init__(self, package_name: str = __package__ or ""):
        self.package_name = package_name
        self._modules: Dict[str, ModuleDefinition] = {}
        self._loaded_order: List[str] = []
        self._modules_document_error = False

    @classmethod
    def invalidate_cache(cls):
        with cls._cache_lock:
            cls._global_cache = None
            cls._global_loaded = None

    # ------------------------------------------------------------------
    # 路径
    # ------------------------------------------------------------------
    @property
    def _config_base(self) -> Path:
        return get_configs_dir() / "modules"

    @property
    def _order_path(self) -> Path:
        return self._modules_path

    @property
    def _modules_path(self) -> Path:
        return get_configs_dir() / "modules.json"

    def _load_modules_document(self) -> Dict[str, Any]:
        self._modules_document_error = False
        document: Dict[str, Any] = {}
        if self._modules_path.exists():
            try:
                data = load_json_with_backup(self._modules_path)
                if isinstance(data, dict):
                    document = data
                else:
                    raise TypeError("modules.json 根节点必须为对象")
            except (OSError, TypeError, ValueError) as exc:
                self._modules_document_error = True
                logging.getLogger(__name__).warning(
                    "模块配置文件加载失败 %s: %s", self._modules_path, exc)
                return {}

        legacy_paths = []
        order_path = self._config_base / "_Order.json"
        if order_path.exists():
            try:
                order_data = json.loads(order_path.read_text(encoding="utf-8"))
                legacy_order = (order_data.get("order", [])
                                if isinstance(order_data, dict)
                                else order_data)
                if "order" not in document:
                    document["order"] = legacy_order
                legacy_paths.append(order_path)
            except (OSError, TypeError, ValueError) as exc:
                logging.getLogger(__name__).warning(
                    "旧模块顺序配置加载失败 %s: %s", order_path, exc)

        for path in sorted(self._config_base.glob("*.json")):
            if path.name.startswith("_"):
                continue
            try:
                module_data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(module_data, dict):
                    document.setdefault(path.stem, module_data)
                    legacy_paths.append(path)
            except (OSError, TypeError, ValueError) as exc:
                logging.getLogger(__name__).warning(
                    "旧模块配置加载失败 %s: %s", path, exc)

        if legacy_paths and self._write_modules_document(document):
            for path in legacy_paths:
                try:
                    path.unlink()
                except OSError as exc:
                    logging.getLogger(__name__).warning(
                        "清理已合并模块配置失败 %s: %s", path, exc)
            try:
                self._config_base.rmdir()
            except OSError:
                pass
        return document

    def _write_modules_document(self, document: Dict[str, Any]) -> bool:
        try:
            write_json_atomic(self._modules_path, document)
            return True
        except (OSError, TypeError, ValueError) as exc:
            logging.getLogger(__name__).error(
                "保存合并模块配置失败 %s: %s", self._modules_path, exc)
            return False

    @property
    def _install_dir(self) -> Path:
        return _get_resources_root() / "Modules"

    @property
    def _user_meta_path(self) -> Path:
        return self._install_dir / "_registry.json"

    @property
    def _builtin_path(self) -> Path:
        return _get_builtin_modules_path()

    @property
    def _lib_dir(self) -> Path:
        return _get_resources_root() / "Lib"

    @staticmethod
    def _is_safe_path_component(value: str) -> bool:
        return (isinstance(value, str) and re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._-]*", value) is not None
                and value not in {".", ".."} and not value.endswith("."))

    @staticmethod
    def _is_path_within(base: Path, path: Path) -> bool:
        try:
            resolved_base = os.path.normcase(os.path.realpath(base))
            resolved_path = os.path.normcase(os.path.realpath(path))
            return os.path.commonpath(
                (resolved_base, resolved_path)) == resolved_base
        except (OSError, ValueError):
            return False

    def _is_valid_resource_path(self, path: Path) -> bool:
        return (not self._is_symlink_or_junction(path)
                and self._is_path_within(_get_resources_root(), path))

    @staticmethod
    def _is_symlink_or_junction(path: Path) -> bool:
        if path.is_symlink():
            return True
        try:
            attributes = getattr(path.lstat(), "st_file_attributes", 0)
        except OSError:
            return False
        if attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            return True
        isjunction = getattr(os.path, "isjunction", None)
        return bool(isjunction and isjunction(path))

    @classmethod
    def _contains_symlink_or_escape(cls, root: Path) -> bool:
        root = root.resolve()
        pending = [root]
        visited = set()
        try:
            while pending:
                directory = pending.pop()
                resolved_directory = os.path.normcase(
                    os.path.realpath(directory))
                if resolved_directory in visited:
                    return True
                visited.add(resolved_directory)
                with os.scandir(directory) as entries:
                    for entry in entries:
                        path = Path(entry.path)
                        if (cls._is_symlink_or_junction(path)
                                or not cls._is_path_within(root, path)):
                            return True
                        if entry.is_dir(follow_symlinks=False):
                            pending.append(path)
        except OSError:
            return True
        return False

    @classmethod
    def _safe_extractall(cls, archive: zipfile.ZipFile, destination: Path):
        destination = destination.resolve()
        infos = archive.infolist()
        if len(infos) > cls.MAX_MODULE_MEMBER_COUNT:
            raise ValueError(f"安装包文件数量超过限制 ({cls.MAX_MODULE_MEMBER_COUNT})")
        extracted_bytes = sum(info.file_size for info in infos
                              if not stat.S_ISLNK(info.external_attr >> 16))
        if extracted_bytes > cls.MAX_MODULE_EXTRACTED_BYTES:
            raise ValueError(
                "安装包解压后大小超过限制 "
                f"({cls.MAX_MODULE_EXTRACTED_BYTES // (1024 * 1024)} MB)")
        for info in archive.infolist():
            name = info.filename
            windows_name = PureWindowsPath(name)
            relative_name = PurePosixPath(name.replace("\\", "/"))
            if (not name or "\x00" in name or windows_name.is_absolute()
                    or windows_name.drive or relative_name.is_absolute()
                    or not relative_name.parts or ".." in relative_name.parts
                    or any(":" in part for part in relative_name.parts)):
                raise ValueError(f"不安全的压缩包路径: {name!r}")

            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ValueError(f"压缩包包含符号链接: {name!r}")

            member_path = destination.joinpath(*relative_name.parts)
            if not cls._is_path_within(destination, member_path):
                raise ValueError(f"压缩包路径超出目标目录: {name!r}")

        archive.extractall(destination)

    # ------------------------------------------------------------------
    # 发现
    # ------------------------------------------------------------------
    def discover(self) -> List[ModuleDefinition]:
        with ModuleRegistry._cache_lock:
            if ModuleRegistry._global_cache is not None and ModuleRegistry._global_loaded is not None:
                self._modules = dict(ModuleRegistry._global_cache)
                self._loaded_order = list(ModuleRegistry._global_loaded)
                return self.modules()

            self._discover_builtin()
            self._discover_user_installed()
            self._load_default_settings()
            self._load_loaded_order()

            ModuleRegistry._global_cache = dict(self._modules)
            ModuleRegistry._global_loaded = list(self._loaded_order)
            return self.modules()

    def _discover_builtin(self):
        discovered = set()

        try:
            package = importlib.import_module(self.package_name)
            pkg_path = list(getattr(package, "__path__", []))
            if not pkg_path:
                pkg_path = [str(self._builtin_path)]
            for info in pkgutil.iter_modules(pkg_path):
                discovered.add(info.name)
        except Exception:
            pass

        if not discovered:
            discovered = self._scan_builtin_fs()

        for name in discovered:
            if name.startswith("_") or name == "module_api":
                continue
            self._load_builtin_module(name)

    def _scan_builtin_fs(self) -> set:
        result = set()
        builtin_path = self._builtin_path
        if builtin_path.exists():
            for entry in builtin_path.iterdir():
                if entry.is_file():
                    name = entry.stem
                    if entry.suffix in (".py",
                                        ".pyc") and not name.startswith("_"):
                        result.add(name)
                elif entry.is_dir() and not entry.name.startswith("_"):
                    if (entry / "__init__.py").exists() or (
                            entry / "__init__.pyc").exists():
                        result.add(entry.name)
        return result

    def _load_builtin_module(self, name: str):
        try:
            module = importlib.import_module(f"{self.package_name}.{name}")
        except Exception:
            return
        definition = getattr(module, "MODULE", None)
        if not isinstance(definition, ModuleDefinition):
            return
        if definition.paraCheck is None:
            custom = getattr(module, "paraCheck", None)
            if callable(custom):
                definition.paraCheck = custom
        definition = ModuleDefinition(
            name=definition.name,
            display_name=definition.display_name,
            description=definition.description,
            settings=definition.settings,
            execute=definition.execute,
            order=definition.order,
            version=definition.version,
            author=getattr(definition, "author", "") or "",
            source="builtin",
            install_time="",
            module_translations=definition.module_translations,
            paraCheck=definition.paraCheck,
        )
        self._modules[definition.name] = definition
        self._register_module_translations(definition)

    def _discover_user_installed(self):
        install_dir = self._install_dir
        if not self._is_valid_resource_path(install_dir):
            logging.getLogger(__name__).error(
                "Invalid user module installation directory: %s", install_dir)
            return
        install_dir.mkdir(parents=True, exist_ok=True)
        if not self._is_valid_resource_path(install_dir):
            logging.getLogger(__name__).error(
                "Invalid user module installation directory: %s", install_dir)
            return

        meta = {}
        if (self._is_path_within(install_dir, self._user_meta_path)
                and not self._is_symlink_or_junction(self._user_meta_path)
                and self._user_meta_path.is_file()):
            try:
                meta = json.loads(
                    self._user_meta_path.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        if not isinstance(meta, dict):
            meta = {}

        for entry in install_dir.iterdir():
            if entry.name.startswith("_"):
                continue
            if (not self._is_safe_path_component(entry.name)
                    or self._is_symlink_or_junction(entry)
                    or not self._is_path_within(install_dir, entry)):
                logging.getLogger(__name__).warning(
                    "Skipping invalid user module path: %s", entry)
                continue
            if not entry.is_dir():
                continue
            if self._contains_symlink_or_escape(entry):
                logging.getLogger(__name__).warning(
                    "Skipping user module containing a link: %s", entry)
                continue
            user_meta = meta.get(entry.name)
            if (not isinstance(user_meta, dict)
                    or not (user_meta.get("trusted") is True
                            or user_meta.get("install_time"))):
                logging.getLogger(__name__).warning(
                    "Skipping unregistered user module: %s", entry)
                continue

            init_file = entry / "__init__.py"
            main_file = entry / "main.py"
            if not init_file.exists() and not main_file.exists():
                continue

            try:
                mod_name = f"_user_module_{entry.name}"
                spec = importlib.util.spec_from_file_location(
                    mod_name,
                    init_file if init_file.exists() else main_file,
                    submodule_search_locations=[str(entry)],
                )
                if spec is None:
                    continue
                loader_module = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = loader_module
                if spec.loader is None:
                    continue
                spec.loader.exec_module(loader_module)

                definition = getattr(loader_module, "MODULE", None)
                if not isinstance(definition, ModuleDefinition):
                    sys.modules.pop(mod_name, None)
                    continue

                if definition.paraCheck is None:
                    custom = getattr(loader_module, "paraCheck", None)
                    if callable(custom):
                        definition.paraCheck = custom

                definition = ModuleDefinition(
                    name=definition.name,
                    display_name=definition.display_name,
                    description=definition.description,
                    settings=definition.settings,
                    execute=definition.execute,
                    order=definition.order,
                    version=definition.version,
                    author=user_meta.get("author")
                    or getattr(definition, "author", "") or "",
                    source="user",
                    install_time=user_meta.get("install_time", ""),
                    module_translations=definition.module_translations,
                    paraCheck=definition.paraCheck,
                )
                self._modules[definition.name] = definition
                self._register_module_translations(definition)
            except Exception:
                continue

    def _register_module_translations(self, definition: ModuleDefinition):
        translations = definition.module_translations
        if translations is None and definition.source == "builtin":
            try:
                module_obj = importlib.import_module(
                    f"{self.package_name}.{definition.name}")
                module_trans = getattr(module_obj, "MODULE_TRANSLATIONS", None)
                if isinstance(module_trans, dict):
                    translations = module_trans
            except Exception:
                pass
        if translations:
            try:
                from ...utils.module_translator import module_translation
                module_translation.register_module_translations(
                    definition.name, translations)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # 已加载顺序
    # ------------------------------------------------------------------
    def _load_loaded_order(self) -> List[str]:
        data = self._load_modules_document()
        order = data.get("order", [])
        if not isinstance(order, list):
            order = []

        available = set(self._modules)
        self._loaded_order = [
            n for n in order if isinstance(n, str) and n in available
        ]
        return self._loaded_order

    def save_loaded_order(self, order: Iterable[str]) -> List[str]:
        """保存"已加载"模块的顺序（只保存列表中存在的）。"""
        available = set(self._modules)
        normalized: List[str] = []
        for name in order:
            if name in available and name not in normalized:
                normalized.append(name)
        document = self._load_modules_document()
        if self._modules_document_error:
            return list(self._loaded_order)
        document["order"] = normalized
        if not self._write_modules_document(document):
            return list(self._loaded_order)
        self._loaded_order = normalized
        ModuleRegistry.invalidate_cache()
        return normalized

    def save_module_order(self, order: Iterable[str]) -> List[str]:
        """向后兼容：等同于 save_loaded_order。"""
        return self.save_loaded_order(order)

    # ------------------------------------------------------------------
    # 状态查询
    # ------------------------------------------------------------------
    def is_loaded(self, name: str) -> bool:
        return name in self._loaded_order

    def get_all_modules(self) -> Dict[str, ModuleDefinition]:
        """所有已发现模块（含未加载）。"""
        return dict(self._modules)

    def get_loaded_module_names(self) -> List[str]:
        return list(self._loaded_order)

    def modules_in_loaded_order(self) -> List[ModuleDefinition]:
        loaded = set(self._loaded_order)
        requested = {
            name: index
            for index, name in enumerate(self._loaded_order)
        }
        loaded_mods = sorted(
            (m for m in self._modules.values() if m.name in loaded),
            key=lambda m: requested.get(m.name, 999999),
        )
        return loaded_mods

    def modules_all(self) -> List[ModuleDefinition]:
        return sorted(self._modules.values(), key=lambda m: (m.order, m.name))

    def modules(
            self,
            order: Optional[Iterable[str]] = None) -> List[ModuleDefinition]:
        if order is None:
            order = self._loaded_order
        requested = {name: index for index, name in enumerate(order)}
        return sorted(
            self._modules.values(),
            key=lambda m: (requested.get(m.name, 999999), m.name),
        )

    def get(self, name: str) -> ModuleDefinition:
        return self._modules[name]

    # ------------------------------------------------------------------
    # 默认设置
    # ------------------------------------------------------------------
    def _load_default_settings(self,
                               config_dir: Optional[Path] = None) -> None:
        document = (self._load_modules_document()
                    if config_dir is None else {})
        for name, definition in self._modules.items():
            try:
                if config_dir is not None:
                    data = json.loads(
                        (config_dir / f"{name}.json").read_text(
                            encoding="utf-8"))
                else:
                    data = document.get(name, {})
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
                        schema=setting.schema,
                        item_label=setting.item_label,
                        add_label=setting.add_label,
                        path_mode=setting.path_mode,
                        grid=setting.grid,
                        visible_when=setting.visible_when,
                    )

    def save_default_settings(self, module_name: str,
                              values: Dict[str, Any],
                              enabled: bool = True,
                              on_failure: str = "continue") -> bool:
        try:
            document = self._load_modules_document()
            if self._modules_document_error:
                return False
            document[module_name] = {
                "settings": values,
                "enabled": enabled,
                "on_failure": on_failure,
            }
            return self._write_modules_document(document)
        except (OSError, TypeError, ValueError):
            return False

    def load_default_settings(self, module_name: str) -> Dict[str, Any]:
        """返回完整默认配置：{"settings": {...}, "enabled": bool, "on_failure": str}。"""
        result = {"settings": {}, "enabled": True, "on_failure": "continue"}
        try:
            data = self._load_modules_document().get(module_name, {})
        except (OSError, TypeError, ValueError):
            return result
        if not isinstance(data, dict):
            return result
        if isinstance(data.get("settings"), dict):
            result["settings"] = data["settings"]
        else:
            # 兼容旧格式：JSON 顶层即为设置键值
            result["settings"] = data
        result["enabled"] = bool(data.get("enabled", True))
        result["on_failure"] = data.get("on_failure", "continue")
        return result

    # ------------------------------------------------------------------
    # 安装 / 卸载
    # ------------------------------------------------------------------
    def install_module(
            self,
            archive_path: str,
            *,
            trusted: bool = False) -> tuple[bool, str, Optional[str]]:
        """安装已由用户明确确认信任的 .ygtpkg 模块包。"""
        if not trusted:
            return (False, "模块包包含可执行代码；安装前请确认其来源可信。", None)

        archive = Path(archive_path)
        if not archive.is_file():
            return False, "安装文件不存在。", None

        if archive.suffix.lower() != ".ygtpkg":
            return False, "仅支持 .ygtpkg 格式的安装包。", None
        try:
            archive_size = archive.stat().st_size
        except OSError:
            return False, "无法读取安装包大小。", None
        if archive_size > self.MAX_MODULE_PACKAGE_BYTES:
            return (False, "安装包大小超过限制 "
                    f"({self.MAX_MODULE_PACKAGE_BYTES // (1024 * 1024)} MB)。",
                    None)

        install_dir = self._install_dir
        temp_extract = install_dir / f"_install_tmp_{uuid.uuid4().hex}"
        existing_dir: Optional[Path] = None
        backup: Optional[Path] = None
        created_target = False

        def fail(message: str) -> tuple[bool, str, Optional[str]]:
            shutil.rmtree(str(temp_extract), ignore_errors=True)
            return False, message, None

        try:
            if not self._is_valid_resource_path(install_dir):
                raise ValueError("模块安装目录无效。")
            install_dir.mkdir(parents=True, exist_ok=True)
            if not self._is_valid_resource_path(install_dir):
                raise ValueError("模块安装目录无效。")
            if (not self._is_path_within(install_dir, self._user_meta_path)
                    or self._is_symlink_or_junction(self._user_meta_path)):
                raise ValueError("模块注册表路径无效。")
            if (not self._is_path_within(install_dir, temp_extract)
                    or temp_extract.exists()
                    or self._is_symlink_or_junction(temp_extract)):
                raise ValueError("临时安装路径无效。")
            temp_extract.mkdir()

            try:
                with zipfile.ZipFile(archive, "r") as zf:
                    self._safe_extractall(zf, temp_extract)
            except zipfile.BadZipFile:
                return fail("安装包文件已损坏或无效。")

            manifest_path = temp_extract / "manifest.json"
            if not self._is_path_within(temp_extract, manifest_path):
                return fail("安装包中的 manifest 路径无效。")
            if not manifest_path.is_file():
                return fail("安装包缺少 manifest.json。")

            try:
                manifest = json.loads(
                    manifest_path.read_text(encoding="utf-8"))
            except Exception:
                return fail("manifest.json 无效。")

            if not isinstance(manifest, dict):
                return fail("manifest.json 无效。")
            module_meta = manifest.get("module")
            if not isinstance(module_meta, dict):
                return fail("manifest.json 必须包含有效的 module 对象。")

            module_name = module_meta.get("name", "")
            entry_dir_name = manifest.get("entry_dir", "")
            if not isinstance(module_name, str):
                return fail("manifest.json 中的 module.name 无效。")
            if entry_dir_name is None:
                entry_dir_name = ""
            elif not isinstance(entry_dir_name, str):
                return fail("manifest.json 中的 entry_dir 无效。")
            if not self._is_safe_path_component(module_name):
                return fail("manifest.json 中的 module.name 无效。")
            if entry_dir_name and not self._is_safe_path_component(
                    entry_dir_name):
                return fail("manifest.json 中的 entry_dir 无效。")
            if entry_dir_name and entry_dir_name != module_name:
                return fail("manifest.json 中的 entry_dir 必须与 module.name 一致。")
            target_name = entry_dir_name or module_name

            module_root = temp_extract / "module"
            module_src: Optional[Path] = None
            if entry_dir_name:
                module_src = module_root / entry_dir_name
            if module_src is None or not module_src.is_dir():
                if module_root.is_dir():
                    for child in module_root.iterdir():
                        if (self._is_safe_path_component(child.name)
                                and not self._is_symlink_or_junction(child)
                                and self._is_path_within(module_root, child)
                                and child.is_dir()
                                and (child / "__init__.py").is_file()):
                            module_src = child
                            break

            if (module_src is None or not module_src.is_dir()
                    or self._is_symlink_or_junction(module_src)
                    or not self._is_path_within(module_root, module_src)):
                return fail("安装包中未找到有效的模块源码。")

            init_check = module_src / "__init__.py"
            if not init_check.is_file():
                main_file = module_src / "main.py"
                if not main_file.is_file():
                    return fail("模块缺少 __init__.py 或 main.py。")
                (module_src / "__init__.py").write_text(
                    f"from .main import *\n",
                    encoding="utf-8",
                )

            existing_dir = install_dir / target_name
            if (not self._is_path_within(install_dir, existing_dir)
                    or self._is_symlink_or_junction(existing_dir)):
                return fail("模块安装目标路径无效。")

            backup = None
            if existing_dir.exists():
                backup = install_dir / f"{target_name}.bak_{uuid.uuid4().hex[:8]}"
                if (not self._is_path_within(install_dir, backup)
                        or self._is_symlink_or_junction(backup)
                        or backup.exists()):
                    return fail("模块备份路径无效。")
                shutil.move(str(existing_dir), str(backup))

            try:
                shutil.copytree(str(module_src), str(existing_dir))
                created_target = True
            except Exception:
                if existing_dir is not None and existing_dir.exists(
                ) and not self._is_symlink_or_junction(existing_dir):
                    if existing_dir.is_dir():
                        shutil.rmtree(str(existing_dir), ignore_errors=True)
                    else:
                        existing_dir.unlink()
                if backup is not None:
                    shutil.move(str(backup), str(existing_dir))
                    backup = None
                raise

            libs_dir = temp_extract / "libs"
            installed_libs: List[str] = []
            skipped_libs: List[str] = []
            failed_libs: List[str] = []
            if libs_dir.exists():
                for whl_file in libs_dir.rglob("*.whl"):
                    ok, lib_name, skipped = self._install_wheel(whl_file)
                    if ok:
                        if skipped:
                            skipped_libs.append(lib_name)
                        else:
                            installed_libs.append(lib_name)
                    else:
                        failed_libs.append(lib_name)

            # 依赖可能因“已安装”被跳过，这里统一刷新一次依赖路径，
            # 保证下面的导入校验能看到 resources/Lib 里的所有包。
            self._register_lib_paths()

            mod_name = f"_user_module_install_{uuid.uuid4().hex[:8]}"
            spec = importlib.util.spec_from_file_location(
                mod_name,
                existing_dir / "__init__.py",
                submodule_search_locations=[str(existing_dir)],
            )
            if spec is None or spec.loader is None:
                raise ImportError("无法加载模块入口。")
            test_mod = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = test_mod
            try:
                spec.loader.exec_module(test_mod)
            except Exception as exc:
                sys.modules.pop(mod_name, None)
                detail = f"模块导入失败: {exc}"
                if failed_libs:
                    detail += "（依赖安装失败：" + "、".join(failed_libs) + "）"
                raise ImportError(detail) from exc

            definition = getattr(test_mod, "MODULE", None)
            if (not isinstance(definition, ModuleDefinition)
                    or definition.name != module_name):
                sys.modules.pop(mod_name, None)
                raise ValueError(
                    "模块必须定义有效的 MODULE，且其名称必须与 manifest.module.name 一致。")

            meta = {}
            if (not self._is_path_within(install_dir, self._user_meta_path)
                    or self._is_symlink_or_junction(self._user_meta_path)):
                raise ValueError("模块注册表路径无效。")
            if self._user_meta_path.exists():
                try:
                    meta = json.loads(
                        self._user_meta_path.read_text(encoding="utf-8"))
                except Exception:
                    meta = {}
            if not isinstance(meta, dict):
                meta = {}

            meta[target_name] = {
                "module_name":
                definition.name,
                "trusted":
                True,
                "author":
                module_meta.get("author", "")
                or getattr(definition, "author", "") or "",
                "install_time":
                datetime.now().isoformat(timespec="seconds"),
                "version":
                getattr(definition, "version",
                        module_meta.get("version", "1.0")),
                "dependencies":
                manifest.get("dependencies", []),
                "installed_libs":
                installed_libs,
            }
            self._user_meta_path.parent.mkdir(parents=True, exist_ok=True)
            self._user_meta_path.write_text(
                json.dumps(meta, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            self._modules[definition.name] = definition
            self._register_module_translations(definition)
            ModuleRegistry.invalidate_cache()

            shutil.rmtree(str(temp_extract), ignore_errors=True)
            if backup is not None:
                shutil.rmtree(str(backup), ignore_errors=True)

            return (
                True,
                f"模块 {definition.display_name} 安装成功。"
                f"已安装依赖：{len(installed_libs)} 个，跳过：{len(skipped_libs)} 个。",
                definition.name,
            )

        except Exception as exc:
            shutil.rmtree(str(temp_extract), ignore_errors=True)
            if created_target and existing_dir is not None:
                if (self._is_path_within(install_dir, existing_dir)
                        and not self._is_symlink_or_junction(existing_dir)):
                    if existing_dir.is_dir():
                        shutil.rmtree(str(existing_dir), ignore_errors=True)
                    elif existing_dir.exists():
                        existing_dir.unlink()
            if (backup is not None and existing_dir is not None
                    and self._is_path_within(install_dir, existing_dir)
                    and backup.exists()):
                shutil.move(str(backup), str(existing_dir))
            return False, f"安装失败: {exc}", None

    @staticmethod
    def _pip_name_from_wheel(wheel_path: Path) -> Optional[str]:
        """从 .whl 内部的 .dist-info/METADATA 读取包的 PyPI 名称。"""
        import zipfile as _zf
        try:
            with _zf.ZipFile(str(wheel_path), "r") as zf:
                meta_files = [
                    n for n in zf.namelist()
                    if n.endswith(".dist-info/METADATA")
                ]
                if not meta_files:
                    return None
                content = zf.read(meta_files[0]).decode("utf-8",
                                                        errors="replace")
                for line in content.splitlines():
                    if line.startswith("Name:"):
                        return line.split(":", 1)[1].strip()
        except Exception:
            pass
        name = wheel_path.stem
        for suffix in ("-win_amd64", "-win32", "-manylinux_2_28_x86_64",
                       "-linux_x86_64", "-macosx_10_9_universal2",
                       "-macosx_10_9_x86_64"):
            if name.endswith(suffix):
                name = name[:-len(suffix)]
                break
        name = re.sub(r"-cp\d{2}-cp\d{2,3}-?$", "", name)
        name = re.sub(r"-abi3$", "", name)
        name = re.sub(r"-\d{4,}$", "", name)
        name = re.sub(r"-[cp]p\d{2,}$", "", name)
        last_dash = name.rfind("-")
        if last_dash > 0:
            return name[:last_dash]
        return name or None

    def _is_package_available(self, pip_name: str) -> bool:
        """检测 pip 包是否已可用：先查主程序 site-packages，再查 resources/Lib/。"""
        try:
            importlib.metadata.version(pip_name)
            return True
        except importlib.metadata.PackageNotFoundError:
            pass
        except Exception:
            pass

        lib_dir = self._lib_dir
        if not lib_dir.exists():
            return False
        normalized = pip_name.replace("-", "_").replace(".", "_").lower()
        for entry in lib_dir.iterdir():
            if not entry.is_dir():
                continue
            if not (entry.name.endswith(".dist-info")
                    or entry.name.endswith(".data")):
                for sub in entry.iterdir():
                    if not sub.is_dir():
                        continue
                    sub_name = sub.name.replace("-", "_").replace(".",
                                                                  "_").lower()
                    if sub_name == normalized:
                        return True
                    if (sub /
                            "__init__.py").exists() and sub_name == normalized:
                        return True
                top = entry.name.replace("-", "_").replace(".", "_").lower()
                if top == normalized:
                    if (entry / "__init__.py").exists():
                        return True
        return False

    def _install_wheel(self, wheel_path: Path) -> Tuple[bool, str, bool]:
        """解压 .whl 到 resources/Lib/ 并加入 sys.path。

        返回 (成功/跳过, 包名, 是否跳过)。
        """
        import zipfile as _zf

        target = self._lib_dir
        if not self._is_valid_resource_path(target):
            return False, f"依赖安装目录无效: {target}", False
        target.mkdir(parents=True, exist_ok=True)
        if not self._is_valid_resource_path(target):
            return False, f"依赖安装目录无效: {target}", False

        whl_name = wheel_path.stem
        if not self._is_safe_path_component(whl_name):
            return False, f"wheel 路径无效: {whl_name}", False
        pip_name = self._pip_name_from_wheel(wheel_path)
        display_name = pip_name or whl_name

        if pip_name and self._is_package_available(pip_name):
            return True, display_name, True

        wheel_dest = target / whl_name
        if (not self._is_path_within(target, wheel_dest)
                or self._is_symlink_or_junction(wheel_dest)):
            return False, f"wheel 安装路径无效: {wheel_dest}", False
        if wheel_dest.exists():
            # 之前已解压过同一 wheel：只要 dist-info 还在就复用，避免重复解压
            try:
                already = any(
                    child.is_dir() and child.name.endswith(".dist-info")
                    for child in wheel_dest.iterdir())
            except OSError:
                already = False
            if already:
                self._register_lib_paths()
                return True, display_name, True
            shutil.rmtree(str(wheel_dest), ignore_errors=True)

        try:
            with _zf.ZipFile(str(wheel_path), "r") as zf:
                wheel_dest.mkdir()
                self._safe_extractall(zf, wheel_dest)
        except Exception as exc:
            if wheel_dest.exists():
                shutil.rmtree(str(wheel_dest), ignore_errors=True)
            return False, f"{display_name}: {exc}", False

        # wheel 解压后是 <wheel 根>/<包名>/ 结构，必须把 wheel 根目录加进
        # sys.path，否则 import <包名> 找不到（只加包目录是无效的）。
        self._register_lib_paths()

        return True, display_name, False

    def _register_lib_paths(self) -> None:
        """把 resources/Lib 及其下的 wheel 解压根目录加入 sys.path。"""
        lib_root = self._lib_dir
        if not lib_root.is_dir():
            return
        entries: List[str] = []
        try:
            entries.append(str(lib_root.resolve()))
        except OSError:
            entries.append(str(lib_root))
        try:
            children = list(lib_root.iterdir())
        except OSError:
            children = []
        for item in children:
            if (self._is_symlink_or_junction(item)
                    or not self._is_path_within(lib_root, item)
                    or not item.is_dir() or item.name.endswith(".dist-info")):
                continue
            try:
                entries.append(str(item.resolve()))
            except OSError:
                continue
        # 倒序插入，最终 sys.path 顺序为 Lib 根 -> 各 wheel 根
        for entry in reversed(entries):
            if entry not in sys.path:
                sys.path.insert(0, entry)

    def uninstall_module(self, module_name: str) -> bool:
        """卸载用户安装的模块（builtin 不能卸载）。"""
        mod = self._modules.get(module_name)
        if mod is None or mod.source != "user":
            return False

        install_dir = self._install_dir
        meta_path = self._user_meta_path
        if (not self._is_valid_resource_path(install_dir)
                or not self._is_path_within(install_dir, meta_path)
                or self._is_symlink_or_junction(meta_path)):
            return False
        if not install_dir.is_dir():
            return False

        meta = {}
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return False
        if not isinstance(meta, dict):
            return False

        dir_name = None
        for entry in install_dir.iterdir():
            if (entry.name.startswith("_")
                    or not self._is_safe_path_component(entry.name)
                    or self._is_symlink_or_junction(entry)
                    or not self._is_path_within(install_dir, entry)
                    or not entry.is_dir()
                    or self._contains_symlink_or_escape(entry)):
                continue
            entry_meta = meta.get(entry.name, {})
            recorded_name = entry_meta.get("module_name") if isinstance(
                entry_meta, dict) else None
            if (recorded_name == module_name
                    or (not recorded_name and entry.name == module_name)):
                dir_name = entry.name
                break

        if dir_name is None:
            return False

        target = install_dir / dir_name
        if (not self._is_path_within(install_dir, target)
                or self._is_symlink_or_junction(target)):
            return False
        if target.exists():
            shutil.rmtree(str(target), ignore_errors=True)
            if target.exists():
                return False

        meta.pop(dir_name, None)
        if (not self._is_path_within(install_dir, meta_path)
                or self._is_symlink_or_junction(meta_path)):
            return False
        meta_path.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        self._modules.pop(module_name, None)
        if module_name in self._loaded_order:
            self._loaded_order.remove(module_name)
            self.save_loaded_order(self._loaded_order)
        else:
            ModuleRegistry.invalidate_cache()
        return True
