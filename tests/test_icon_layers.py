"""图标分层渲染测试。

验证任务状态图标被正确拆分为「外圈灰色圈」与「内部图形」两层，
内部图形单独做透明度闪烁时，外圈灰色圈亮度保持恒定不变。
"""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QGraphicsOpacityEffect, QGridLayout, QLabel, QWidget)

from src.models.enums import TaskStatus  # noqa: E402
from src.utils.constants import STATUS_BLINK_DIM_OPACITY  # noqa: E402
from src.utils.icon_loader import get_icon_loader  # noqa: E402


class IconLayerRenderingTests(unittest.TestCase):
    """任务状态图标分层渲染的像素级验证。"""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.loader = get_icon_loader()
        cls.loader.set_theme("dark")

    @staticmethod
    def _pixel(image, x, y):
        color = image.pixelColor(x, y)
        return (color.red(), color.green(), color.blue(), color.alpha())

    def _grab_layers(self, opacity):
        """渲染 running 图标两层叠加，返回指定内部透明度下的截图。"""
        ring, inner = self.loader.get_task_icon_layers("running", 20)
        self.assertFalse(ring.isNull())
        self.assertFalse(inner.isNull())

        container = QWidget()
        container.setFixedSize(20, 20)
        layout = QGridLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        inner_lbl = QLabel(container)
        inner_lbl.setAttribute(Qt.WA_TranslucentBackground)
        inner_lbl.setPixmap(inner)
        ring_lbl = QLabel(container)
        ring_lbl.setAttribute(Qt.WA_TranslucentBackground)
        ring_lbl.setPixmap(ring)

        effect = QGraphicsOpacityEffect(inner_lbl)
        effect.setOpacity(opacity)
        inner_lbl.setGraphicsEffect(effect)

        layout.addWidget(inner_lbl, 0, 0)
        layout.addWidget(ring_lbl, 0, 0)
        container.resize(20, 20)
        container.show()
        self.app.processEvents()
        image = container.grab().toImage()
        container.close()
        return image

    def test_layers_are_split_into_ring_and_inner(self):
        ring, inner = self.loader.get_task_icon_layers("running", 20)
        self.assertFalse(ring.isNull())
        self.assertFalse(inner.isNull())
        self.assertEqual((ring.width(), ring.height()), (20, 20))
        self.assertEqual((inner.width(), inner.height()), (20, 20))

    def test_ring_keeps_brightness_while_inner_blinks(self):
        bright = self._grab_layers(1.0)
        dim = self._grab_layers(STATUS_BLINK_DIM_OPACITY)

        ring_bright = self._pixel(bright, 3, 10)
        ring_dim = self._pixel(dim, 3, 10)
        inner_bright = self._pixel(bright, 10, 8)
        inner_dim = self._pixel(dim, 10, 8)

        # (3, 10) 位于外圈灰色圈左侧边缘
        self.assertEqual(ring_bright[0], ring_bright[1])
        self.assertEqual(ring_bright[1], ring_bright[2])
        # 外圈像素在内部图形闪烁时保持恒定
        self.assertEqual(ring_bright, ring_dim)

        # 内部图形像素随透明度变化，而外圈保持恒定
        self.assertNotEqual(inner_bright, inner_dim)

    def test_all_task_statuses_produce_both_layers(self):
        for status in TaskStatus:
            ring, inner = self.loader.get_task_icon_layers(status.value, 20)
            self.assertFalse(ring.isNull(), status.value)
            self.assertFalse(inner.isNull(), status.value)
