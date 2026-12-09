import sys
from pathlib import Path
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu

# Add project root to the Python path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.gui.widgets.rounded_menu import RoundedMenu

@pytest.fixture
def app(qapp):
    return qapp

def test_rounded_menu_visual_properties(app):
    """
    Tests the visual properties of RoundedMenu to ensure correct shadow and background settings.
    """
    menu = RoundedMenu()
    
    # 1. Verify NoDropShadowWindowHint is set
    assert menu.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
    
    # 2. Verify WA_TranslucentBackground is enabled by default
    assert menu.testAttribute(Qt.WA_TranslucentBackground)
    
    # 3. Verify no polygon mask is applied when translucent
    assert menu.mask().isEmpty()

    # 4. Verify mask is applied when not translucent
    menu.setAttribute(Qt.WA_TranslucentBackground, False)
    menu.show() # Mask is created on show
    assert not menu.mask().isEmpty()
