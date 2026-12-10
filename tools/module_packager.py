"""LogArchiveManager 模块打包工具。

用法:
    python tools/module_packager.py <module_file_or_dir> [--output path.ygtpkg]

.ygtpkg 内部结构:
    manifest.json        元数据(依赖列表、版本、平台)
    module/              模块源码 (保持目录结构)
    libs/                .whl 文件 (运行时解压到 resources/Lib/)
"""

from __future__ import annotations

import argparse
import ast
import re
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.version import APP_VERSION

try:
    STDLIB = set(sys.stdlib_module_names)
except AttributeError:
    STDLIB = {
        "abc",
        "argparse",
        "ast",
        "base64",
        "bisect",
        "calendar",
        "collections",
        "concurrent",
        "configparser",
        "contextlib",
        "copy",
        "csv",
        "ctypes",
        "dataclasses",
        "datetime",
        "decimal",
        "difflib",
        "email",
        "enum",
        "fileinput",
        "fnmatch",
        "fractions",
        "functools",
        "glob",
        "gzip",
        "hashlib",
        "heapq",
        "hmac",
        "html",
        "http",
        "importlib",
        "inspect",
        "io",
        "itertools",
        "json",
        "keyword",
        "linecache",
        "locale",
        "logging",
        "math",
        "mimetypes",
        "multiprocessing",
        "numbers",
        "operator",
        "os",
        "pathlib",
        "pickle",
        "pkgutil",
        "platform",
        "pprint",
        "queue",
        "re",
        "secrets",
        "shutil",
        "signal",
        "socket",
        "sqlite3",
        "stat",
        "string",
        "subprocess",
        "sys",
        "tarfile",
        "tempfile",
        "textwrap",
        "threading",
        "time",
        "traceback",
        "typing",
        "urllib",
        "uuid",
        "warnings",
        "weakref",
        "xml",
        "zipfile",
        "zlib",
    }

PROJECT_PREFIX = "src."

KNOWN_PIP_MAP = {
    "PIL": "Pillow",
    "cv2": "opencv-python",
    "yaml": "PyYAML",
    "numpy": "numpy",
    "psutil": "psutil",
    "flask": "flask",
    "flask_cors": "flask-cors",
    "click": "click",
    "PySide6": "PySide6",
    "shiboken6": "shiboken6",
}


def log(msg: str):
    print(f"  {msg}")


