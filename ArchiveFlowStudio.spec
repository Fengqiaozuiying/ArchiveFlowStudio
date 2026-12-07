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
datas.extend([
    (str(project_root / 'README.md'), '.'),
    (str(project_root / 'README.en.md'), '.'),
])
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
        'psutil',
        'cryptography',
        'cryptography.fernet',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # numpy 仅被 resources/Modules/Image_Compressor 使用；该模块还依赖未打包的
    # opencv(cv2)，在冻结环境里本就加载失败，故整体剔除，省 ~26MB。
    # QtQml/QtQuick/QtPdf/QtNetwork/QtOpenGL/QtVirtualKeyboard 在源码中无任何引用。
    excludes=[
        'pytest',
        'numpy',
        'numpy.libs',
        'tkinter',
        '_tkinter',
        'tcl',
        'tk',
        'PySide6.QtQml',
        'PySide6.QtQuick',
        'PySide6.QtPdf',
        'PySide6.QtNetwork',
        'PySide6.QtOpenGL',
        'PySide6.QtVirtualKeyboard',
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

# ---------------------------------------------------------------
# 体积裁剪（不依赖 PyInstaller hook 行为，直接过滤最终产物清单）
#   1) rclone 只保留 rclone.exe，丢掉 README/.1/git-log 等文档（~11MB）
#   2) 剔除未使用的 Qt 运行库（QtQuick/Qml/Pdf/Network/OpenGL/VirtualKeyboard，~19MB）
#   3) 剔除 numpy 及其随包 DLL（~26MB）
# ---------------------------------------------------------------
KEEP_OUT_NAMES = {
    # Qt 未使用模块
    'Qt6Pdf.dll', 'Qt6Quick.dll', 'Qt6Qml.dll', 'Qt6QmlModels.dll',
    'Qt6QmlMeta.dll', 'Qt6QmlWorkerScript.dll', 'Qt6OpenGL.dll',
    'Qt6Network.dll', 'Qt6VirtualKeyboard.dll',
    'QtPdf.pyd', 'QtQuick.pyd', 'QtQml.pyd', 'QtQmlModels.pyd',
    'QtQmlMeta.pyd', 'QtOpenGL.pyd', 'QtNetwork.pyd',
    'QtVirtualKeyboard.pyd',
    # rclone 附带文档
    'README.html', 'README.txt', 'rclone.1', 'git-log.txt',
    # tcl/tk（原 tkinter.messagebox 已改为 QMessageBox/stderr）
    'tcl86t.dll', 'tk86t.dll', '_tkinter.pyd',
}
KEEP_OUT_PLUGIN_DIRS = {'tls', 'networkinformation'}  # 仅 QtNetwork 使用
KEEP_OUT_DIR_PARTS = {'_tcl_data', '_tk_data', 'tcl8'}


def _keep(entry):
    dest = str(entry[0]).replace('\\', '/')
    parts = dest.split('/')
    lower_parts = [part.lower() for part in parts]
    if '7-zip' in lower_parts:
        name = lower_parts[-1]
        return name in {'7z.exe', '7z.dll', 'license.txt'}
    if parts[-1] in KEEP_OUT_NAMES:
        return False
    # numpy / numpy.libs / numpy-x.y.z.dist-info
    if any(p == 'numpy' or p.startswith('numpy.') or p.startswith('numpy-')
           for p in parts):
        return False
    if any(p in KEEP_OUT_PLUGIN_DIRS for p in parts):
        return False
    if any(p in KEEP_OUT_DIR_PARTS for p in parts):
        return False
    return True


a.binaries = [entry for entry in a.binaries if _keep(entry)]
a.datas = [entry for entry in a.datas if _keep(entry)]

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ArchiveFlowStudio',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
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
    upx=False,
    name='ArchiveFlowStudio',
)