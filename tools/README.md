# Tools 使用说明

## 目录结构

```text
tools/
├── module_packager.py      .ygtpkg 模块打包工具
├── build_translations.py  翻译构建工具
└── gui_demos/             手动 GUI 演示脚本
```

---

## GUI 演示

从项目根目录运行 next2 HTML 动画预览窗口：

```powershell
.\.venv\Scripts\python.exe tools\gui_demos\animate_next2_preview.py
```

窗口按顺序展示每个 HTML next2 动画，每种持续 5 秒；两侧红色竖线用于观察宽度变化，下方显示生成的 HTML 片段。

---

## 1. module_packager.py — 模块打包工具

将开发好的模块打包为 `.ygtpkg` 安装包，供 LogArchiveManager exe 端安装使用。

### 基本用法

```bash
# 打包单文件模块
python tools/module_packager.py src/core/core_Modules/image_compressor.py

# 打包目录模块（含 __init__.py）
python tools/module_packager.py src/core/core_Modules/my_module/

# 指定输出路径
python tools/module_packager.py src/resources/Modules/Image_Compressor/image_compressor.py -o modpkg/image_compressor.ygtpkg
python tools/module_packager.py src/resources/Modules/Test_Module/test_module.py -o modpkg/test_module.ygtpkg

# 额外指定 pip 包（如果工具自动分析漏掉了）
python tools/module_packager.py src/core/core_Modules/image_compressor.py --extra-imports opencv-python
```

### 打包流程

1. **AST 扫描** — 解析模块及其依赖的所有 `import` 语句
2. **分类处理** — 区分标准库、项目内部模块、第三方 pip 包
3. **相对导入重写** — 将 `from .module_api import` 重写为绝对路径，确保安装后仍能正确导入
4. **下载 wheel** — 用 `pip download` 拉取当前平台的 wheel 依赖包
5. **打包 .ygtpkg** — 生成 zip 格式的安装包

### .ygtpkg 包结构

```text
my_module.ygtpkg
├── manifest.json          模块元信息（名称、版本、依赖列表）
├── module/                模块源码
│   └── my_module.py
└── libs/                  wheel 依赖（.whl 文件）
    ├── Pillow-10.0.0-py3-none-any.whl
    └── numpy-1.24.0-cp311-win_amd64.whl
```

### 安装到 exe

exe 端界面 → 模块管理 → 安装按钮，选择 `.ygtpkg` 文件即可。安装后：

- 源码复制到 `resources/Modules/<模块名>/`
- wheel 解压到 `resources/Lib/`
- 程序自动将 `resources/Lib/` 加入 `sys.path`

---

## 2. build_translations.py — 翻译构建工具

扫描源码中的 `self.tr("...")` 调用，生成 `.qm` 翻译文件。

### 前置条件

需要安装 Qt Linguist 工具链（PySide6 自带）：

```bash
pip install pyside6
# lupdate / lrelease 位于 PySide6 安装目录下
```

### 用法

```bash
python tools/build_translations.py
```

脚本会自动执行三步流水线：

### 第一步：lupdate — 更新 .ts 模板

扫描 `src/` 下所有 `.py` 文件的 `self.tr("...")` 调用，更新 `.ts` 文件：

- 新增从未出现过的字符串（状态为 `unfinished`）
- 删除已不存在的旧条目

### 第二步：填充翻译

脚本内置 `EN_TRANSLATIONS` 字典（key=中文原文, value=英文翻译），自动填充 `.ts` 文件中的 `<translation>` 字段。

### 第三步：lrelease — 编译为 .qm

将 `.ts` 编译为 `.qm` 二进制文件，输出到 `src/resources/locales/`。

### 新增翻译的正确姿势

1. 代码里写 `self.tr("新的中文文本")`
2. 在 `build_translations.py` 的 `EN_TRANSLATIONS` 字典里加对应英文：

   ```python
   EN_TRANSLATIONS = {
       ...
       "新的中文文本": "New English text",
   }
   ```

3. 运行 `python tools/build_translations.py`
4. 检查输出中的 `Unmatched` 列表，确认没有漏掉的 key

---

## 3. 打包 exe 程序

### 打包前置条件

```bash
pip install pyinstaller pyside6
```

### 打包命令

项目根目录执行：

```bash
python -m PyInstaller --clean --noconfirm ArchiveFlowStudio.spec
```

### spec 文件说明 (`LogArchiveManager.spec`)

| 配置项 | 值 | 说明 |
| -------- | ----- | ----- |
| 入口 | `src/main.py` | 程序主入口 |
| datas | `src/resources` → `resources` | 资源文件（图标、配置、翻译、模块安装目录） |
| hiddenimports | 自动扫描 `src/core/core_Modules/*.py` 和包目录 | 内置模块无需逐个手动列入 |
| console | `False` | 无控制台窗口 |
| icon | `src/resources/icons/app_icon.ico` | 程序图标 |
| upx | `False` | 当前配置不启用 UPX 压缩 |

### 打包产物

```text
dist/ArchiveFlowStudio/
├── ArchiveFlowStudio.exe     主程序
└── _internal/                 依赖目录
    ├── resources/
    │   ├── Modules/           用户安装模块位置
    │   ├── Lib/               wheel 依赖解压位置
    │   ├── icons/
    │   ├── configs/
    │   └── locales/
    └── ... (PySide6 / Python 运行时)
```

### 内置模块 vs 用户模块

|    类型     |          位置           |          打包方式         |             示例                |
|-------------|-------------------------|---------------------------|---------------------------------|
| **内置模块**|`src/core/core_Modules/` | 由 spec 动态扫描并打进 exe|`file_handler`, `file_archiver`  |
| **用户模块**|`resources/Modules/`     |`.ygtpkg` 安装，不进 exe   |`image_compressor`, `test_module`|

### 新增内置模块

如果要把某个用户模块升级为内置模块：

1. 将 `.py` 放回 `src/core/core_Modules/`
2. 重新打包：`python -m PyInstaller --clean --noconfirm ArchiveFlowStudio.spec`

`ArchiveFlowStudio.spec` 会自动扫描顶层 `.py` 模块和含 `__init__.py` 的模块目录，无需手动维护 `hiddenimports` 列表。

### 新增用户模块

直接用 `module_packager.py` 打包为 `.ygtpkg`，在 exe 中通过模块管理界面安装即可，无需重新打包主程序。

## 4. 排查类型错误命令

确保 `pyright` 可从 `PATH` 调用，然后在仓库根目录运行：

```powershell
pyright
pyright --outputjson | Out-File .\pyright_report.json -Encoding utf8
```
