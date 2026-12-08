# tests/test_task_import_export.py
"""
任务与分组配置 JSON 独立导入/导出及冲突解决策略单元测试。
"""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from src.controllers.completed_record_store import CompletedRecordStore
from src.controllers.task_controller import TaskController
from src.controllers.task_group_manager import TaskGroupManager
from src.controllers.task_lifecycle_coordinator import TaskLifecycleCoordinator
from src.controllers.task_maintenance_manager import TaskMaintenanceManager
from src.controllers.task_store import TaskStore
from src.models.enums import TaskStatus
from src.models.group import DEFAULT_GROUP_ID, TaskGroup
from src.models.task import ImportResult, TaskConfig, TaskInfo
from src.gui.dialogs.task_conflict_dialog import TaskConflictDialog

app = QApplication.instance() or QApplication([])


class TaskImportExportTests(unittest.TestCase):
    """测试任务与分组的独立导入、导出及冲突处理。"""

    def _create_controller(self, temp_dir: str) -> TaskController:
        config_dir = Path(temp_dir) / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        tasks_dir = config_dir / "tasks"
        groups_path = config_dir / "groups.json"
        loop_state_path = config_dir / "tasks_loop_state.json"

        def create_group_manager(tasks, save_task, parent=None):
            return TaskGroupManager(
                tasks, save_task, path=groups_path, parent=parent
            )

        def create_lifecycle(**kwargs):
            return TaskLifecycleCoordinator(
                **kwargs, loop_state_path=loop_state_path
            )

        with patch(
            "src.controllers.task_controller.TaskStore",
            return_value=TaskStore(tasks_dir),
        ), patch(
            "src.controllers.task_controller.CompletedRecordStore",
            return_value=CompletedRecordStore(config_dir / "completed_records"),
        ), patch(
            "src.controllers.task_controller.TaskGroupManager",
            side_effect=create_group_manager,
        ), patch(
            "src.controllers.task_controller.TaskLifecycleCoordinator",
            side_effect=create_lifecycle,
        ), patch(
            "src.controllers.task_configuration_manager.get_config_path",
            side_effect=lambda name: config_dir / name,
        ):
            return TaskController("unused")

    # ==================================================================
    # 1. 单任务导出与再导入一致性
    # ==================================================================

    def test_single_task_export_and_reimport_consistency(self):
        """测试单任务导出为标准 JSON 格式并再导入的一致性。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            controller = self._create_controller(temp_dir)

            # 创建拥有完整参数的测试任务
            original_dir = str(temp_path / "valid_source_folder")
            Path(original_dir).mkdir(parents=True, exist_ok=True)

            config = TaskConfig(
                task_name="DailyArchiver",
                schedule_time=7200,
                use_global_schedule=False,
                debug=True,
                max_runtime_seconds=300,
                machine_name="Host-A",
                directory=original_dir,
                list_depth=4,
                max_scan_folders=20,
                scan_blacklist=[".git", "node_modules"],
                exclude_empty_folders=True,
                modules={
                    "archive": {"enabled": True, "format": "7z"},
                    "file_CDC": {"enabled": False, "time_threshold": 15},
                },
                module_order=["file_CDC", "archive"],
                cleanup_enabled=True,
                cleanup_depth=1,
                cleanup_blacklist=["*.log"],
                log_save_enabled=True,
                log_save_path=str(temp_path / "logs"),
            )
            task_id = controller.add_task(config)
            controller.save_task(task_id)

            # 导出到 JSON
            export_file = temp_path / "exported_task.json"
            success = controller.export_task(task_id, str(export_file))
            self.assertTrue(success)
            self.assertTrue(export_file.exists())

            # 验证导出文件协议结构
            data = json.loads(export_file.read_text(encoding="utf-8"))
            self.assertEqual(data.get("export_type"), "archiveflow_task")
            self.assertEqual(data.get("schema_version"), 1)
            self.assertIn("exported_at", data)
            self.assertIn("task", data)
            self.assertEqual(data["task"]["task_name"], "DailyArchiver")
            self.assertEqual(data["task"]["schedule_time"], 7200)
            self.assertEqual(data["task"]["directory"], original_dir)
            self.assertEqual(data["task"]["module_order"], ["file_CDC", "archive"])

            # 在新控制器中导入
            new_controller = self._create_controller(
                str(temp_path / "new_env")
            )
            result = new_controller.import_tasks_from_file(
                str(export_file), conflict_policy="rename"
            )

            self.assertTrue(result.success)
            self.assertEqual(len(result.imported_task_ids), 1)
            self.assertEqual(len(result.invalid_path_warnings), 0)

            imported_id = result.imported_task_ids[0]
            imported_task = new_controller.get_task(imported_id)
            self.assertIsNotNone(imported_task)
            imported_cfg = imported_task.config

            # 校验各配置属性完全恢复
            self.assertEqual(imported_cfg.task_name, "DailyArchiver")
            self.assertEqual(imported_cfg.schedule_time, 7200)
            self.assertEqual(imported_cfg.debug, True)
            self.assertEqual(imported_cfg.max_runtime_seconds, 300)
            self.assertEqual(imported_cfg.machine_name, "Host-A")
            self.assertEqual(imported_cfg.directory, original_dir)
            self.assertEqual(imported_cfg.list_depth, 4)
            self.assertEqual(imported_cfg.max_scan_folders, 20)
            self.assertEqual(
                imported_cfg.scan_blacklist, [".git", "node_modules"]
            )
            self.assertEqual(imported_cfg.exclude_empty_folders, True)
            self.assertEqual(imported_cfg.modules["archive"]["format"], "7z")
            self.assertEqual(
                imported_cfg.module_order, ["file_CDC", "archive"]
            )
            self.assertEqual(imported_cfg.cleanup_enabled, True)

            controller.cleanup()
            new_controller.cleanup()

    # ==================================================================
    # 2. 分组导出与包含任务完整恢复
    # ==================================================================

    def test_group_export_and_reimport_recovery(self):
        """测试整组导出及组内多个任务与顺序的恢复。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            controller = self._create_controller(temp_dir)

            # 创建自定义分组及任务
            group_id = controller.create_group("ProjectBackup")

            t1_id = controller.add_task(
                TaskConfig(task_name="Task-Alpha", schedule_time=1800),
                group_id=group_id,
            )
            controller.save_task(t1_id)

            t2_id = controller.add_task(
                TaskConfig(task_name="Task-Beta", schedule_time=3600),
                group_id=group_id,
            )
            controller.save_task(t2_id)

            # 导出整组
            export_file = temp_path / "exported_group.json"
            self.assertTrue(controller.export_group(group_id, str(export_file)))

            # 检查文件格式规范
            data = json.loads(export_file.read_text(encoding="utf-8"))
            self.assertEqual(data.get("export_type"), "archiveflow_group")
            self.assertEqual(data.get("schema_version"), 1)
            self.assertEqual(data["group"]["name"], "ProjectBackup")
            self.assertEqual(len(data["tasks"]), 2)
            self.assertEqual(data["tasks"][0]["task_name"], "Task-Alpha")
            self.assertEqual(data["tasks"][1]["task_name"], "Task-Beta")

            # 在新控制器环境中导入整组
            new_controller = self._create_controller(
                str(temp_path / "new_env2")
            )
            result = new_controller.import_tasks_from_file(str(export_file))

            self.assertTrue(result.success)
            self.assertEqual(len(result.imported_task_ids), 2)
            self.assertEqual(len(result.imported_group_ids), 1)

            # 验证新环境内自动创建对应分组
            created_gid = result.imported_group_ids[0]
            new_group = new_controller.get_group(created_gid)
            self.assertIsNotNone(new_group)
            self.assertEqual(new_group.name, "ProjectBackup")

            # 验证组内任务归属与顺序
            task_order = new_controller.get_task_order_in_group(created_gid)
            self.assertEqual(len(task_order), 2)
            self.assertEqual(
                new_controller.get_task(task_order[0]).config.task_name,
                "Task-Alpha",
            )
            self.assertEqual(
                new_controller.get_task(task_order[1]).config.task_name,
                "Task-Beta",
            )

            controller.cleanup()
            new_controller.cleanup()

    # ==================================================================
    # 3. 冲突策略：rename
    # ==================================================================

    def test_conflict_policy_rename(self):
        """测试同名冲突时 rename 策略：自动生成副本名称并分配新 task_id。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            controller = self._create_controller(temp_dir)

            # 初始任务
            orig_id = controller.add_task(
                TaskConfig(task_name="SyncTask", schedule_time=1000)
            )
            controller.save_task(orig_id)

            # 准备待导入的同名任务数据
            import_data = {
                "export_type": "archiveflow_task",
                "schema_version": 1,
                "task": TaskConfig(
                    task_name="SyncTask", schedule_time=2000
                ).to_dict(),
            }

            result = controller.import_tasks_from_dict(
                import_data, conflict_policy="rename"
            )

            self.assertTrue(result.success)
            self.assertEqual(len(result.imported_task_ids), 1)
            new_id = result.imported_task_ids[0]
            self.assertNotEqual(new_id, orig_id)
            self.assertEqual(
                result.renamed_tasks, {"SyncTask": "SyncTask (1)"}
            )

            # 原任务保持不变
            self.assertEqual(
                controller.get_task(orig_id).config.task_name, "SyncTask"
            )
            self.assertEqual(
                controller.get_task(orig_id).config.schedule_time, 1000
            )

            # 新任务拥有新名称与新配置
            new_task = controller.get_task(new_id)
            self.assertIsNotNone(new_task)
            self.assertEqual(new_task.config.task_name, "SyncTask (1)")
            self.assertEqual(new_task.config.schedule_time, 2000)

            # 再次导入，递增序号为 (2)
            result2 = controller.import_tasks_from_dict(
                import_data, conflict_policy="rename"
            )
            self.assertEqual(
                result2.renamed_tasks, {"SyncTask": "SyncTask (2)"}
            )

            controller.cleanup()

    # ==================================================================
    # 4. 冲突策略：overwrite (空闲任务与活跃任务)
    # ==================================================================

    def test_conflict_policy_overwrite_idle_task(self):
        """测试同名冲突时 overwrite 策略对空闲任务生效：更新配置并保留 task_id。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            controller = self._create_controller(temp_dir)

            orig_id = controller.add_task(
                TaskConfig(
                    task_name="Overwritable",
                    directory="C:/old_path",
                    schedule_time=100,
                )
            )
            controller.save_task(orig_id)

            import_data = {
                "export_type": "archiveflow_task",
                "schema_version": 1,
                "task": TaskConfig(
                    task_name="Overwritable",
                    directory="C:/new_path",
                    schedule_time=500,
                ).to_dict(),
            }

            updated_emitted = []
            controller.task_settings_updated.connect(updated_emitted.append)

            result = controller.import_tasks_from_dict(
                import_data, conflict_policy="overwrite"
            )

            self.assertTrue(result.success)
            self.assertEqual(result.overwritten_tasks, ["Overwritable"])
            self.assertEqual(result.imported_task_ids, [orig_id])
            self.assertIn(orig_id, updated_emitted)

            # 验证原任务对象配置已被成功覆盖
            task = controller.get_task(orig_id)
            self.assertEqual(task.config.directory, "C:/new_path")
            self.assertEqual(task.config.schedule_time, 500)

            controller.cleanup()

    def test_conflict_policy_overwrite_active_task_blocked(self):
        """测试活跃运行中的任务被安全保护，禁止被 overwrite 并返回错误。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            controller = self._create_controller(temp_dir)

            task_id = controller.add_task(
                TaskConfig(task_name="ActiveTask", schedule_time=100)
            )
            controller.save_task(task_id)

            # 模拟任务处于运行状态
            task = controller.get_task(task_id)
            task.status = TaskStatus.RUNNING

            import_data = {
                "export_type": "archiveflow_task",
                "schema_version": 1,
                "task": TaskConfig(
                    task_name="ActiveTask", schedule_time=9999
                ).to_dict(),
            }

            result = controller.import_tasks_from_dict(
                import_data, conflict_policy="overwrite"
            )

            # 覆盖被安全阻止
            self.assertIn("无法覆盖", "".join(result.errors))
            self.assertNotIn("ActiveTask", result.overwritten_tasks)
            self.assertEqual(len(result.imported_task_ids), 0)

            # 原任务配置未被更改
            self.assertEqual(
                controller.get_task(task_id).config.schedule_time, 100
            )

            controller.cleanup()

    # ==================================================================
    # 5. 冲突策略：skip
    # ==================================================================

    def test_conflict_policy_skip(self):
        """测试同名冲突时 skip 策略：跳过同名任务，保留原配置。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            controller = self._create_controller(temp_dir)

            orig_id = controller.add_task(
                TaskConfig(task_name="SkipMe", schedule_time=123)
            )
            controller.save_task(orig_id)

            import_data = {
                "export_type": "archiveflow_task",
                "schema_version": 1,
                "task": TaskConfig(
                    task_name="SkipMe", schedule_time=456
                ).to_dict(),
            }

            result = controller.import_tasks_from_dict(
                import_data, conflict_policy="skip"
            )

            self.assertTrue(result.success)
            self.assertEqual(result.skipped_tasks, ["SkipMe"])
            self.assertEqual(len(result.imported_task_ids), 0)

            # 原配置保持不变
            self.assertEqual(
                controller.get_task(orig_id).config.schedule_time, 123
            )
            self.assertEqual(len(controller.get_all_tasks()), 1)

            controller.cleanup()

    # ==================================================================
    # 6. 不存在路径的警告捕获 (环境自适应)
    # ==================================================================

    def test_invalid_path_warnings_captured(self):
        """测试跨机器迁移环境自适应：若任务源目录在本地不存在，记录警告而不中断导入。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            controller = self._create_controller(temp_dir)

            # 构造一个肯定不存在的跨系统路径和一个存在路径
            valid_dir = str(temp_path / "exists_locally")
            Path(valid_dir).mkdir(parents=True, exist_ok=True)
            non_existent_dir = r"X:\NonExistentDrive\Archives_98765\Data"

            import_data = {
                "export_type": "archiveflow_group",
                "schema_version": 1,
                "group": {"name": "MigrationGroup"},
                "tasks": [
                    TaskConfig(
                        task_name="ValidPathTask", directory=valid_dir
                    ).to_dict(),
                    TaskConfig(
                        task_name="InvalidPathTask", directory=non_existent_dir
                    ).to_dict(),
                    TaskConfig(
                        task_name="EmptyPathTask", directory=""
                    ).to_dict(),
                ],
            }

            result = controller.import_tasks_from_dict(import_data)

            self.assertTrue(result.success)
            self.assertEqual(len(result.imported_task_ids), 3)

            # 路径警告验证
            self.assertEqual(len(result.invalid_path_warnings), 2)
            warning_text = "\n".join(result.invalid_path_warnings)
            self.assertIn("InvalidPathTask", warning_text)
            self.assertIn("EmptyPathTask", warning_text)
            self.assertNotIn("ValidPathTask", warning_text)

            controller.cleanup()

    # ==================================================================
    # 7. 损坏/非法 JSON 格式与异常处理
    # ==================================================================

    def test_corrupt_and_illegal_json_handling(self):
        """测试损坏、非 JSON 格式、不存在文件以及结构非法时的容错处理。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            controller = self._create_controller(temp_dir)

            # 1. 语法损坏的 JSON 文件
            bad_json_file = temp_path / "broken.json"
            bad_json_file.write_text("{ \"task_name\": \"broken\",,, ", encoding="utf-8")

            res1 = controller.import_tasks_from_file(str(bad_json_file))
            self.assertFalse(res1.success)
            self.assertTrue(any("JSON 格式解析失败" in err for err in res1.errors))

            # 2. 不存在的文件
            non_existent = temp_path / "does_not_exist.json"
            res2 = controller.import_tasks_from_file(str(non_existent))
            self.assertFalse(res2.success)
            self.assertTrue(any("配置文件不存在" in err for err in res2.errors))

            # 3. 根节点为非对象/列表 (如整数或字符串)
            invalid_root_file = temp_path / "invalid_root.json"
            invalid_root_file.write_text("12345", encoding="utf-8")
            res3 = controller.import_tasks_from_file(str(invalid_root_file))
            self.assertFalse(res3.success)
            self.assertTrue(any("必须是 JSON 对象或列表" in err for err in res3.errors))

            # 4. 空配置字典或缺少任务信息
            empty_dict_file = temp_path / "empty.json"
            empty_dict_file.write_text("{}", encoding="utf-8")
            res4 = controller.import_tasks_from_file(str(empty_dict_file))
            self.assertFalse(res4.success)

            # 5. 非法 conflict_policy
            with self.assertRaises(ValueError):
                controller.import_tasks_from_dict(
                    {"task_name": "T"}, conflict_policy="unsupported_policy"
                )

            controller.cleanup()

    # ==================================================================
    # 8. 兼容直接读取单个纯 TaskConfig 字典的 JSON 文件
    # ==================================================================

    def test_pure_task_config_dict_compatibility(self):
        """测试兼容无 envelope 的裸 TaskConfig JSON 文件。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            controller = self._create_controller(temp_dir)

            raw_config = {
                "task_name": "PureRawTask",
                "directory": "",
                "schedule_time": 1800,
                "debug": True,
                "modules": {"archive": {"enabled": True}},
                "module_order": ["archive"],
            }
            raw_file = temp_path / "raw_task.json"
            raw_file.write_text(json.dumps(raw_config), encoding="utf-8")

            result = controller.import_tasks_from_file(str(raw_file))
            self.assertTrue(result.success)
            self.assertEqual(len(result.imported_task_ids), 1)

            task = controller.get_task(result.imported_task_ids[0])
            self.assertIsNotNone(task)
            self.assertEqual(task.config.task_name, "PureRawTask")
            self.assertEqual(task.config.schedule_time, 1800)
            self.assertTrue(task.config.debug)

            controller.cleanup()

    # ==================================================================
    # 9. 冲突预览 preview_import_conflicts
    # ==================================================================

    def test_preview_import_conflicts(self):
        """测试导入前预览冲突任务名称。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            controller = self._create_controller(temp_dir)

            t1 = controller.add_task(TaskConfig(task_name="Task1"))
            controller.save_task(t1)
            t2 = controller.add_task(TaskConfig(task_name="Task2"))
            controller.save_task(t2)

            batch_data = {
                "tasks": [
                    {"task_name": "Task1"},
                    {"task_name": "Task3"},
                    {"task_name": "Task2"},
                ]
            }
            batch_file = temp_path / "batch.json"
            batch_file.write_text(json.dumps(batch_data), encoding="utf-8")

            conflicts = controller.preview_import_conflicts(str(batch_file))
            self.assertEqual(set(conflicts), {"Task1", "Task2"})

            controller.cleanup()

    # ==================================================================
    # 10. 对话框交互测试 TaskConflictDialog
    # ==================================================================

    def test_task_conflict_dialog_actions(self):
        """测试任务冲突对话框的策略选择响应。"""
        dialog = TaskConflictDialog(["ConflictTaskA", "ConflictTaskB"])
        self.assertEqual(dialog.list_widget.count(), 2)

        # 测试重命名点击
        dialog._on_rename()
        self.assertEqual(dialog.selected_policy, "rename")

        # 测试覆盖点击
        dialog._on_overwrite()
        self.assertEqual(dialog.selected_policy, "overwrite")

        # 测试跳过点击
        dialog._on_skip()
        self.assertEqual(dialog.selected_policy, "skip")

        # 测试取消
        dialog._on_cancel()
        self.assertIsNone(dialog.selected_policy)


if __name__ == "__main__":
    unittest.main()