def analyze_imports(source_path: Path) -> Tuple[Set[str], Set[str], Set[str]]:
    stdlib: Set[str] = set()
    internal: Set[str] = set()
    third_party: Set[str] = set()
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                _classify(top, stdlib, internal, third_party, alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                full = f"{'.' * node.level}{node.module or ''}"
                internal.add(full)
                continue
            if node.module is None:
                continue
            top = node.module.split(".")[0]
            _classify(top, stdlib, internal, third_party, node.module)
    return stdlib, internal, third_party


def _classify(top: str, stdlib: Set[str], internal: Set[str],
              third_party: Set[str], full: str):
    if full.startswith(PROJECT_PREFIX) or top == "src":
        internal.add(full)
        return
    if top in STDLIB:
        stdlib.add(top)
        return
    third_party.add(top)


def _resolve_relative_import(level: int, module: Optional[str],
                             current_rel_path: str) -> Optional[str]:
    """把相对导入解析为绝对包路径。

    current_rel_path 是源文件相对于项目根的路径, 如 src/core/core_Modules/test_module.py
    """
    if level <= 0:
        return None
    parts = Path(current_rel_path).parts
    if parts[0] == "src":
        pkg_parts = list(parts[:-1])
    else:
        pkg_parts = []
    for _ in range(level - 1):
        if pkg_parts:
            pkg_parts.pop()
    if module:
        pkg_parts.extend(module.split("."))
    if not pkg_parts:
        return None
    return ".".join(pkg_parts)


def rewrite_relative_imports(source_code: str,
                             current_rel_path: str) -> Tuple[str, List[str]]:
    """把源码中的相对导入重写为绝对导入。返回 (新代码, 被重写的导入列表)。"""
    lines = source_code.splitlines(keepends=True)
    rewritten: List[str] = []

    single_line = re.compile(r'^(\s*from\s+)(\.+)([\w\.]*)(\s+import\s+.*)$')
    multi_start = re.compile(
        r'^(\s*from\s+)(\.+)([\w\.]*)(\s+import\s*\(\s*)$')

    i = 0
    while i < len(lines):
        line = lines[i]
        sm = single_line.match(line)
        mm = multi_start.match(line)
        if sm:
            level = len(sm.group(2))
            module = sm.group(3)
            remainder = sm.group(4).rstrip('\n\r')
            abs_path = _resolve_relative_import(level, module,
                                                current_rel_path)
            if abs_path:
                old = f"{sm.group(2)}{module}"
                rewritten.append(
                    f"from {old}{remainder.strip()}  →  from {abs_path}{remainder.strip()}"
                )
                lines[i] = f"{sm.group(1)}{abs_path}{remainder}\n"
        elif mm:
            level = len(mm.group(2))
            module = mm.group(3)
            abs_path = _resolve_relative_import(level, module,
                                                current_rel_path)
            if abs_path:
                old = f"{mm.group(2)}{module}"
                rewritten.append(
                    f"from {old} import (...)  →  from {abs_path} import (...)"
                )
                lines[i] = f"{mm.group(1)}{abs_path}{mm.group(4)}\n"
        i += 1

    return "".join(lines), rewritten


def verify_module_definition(source_path: Path) -> Tuple[bool, str, Dict]:
    try:
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
    except SyntaxError as e:
        return False, f"语法错误: {e}", {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "MODULE":
                    if not isinstance(node.value, ast.Call):
                        return False, "MODULE 不是 ModuleDefinition(...) 调用", {}
                    info = {}
                    for kw in node.value.keywords:
                        if kw.arg and isinstance(
                                kw.value,
                                ast.Constant) and kw.value.value is not None:
                            info[kw.arg] = kw.value.value
                    return True, "发现 MODULE 定义", info
    return False, "未找到 MODULE 对象", {}


def get_wheel_platform_tag() -> str:
    py_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    machine = platform.machine().lower()
    system = platform.system().lower()
    if system == "windows":
        plat = "win_amd64" if machine in ("amd64", "x86_64") else "win32"
    elif system == "linux":
        plat = "manylinux_2_28_x86_64" if machine in (
            "amd64", "x86_64") else f"linux_{machine}"
    elif system == "darwin":
        plat = "macosx_10_9_universal2" if machine == "arm64" else "macosx_10_9_x86_64"
    else:
        plat = f"{system}_{machine}"
    return f"{py_tag}-{py_tag}-{plat}"


def resolve_pip_package_name(import_name: str) -> Optional[str]:
    if import_name in KNOWN_PIP_MAP:
        return KNOWN_PIP_MAP[import_name]
    try:
        for dist in importlib.metadata.distributions():
            top_levels = dist.read_text("top_level.txt")
            if top_levels:
                names = [
                    n.strip() for n in top_levels.strip().splitlines()
                    if n.strip()
                ]
                if import_name in names:
                    return dist.metadata["Name"]
    except Exception:
        pass
    return None


def download_wheels(pip_names: List[str],
                    output_dir: Path) -> Tuple[List[Path], List[str]]:
    if not pip_names:
        return [], []
    platform_tag = get_wheel_platform_tag()
    wheel_paths: List[Path] = []
    failed: List[str] = []
    output_dir.mkdir(parents=True, exist_ok=True)
    for pip_name in pip_names:
        log(f"  下载 wheel: {pip_name} ...")
        target_dir = output_dir / pip_name
        target_dir.mkdir(exist_ok=True)
        cmd = [
            sys.executable,
            "-m",
            "pip",
            "download",
            pip_name,
            "--dest",
            str(target_dir),
            "--only-binary=:all:",
            "--no-deps",
            "--python-version",
            f"{sys.version_info.major}{sys.version_info.minor}",
            "--platform",
            platform_tag,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            cmd2 = [
                sys.executable, "-m", "pip", "download", pip_name, "--dest",
                str(target_dir), "--no-deps"
            ]
            result2 = subprocess.run(cmd2, capture_output=True, text=True)
            if result2.returncode != 0:
                failed.append(pip_name)
                shutil.rmtree(str(target_dir), ignore_errors=True)
                continue
        found = list(target_dir.glob("*.whl"))
        if found:
            for f in found:
                wheel_paths.append(f)
    return wheel_paths, failed


def build_package(
    source_path: Path,
    output_path: Optional[Path] = None,
    extra_imports: Optional[List[str]] = None,
) -> Tuple[bool, str, Optional[Path]]:
    source_path = source_path.resolve()
    if not source_path.exists():
        return False, f"路径不存在: {source_path}", None

    if source_path.is_dir():
        py_files = [
            p for p in source_path.rglob("*.py")
            if "__pycache__" not in p.parts
        ]
    else:
        py_files = [source_path]

    log(f"分析模块文件: {source_path.name}")

    all_third_party: Set[str] = set()
    module_info: Dict = {}
    found_module_def = False

    for pf in py_files:
        ok, msg, info = verify_module_definition(pf)
        if ok:
            found_module_def = True
            module_info = info
            log(f"  ✅ {pf.name}: {msg}")
        else:
            log(f"  📄 {pf.name}: {msg}")
        stdlib, internal, third = analyze_imports(pf)
        all_third_party.update(third)
        log(f"    stdlib:   {', '.join(sorted(stdlib)) or '(无)'}")
        if internal:
            log(f"    项目内:   {', '.join(sorted(internal))}")
        log(f"    第三方:   {', '.join(sorted(third)) or '(无)'}")

    if extra_imports:
        for imp in extra_imports:
            all_third_party.add(imp)

    if not found_module_def:
        return False, "❌ 未在任何 .py 文件中找到 MODULE 对象定义", None

    module_name = module_info.get("name") or source_path.stem
    display_name = module_info.get("display_name", module_name)
    version = module_info.get("version", "1.0")
    author = module_info.get("author", "")
    log(f"\n📦 模块信息: {display_name} v{version} (by {author or '未知'})")

    pip_names: List[str] = []
    unresolved: List[str] = []
    for imp_name in sorted(all_third_party):
        pip_name = resolve_pip_package_name(imp_name)
        if pip_name:
            pip_names.append(pip_name)
            log(f"  映射  {imp_name}  →  {pip_name}")
        else:
            unresolved.append(imp_name)
            log(f"  ⚠️  无法映射  {imp_name}")

    if output_path is None:
        output_path = PROJECT_ROOT / "modpkg" / (
            f"{module_name}_v{APP_VERSION}.ygtpkg"
        )

    log(f"\n🔧 准备打包...")
    log(f"  输出文件: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp_root:
        tmp = Path(tmp_root)
        module_dest = tmp / "module" / module_name
        module_dest.mkdir(parents=True, exist_ok=True)

        project_root = Path.cwd()

        def _copy_py(src_file: Path, dest_file: Path):
            code = src_file.read_text(encoding="utf-8")
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            dest_file.write_text(code, encoding="utf-8")

        if source_path.is_dir():
            for item in source_path.iterdir():
                if item.name.startswith("__pycache__"):
                    continue
                if item.is_dir():
                    for sub in item.rglob("*"):
                        if "__pycache__" in sub.parts:
                            continue
                        dest = module_dest / sub.relative_to(item)
                        if sub.is_dir():
                            dest.mkdir(parents=True, exist_ok=True)
                        elif sub.suffix == ".py":
                            _copy_py(sub, dest)
                        else:
                            shutil.copy2(str(sub), str(dest))
                elif item.suffix == ".py":
                    _copy_py(item, module_dest / item.name)
                else:
                    shutil.copy2(str(item), str(module_dest / item.name))
        else:
            _copy_py(source_path, module_dest / source_path.name)
            init_file = source_path.parent / "__init__.py"
            if init_file.exists():
                shutil.copy2(str(init_file), str(module_dest / "__init__.py"))
            else:
                (module_dest / "__init__.py").write_text(
                    f"from .{source_path.stem} import *\n",
                    encoding="utf-8",
                )

        if pip_names:
            log(f"\n📥 下载 {len(pip_names)} 个依赖包...")
            wheel_dir = tmp / "libs"
            wheels, failed = download_wheels(pip_names, wheel_dir)
            if wheels:
                log(f"  ✅ 下载成功 {len(wheels)} 个 wheel")
            if failed:
                log(f"  ❌ 下载失败: {', '.join(failed)}")

        manifest = {
            "format_version": 1,
            "application_version": APP_VERSION,
            "module": {
                "name": module_name,
                "display_name": display_name,
                "version": version,
                "author": author,
            },
            "platform": {
                "system": platform.system(),
                "python": f"{sys.version_info.major}.{sys.version_info.minor}",
                "wheel_tag": get_wheel_platform_tag(),
            },
            "dependencies": pip_names,
            "unresolved_imports": unresolved,
            "entry_dir": module_name,
        }
        (tmp / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        log(f"\n🗜️  打包为 {output_path.name} ...")
        with zipfile.ZipFile(str(output_path), "w",
                             zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(str(tmp)):
                for fname in files:
                    full = Path(root) / fname
                    arcname = full.relative_to(tmp)
                    zf.write(str(full), str(arcname))

        size_kb = output_path.stat().st_size / 1024
        log(f"\n✅ 打包完成! ({size_kb:.1f} KB)")
        log(f"   输出: {output_path}")

    return True, "成功", output_path


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(
        description="LogArchiveManager 模块打包工具 (.ygtpkg)", )
    parser.add_argument("module", help="模块的 .py 文件或目录路径")
    parser.add_argument("-o", "--output", help="输出 .ygtpkg 路径")
    parser.add_argument("--extra-imports",
                        nargs="*",
                        default=[],
                        help="额外收集的 pip 包名")
    args = parser.parse_args()
    source = Path(args.module)
    output = Path(args.output) if args.output else None
    ok, msg, path = build_package(source, output, args.extra_imports)
    if not ok:
        print(f"\n❌ {msg}", file=sys.stderr)
        sys.exit(1)
    print(f"\n✅ {msg}")
    if path:
        print(f"   已生成: {path}")


if __name__ == "__main__":
    main()
