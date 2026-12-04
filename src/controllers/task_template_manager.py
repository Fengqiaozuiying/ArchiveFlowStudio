# src/controllers/task_template_manager.py
"""机器模板的读取、缓存和保存。"""

import json
from pathlib import Path
from typing import Dict, List, Optional

from ..core.core_Modules import ModuleRegistry
from ..models.task import TaskConfig
from ..utils.path_utils import get_config_path
from ..utils.user_operation_logger import operation_logger


class TaskTemplateManager:
    """管理机器模板文件及其内存缓存。"""

    def __init__(self, config_path: Optional[Path] = None):
        self._config_path = config_path
        self._templates_cache: Optional[Dict[str, dict]] = None
        self._machines_cache: Optional[List[dict]] = None

    def get_machine_templates(self) -> Dict[str, dict]:
        if self._templates_cache is not None:
            return self._templates_cache
        path = self._config_path or get_config_path("machines.json")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            result = data.get("templates", data) if isinstance(
                data.get("templates"), dict) else data
            self._templates_cache = result
            operation_logger.log_dbg(
                f"载入机器模板 — {len(result)} 个, path={path.name}")
            return result
        except (OSError, TypeError, ValueError):
            self._templates_cache = {}
            return {}

    def get_machine_template(self, name: str) -> Optional[dict]:
        return self.get_machine_templates().get(name)

    def save_machine_template(self,
                              name: str,
                              config: TaskConfig,
                              overwrite: bool = False) -> str:
        name = name.strip()
        if not name:
            return "invalid"
        templates = self.get_machine_templates()
        if name in templates and not overwrite:
            return "exists"

        registry = ModuleRegistry()
        registry.discover()
        versions = {
            module.name: module.version
            for module in registry.modules()
        }

        serialized_modules = {}
        for module_name, module_values in (config.modules or {}).items():
            entry = (dict(module_values)
                     if isinstance(module_values, dict) else {})
            entry["_version"] = versions.get(module_name, "unknown")
            serialized_modules[module_name] = entry

        templates[name] = {
            "schema_version": 2,
            "machine": name,
            "start": {
                "directory": config.directory,
                "list_depth": config.list_depth,
                "max_scan_folders": config.max_scan_folders,
                "scan_blacklist": config.scan_blacklist,
                "exclude_empty_folders": config.exclude_empty_folders,
            },
            "modules": serialized_modules,
            "module_order": config.module_order,
            "end": {
                "cleanup_enabled": config.cleanup_enabled,
                "cleanup_depth": config.cleanup_depth,
                "cleanup_blacklist": config.cleanup_blacklist,
                "log_save_enabled": config.log_save_enabled,
                "log_save_path": config.log_save_path,
            },
        }
        path = self._config_path or get_config_path("machines.json")
        try:
            path.write_text(json.dumps({"templates": templates},
                                       ensure_ascii=False,
                                       indent=2),
                            encoding="utf-8")
            self._templates_cache = None
            self._machines_cache = None
            operation_logger.log(
                f"机器模板保存成功 — name={name}, overwrite={overwrite}")
            return "ok"
        except Exception as e:
            operation_logger.log_error(f"机器模板保存失败 — name={name}", exc=e)
            return "invalid"

    def delete_machine_template(self, name: str) -> str:
        name = name.strip()
        templates = self.get_machine_templates()
        if not name or name not in templates:
            return "not_found"

        updated_templates = dict(templates)
        del updated_templates[name]
        path = self._config_path or get_config_path("machines.json")
        try:
            path.write_text(json.dumps({"templates": updated_templates},
                                       ensure_ascii=False,
                                       indent=2),
                            encoding="utf-8")
            self._templates_cache = updated_templates
            self._machines_cache = None
            operation_logger.log(f"机器模板删除成功 — name={name}")
            return "ok"
        except Exception as e:
            operation_logger.log_error(f"机器模板删除失败 — name={name}", exc=e)
            return "invalid"

    def get_machine_names(self) -> List[str]:
        return [
            machine.get("machine", f"机器{index}")
            for index, machine in enumerate(self.get_machines())
        ]

    def get_machines(self) -> List[dict]:
        if self._machines_cache is None:
            self._machines_cache = list(self.get_machine_templates().values())
        return self._machines_cache
