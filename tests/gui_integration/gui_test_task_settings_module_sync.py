"""GUI 集成测试: 安装/卸载模块后任务设置页即时重建模块分组。"""

import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QTableWidget  # noqa: E402

from src.gui.content.task_settings_tab import TaskSettingsTab  # noqa: E402
from src.core.core_Modules import ModuleDefinition  # noqa: E402
from src.models.task import TaskConfig, TaskInfo  # noqa: E402


def _def(name: str) -> ModuleDefinition:
    return ModuleDefinition(
        name=name,
        display_name=name,
        description="",
        settings=[],
        execute=lambda *a, **k: None,
    )


class _FakeRegistry:
    def __init__(self, names):
        self._defs = [_def(n) for n in names]

    def invalidate_cache(self):
        pass

    def discover(self):
        return list(self._defs)

    def modules(self):
        return list(self._defs)


class TaskSettingsModuleSyncTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _make_tab(self, config=None):
        controller = Mock()
        controller.get_machine_names.return_value = []
        controller.get_machine_templates.return_value = []
        controller.get_task.return_value = TaskInfo(
            task_id="t1",
            config=config if config is not None else TaskConfig(),
            machine_name="M")
        tab = TaskSettingsTab("t1", controller)
        self.addCleanup(tab.close)
        return tab

    def _make_template_tab(self, template_name):
        controller = Mock()
        controller.get_machine_names.return_value = [template_name]
        controller.get_machine_templates.return_value = {
            template_name: {"machine": template_name}
        }
        controller.get_machine_template.return_value = {
            "machine": template_name
        }
        controller.delete_machine_template.return_value = "ok"
        controller.get_task.return_value = TaskInfo(
            task_id="t1", config=TaskConfig(), machine_name="M")
        tab = TaskSettingsTab("t1", controller)
        self.addCleanup(tab.close)
        return tab, controller

    def test_rebuilds_groups_when_module_set_changes(self):
        tab = self._make_tab()
        # 模拟首次已构建、但分组里还是旧模块
        tab._modules_built = True
        tab.module_controls = {"old_mod": {}}

        fake = _FakeRegistry(["new_mod"])
        with patch(
                "src.gui.content.task_settings_tab.ModuleRegistry",
                return_value=fake):
            tab._sync_module_groups()

        self.assertIn("new_mod", tab.module_controls)
        self.assertNotIn("old_mod", tab.module_controls)
        self.assertEqual([g.objectName() for g in tab.module_groups],
                         ["module_group"])
        self.assertEqual(tab.module_groups[0].title(), "new_mod")
        nav = [tab.nav_list.item(i).text()
               for i in range(tab.nav_list.count())]
        self.assertEqual(nav[-1], tab.tr("结束"))
        self.assertEqual(nav[3], "new_mod")

    def test_no_rebuild_when_module_set_unchanged(self):
        tab = self._make_tab()
        tab._modules_built = True
        tab.module_controls = {"same_mod": {}}

        fake = _FakeRegistry(["same_mod"])
        with patch(
                "src.gui.content.task_settings_tab.ModuleRegistry",
                return_value=fake) as mock_reg:
            tab._sync_module_groups()

        # 集合一致时不应重建：分组数仍为 0（旧桩分组未真正构建），控件保持不变
        self.assertEqual(set(tab.module_controls.keys()), {"same_mod"})
        mock_reg.assert_called_once()

    def test_sync_skipped_before_first_build(self):
        tab = self._make_tab()
        self.assertFalse(tab._modules_built)
        fake = _FakeRegistry(["late_mod"])
        with patch(
                "src.gui.content.task_settings_tab.ModuleRegistry",
                return_value=fake):
            tab._sync_module_groups()
        self.assertEqual(tab.module_controls, {})

    def test_template_actions_precede_template_selector(self):
        tab = self._make_tab()
        toolbar = tab.layout().itemAt(0).layout()

        self.assertLess(toolbar.indexOf(tab.load_btn),
                        toolbar.indexOf(tab.machine_label))
        self.assertLess(toolbar.indexOf(tab.save_template_btn),
                        toolbar.indexOf(tab.machine_label))
        self.assertLess(toolbar.indexOf(tab.machine_label),
                        toolbar.indexOf(tab.machine_combo))

    def test_template_buttons_have_no_icons_or_icon_padding(self):
        tab = self._make_tab()

        self.assertTrue(tab.load_btn.icon().isNull())
        self.assertTrue(tab.save_template_btn.icon().isNull())
        self.assertEqual(tab.load_btn.text(), tab.tr("载入"))
        self.assertEqual(tab.save_template_btn.text(), tab.tr("保存模板"))

    def test_machine_name_limit_and_template_delete_button(self):
        template_name = "Office"
        tab, _ = self._make_template_tab(template_name)

        self.assertEqual(tab.machine_name_edit.maxLength(), 12)
        tab.machine_name_edit.setText("1234567890123")
        self.assertEqual(tab.machine_name_edit.text(), "123456789012")
        toolbar = tab.layout().itemAt(0).layout()
        self.assertGreater(toolbar.indexOf(tab.delete_template_btn),
                           toolbar.indexOf(tab.machine_combo))

    def test_delete_template_requires_confirmation_and_removes_selection(self):
        tab, controller = self._make_template_tab("Office")

        with patch(
                "src.gui.content.task_settings_tab.show_question",
                return_value=True) as confirm:
            tab._delete_machine_template()

        confirm.assert_called_once()
        controller.delete_machine_template.assert_called_once_with("Office")
        self.assertEqual(tab.machine_combo.count(), 0)
        self.assertFalse(tab.delete_template_btn.isEnabled())

    def test_prerequisite_tables_fit_rows_without_internal_scrolling(self):
        tab = self._make_tab()
        tab.show()
        self.app.processEvents()
        tables = tab.findChildren(QTableWidget, "precondition_table")
        self.assertTrue(tables)

        for table in tables:
            self.assertTrue(
                all(table.rowHeight(row) == 28
                    for row in range(table.rowCount())))
            expected_height = (table.horizontalHeader().height() +
                               table.rowCount() * 28 +
                               2 * table.frameWidth())
            self.assertEqual(table.height(), expected_height)
            self.assertEqual(table.verticalScrollBar().maximum(), 0)

    def test_process_navigation_item_has_icon(self):
        tab = self._make_tab()

        tab._refresh_content_icons()

        self.assertFalse(tab.nav_list.item(2).icon().isNull())

    def test_general_navigation_item_has_icon(self):
        tab = self._make_tab()

        tab._refresh_content_icons()

        self.assertFalse(tab.nav_list.item(0).icon().isNull())


if __name__ == "__main__":
    unittest.main()
