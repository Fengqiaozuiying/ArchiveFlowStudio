# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

project_root = Path('.').resolve()
src_dir = project_root / 'src'

core_modules_dir = src_dir / 'core' / 'core_Modules'
hiddenimports = []
if core_modules_dir.exists():
    for f in core_modules_dir.glob('*.py'):
        mod_name = f.stem
        if not mod_name.startswith('_') and mod_name != 'module_api':
            hiddenimports.append(f'src.core.core_Modules.{mod_name}')
    for d in core_modules_dir.iterdir():
        if d.is_dir() and (d / '__init__.py').exists():
            if not d.name.startswith('_'):
                hiddenimports.append(f'src.core.core_Modules.{d.name}')

resources_dir = src_dir / 'resources'
styles_dir = src_dir / 'gui' / 'styles'

skip_dirs = {'Lib', 'Modules', '__pycache__'}
skip_files = {'.gitkeep', '__init__.py'}

datas = []
if resources_dir.exists():
    for item in resources_dir.iterdir():
        if item.name in skip_dirs or item.name in skip_files or item.name.startswith('.'):
            continue
        datas.append((str(item), f'resources/{item.name}'))
if styles_dir.exists():
    for f in styles_dir.iterdir():
        if f.is_file() and f.name not in skip_files:
            datas.append((str(f), 'src/gui/styles'))
a = Analysis(
    [str(src_dir / 'main.py')],
    pathex=[str(project_root), str(src_dir)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports + [
        'PySide6',
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets',
        'PySide6.QtSvg',
        'numpy',
        'PIL',
        'psutil',
        'cryptography',
        'cryptography.fernet',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='LogArchiveManager',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # exe 自带应用图标：不写这一项时产物用的是 PyInstaller 默认图标，
    # 任务栏/资源管理器在"回退到 exe 图标"的路径上就会显示成空白页
    icon=str(src_dir / 'resources' / 'icons' / 'app_icon.ico'),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='LogArchiveManager',
)