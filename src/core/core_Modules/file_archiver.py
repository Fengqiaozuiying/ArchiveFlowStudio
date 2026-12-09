"""压缩模块的元数据和执行适配器。"""

import os
import time
import queue
import threading
import binascii
import hashlib
from pathlib import Path
import re
import json
import shutil
import subprocess
from typing import Any, Callable, List, Optional, Tuple
from threading import Event

"""from ..errors import ArchiveInterruptedError
from .module_api import ModuleDefinition, SettingDefinition, ValidationError
from ..archive_file_traversal import LogFolderDir""
from ..archive_manager import LogArchiveManager
from ..module_context import ModuleContext
from ...utils.module_translator import module_translation as m_tr
from ...utils.path_utils import get_resources_dir
from ...utils.subprocess_utils import hidden_process_kwargs

MODULE_TRANSLATIONS = {
    "display_name": "压缩文件",
    "description": "按时间和数量限制将文件夹压缩到目标目录。",
    "Tasks_Start": "[>>>>] 压缩任务开始执行...",
    "FH_CheckFail": "文件已更改: %s, 需要重新执行File Handler模块, 压缩跳过",
    "FH_CheckError": "检查文件夹时间戳失败: %s",
    "TarExist": "重命名目标文件夹:'%s' 存在,\n 请重命名或将其删除后点击确认",
    "ContinueDel": "已完成压缩，开始删除",
    "Stop": "压缩任务停止",
    "Zip_TimeCheck": "文件 %s 未到压缩时间 (还需 %.1f 分钟)",
    "Verify_Start": "正在验证压缩包完整性...",
    "Verify_Pass": "压缩包完整性校验通过",
    "Verify_Fail": "压缩包损坏，已拦截删除源文件操作并报警",
    "Verify_Interrupted": "压缩包校验任务被中断",
    "Verify_Digest": "压缩包校验摘要 (SHA-256): %s",
}

m_tr.register_module_translations("File_Archiver", MODULE_TRANSLATIONS)
m_tr.register_module_translations("file_archiver", MODULE_TRANSLATIONS)

_7Z_STANDARD_CODES = {
    0: "成功 (No error)",
    1: "警告 (有文件被锁定, 部分文件未压缩)",
    2: "致命错误 (Fatal error)",
    7: "命令行参数错误",
    8: "内存不足",
    255: "用户手动中止",
}

_INTERNAL_CODES = {
    -70: "合并文件夹失败",
    -71: "重命名文件夹失败",
    -72: "创建文件列表失败",
    -73: "未找到 7-Zip 可执行文件",
    -85: "压缩包完整性校验失败 (Archive verification failed)",
    -88: "目标路径冲突",
    -90: "删除源文件失败",
    -99: "任务被用户中断",
    -100: "未知意外异常",
}


def _is_truthy(val: Any, default: bool = True) -> bool:
    """安全解析布尔配置值"""
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        v = val.strip().lower()
        if v in ("true", "1", "yes", "on"):
            return True
        if v in ("false", "0", "no", "off"):
            return False
    return default


def _tr(ctx: Optional[ModuleContext], key: str, fallback: str) -> str:
    """安全翻译辅助。若 ctx.mtr(key) 未注册而返回 key 本身，回退到 MODULE_TRANSLATIONS 或 fallback"""
    if ctx is not None:
        try:
            val = ctx.mtr(key)
            if val and val != key and not val.endswith(f".{key}"):
                return val
        except Exception:
            pass
    return MODULE_TRANSLATIONS.get(key, fallback)


def _explain_exit_code(code: int) -> str:
    """把 7-Zip 返回码翻译成人类可读的描述。

    标准码 (0/1/2/7/8/255) 直接查表。
    内部错误码 (-70 ~ -100) 查内部表。
    非标准负数/巨大正数通常是 Windows SEH 异常码 (STATUS_*),
    转换成 0xHEX 格式方便查 Windows 文档。
    """
    if code is None:
        return "未知 (None)"
    if code in _7Z_STANDARD_CODES:
        return f"{_7Z_STANDARD_CODES[code]} ({code})"
    if code in _INTERNAL_CODES:
        return f"{_INTERNAL_CODES[code]} ({code})"

    # Windows 异常码通常是 0xC0000xxx, 作为 signed int 显示为巨大正数或负数
    hex_code = f"0x{code & 0xFFFFFFFF:08X}"

    _NTSTATUS_HINTS = {
        0xC0000005: "STATUS_ACCESS_VIOLATION — 访问冲突 (空指针/非法内存)",
        0xC00000FD: "STATUS_STACK_OVERFLOW — 栈溢出",
        0xC0000135: "STATUS_DLL_NOT_FOUND — 缺少依赖 DLL",
        0xC0000225: "STATUS_NOT_FOUND — 文件/路径未找到",
        0xC000033A: "STATUS_CRC_ERROR — CRC 校验失败 / 数据损坏",
        0xC0000409: "STATUS_STACK_BUFFER_OVERRUN — 栈缓冲区溢出",
        0xC0000022: "STATUS_ACCESS_DENIED — 权限被拒绝 (文件被占用?)",
        0xC0000020: "STATUS_PORT_ALREADY_SET — 端口占用",
        0x80000005: "STATUS_BUFFER_OVERFLOW — 缓冲区溢出警告",
    }
    hint = _NTSTATUS_HINTS.get(code & 0xFFFFFFFF)
    if hint:
        return f"Windows 异常 {hint} ({code}/{hex_code})"
    return f"未知返回码 ({code}/{hex_code})"


def _is_valid_7z(path: str) -> bool:
    """判断路径是否为真正可用的 7z 可执行文件。

    过滤 Windows 的「应用执行别名」(App Execution Alias)：
    位于 WindowsApps 目录下的同名文件是 0 字节的 stub，
    运行时会跳转到 Microsoft Store，并非真实的 7-Zip。
    """
    if not path or not os.path.isfile(path):
        return False
    if "WindowsApps" in path:
        return False
    try:
        if os.path.getsize(path) == 0:
            return False
    except OSError:
        return False
    return True


def _resolve_system_7z_path(custom_path: str = "") -> str:
    """查找系统安装的 7z.exe 路径。

    优先级：用户指定路径 > 常见安装目录 > 系统 PATH。
    找不到返回空字符串。
    """
    if custom_path:
        p = custom_path.strip().strip('"')
        if _is_valid_7z(p):
            return p
        return ""

    candidates = [
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
    ]
    for p in candidates:
        if _is_valid_7z(p):
            return p

    path_exe = shutil.which("7z")
    if path_exe is not None and _is_valid_7z(path_exe):
        return path_exe

    return ""


def _find_extra_conflicts(extra: str) -> list:
    """找出 extra_arguments 中与分字段设置冲突的开关参数。

    分字段设置已覆盖: -t (压缩格式), -mx (压缩等级), -mmt (压缩线程数)。
    若 extra 中再次出现这些开关, 7-Zip 会按后值覆盖前面的设置,
    造成设置失效或归档扩展名错位, 因此直接视为冲突。
    """
    conflicts = []
    for tok in extra.split():
        low = tok.lower()
        if low.startswith("-mmt") or low.startswith("-mx") or low.startswith(
                "-t"):
            conflicts.append(tok)
    return conflicts


def paraCheck(module_def: ModuleDefinition, values: dict) -> list:
    errors = []

    engine = values.get("compression_engine", "auto")
    if engine not in ("auto", "system_7z", "bundled_7z 26.04"):
        errors.append(
            ValidationError(
                key="compression_engine",
                message="压缩引擎选项无效，应为 auto / system_7z / "
                "bundled_7z 26.04",
            ))

    if engine == "system_7z":
        custom = values.get("seven_zip_path", "") or ""
        found = _resolve_system_7z_path(custom)
        if not found:
            errors.append(
                ValidationError(
                    key="seven_zip_path",
                    message="未找到 7z.exe，请安装 7-Zip 或指定正确路径，"
                    "或将压缩引擎改为 auto / bundled_7z 26.04",
                ))
    elif engine == "bundled_7z 26.04":
        if not FileArchiver._bundled_7zip_26_04_path():
            errors.append(
                ValidationError(
                    key="compression_engine",
                    message="未找到程序自带的 7-Zip 26.04，请确认资源文件完整",
                ))

    ts_fmt = values.get("name_timestamp_format")
    if ts_fmt:
        try:
            time.strftime(str(ts_fmt), time.localtime())
        except Exception:
            errors.append(
                ValidationError(
                    key="name_timestamp_format",
                    message="时间戳格式无效，请使用有效的 strftime 格式",
                ))

    time_threshold = values.get("time_threshold")
    if time_threshold is not None and time_threshold != "":
        try:
            t = int(time_threshold)
            if t < 0:
                errors.append(
                    ValidationError(
                        key="time_threshold",
                        message="文件存在时长阈值不能为负数",
                    ))
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="time_threshold",
                    message="文件存在时长阈值必须是整数",
                ))

    save_depth = values.get("save_depth")
    if save_depth is not None and save_depth != "":
        try:
            d = int(save_depth)
            if d < 0 or d > 10:
                errors.append(
                    ValidationError(
                        key="save_depth",
                        message="保存文件索引深度应在 0 ~ 10 之间",
                    ))
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="save_depth",
                    message="保存文件索引深度必须是整数",
                ))

    extra = str(values.get("extra_arguments", "") or "").strip()
    if extra:
        conflicts = _find_extra_conflicts(extra)
        if conflicts:
            errors.append(
                ValidationError(
                    key="extra_arguments",
                    message=("自定义额外参数中包含与分字段设置重复的选项: %s。"
                             "请改用对应的「压缩格式 / 压缩等级 / 压缩线程数」设置项。") %
                    ", ".join(conflicts),
                ))

    verify_archive = values.get("verify_archive")
    if verify_archive is not None and verify_archive != "":
        if not isinstance(verify_archive, bool) and str(
                verify_archive).lower() not in ("true", "false", "0", "1"):
            errors.append(
                ValidationError(
                    key="verify_archive",
                    message="压缩完整性校验选项必须是布尔值",
                ))

    return errors


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context
    zip_t = int(settings.get("time_threshold", 100))
    ctx.log(ctx.mtr('Tasks_Start'))

    # For Debug Info
    ctx.log(f"源路径: {folder.orig_path}", level='debug')
    ctx.log(f"相对路径: {folder.relative_path}", level='debug')
    ctx.log(
        f"文件夹 m_time: "
        f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(folder.m_time))}",
        level='debug')
    ctx.log(
        f"全局 time_threshold: {zip_t}s, "
        f"已等待 {time.time() - folder.m_time:.0f}s",
        level='debug')

    fo = folder
    if manager._check_interrupted():
        ctx.log("压缩任务被中断")
        return

    if (time.time() - fo.m_time) <= zip_t:
        time_left = (zip_t - (time.time() - fo.m_time)) / 60
        wait_message = f"未到压缩时间 ( {time_left:.1f} min）"
        ctx.log(ctx.mtr('Zip_TimeCheck') % (fo.orig_path, time_left))
        ctx.tick_action("wait", fo.orig_path)
        manager._flush_locker(
            ctx.mtr('Zip_TimeCheck') % (fo.orig_path, time_left))
        folder.set_module_status(MODULE.name,
                                 success=True,
                                 completion=0.0,
                                 all_done=False,
                                 skipped_due_to_time=True,
                                 error_message=wait_message)
        return

    zip_argvs = _build_zip_opts(settings)
    save_depth = int(settings.get("save_depth", 1))
    arc_dir_str = settings.get("target_directory")
    arc_directory = Path(arc_dir_str) if arc_dir_str else None
    target_path = os.path.join(
        arc_directory if arc_directory else folder.directory,
        *folder.relative_path[:save_depth])
    Archiver = FileArchiver(folder,
                            zip_argvs,
                            target_path,
                            ctx,
                            settings,
                            control=manager.control,
                            progress_reporter=manager.report_module_progress)
    Archiver.create_zip_name()
    manager._flush_locker(
        f"[>>>>] "
        f"{Archiver.path} ==> {Archiver.new_path_name_type}  ⋙  ")
    ctx.tick_action("zip", Archiver.new_path_name_type)

    result = Archiver.run()

    if result == 0:
        manager._flush_locker("✅")
        ctx.log(f"[AR]  [Done]  {Archiver.new_path_name_type}")
        ctx.tick_action("done", Archiver.new_path_name_type)
        folder.set_module_status(MODULE.name,
                                 success=True,
                                 completion=100.0,
                                 all_done=True)
    else:
        if result == -88:
            ctx.log(ctx.mtr('ArchiveManager.LogA_ConflictErr'),
                    level='warning')
        elif result == -85:
            ctx.log(
                _tr(ctx, 'Verify_Fail', "压缩包损坏，已拦截删除源文件操作并报警"),
                level='critical')
            manager._flush_locker("⚠︎校验失败")
        else:
            ctx.log(f"[AR]  [Error]  {Archiver.new_path_name_type}",
                    level='error')
            ctx.log(f"压缩错误: {result}", level='error')
            ctx.log(f"错误码解读: {_explain_exit_code(result)}", level='error')
            manager._flush_locker(f"⚠︎{result}")
        ctx.log(ctx.mtr('Stop'), level='error')
        err_msg = _tr(ctx, 'Verify_Fail', "压缩包损坏，已拦截删除源文件操作并报警") if result == -85 else f"压缩错误: {result}"
        folder.set_module_status(MODULE.name,
                                 success=False,
                                 completion=0.0,
                                 all_done=False,
                                 all_processed=True,
                                 error_message=err_msg)
    return


MODULE = ModuleDefinition(
    name="File_Archiver",
    display_name="文件压缩模块",
    description=
    "按时间阈值将源文件夹压缩为 7z/zip 归档文件，输出到指定目标目录。支持自动选择、系统 7-Zip 和自带 7-Zip 26.04。",
    settings=[
        SettingDefinition("sep_compress", "基本配置", "separator", None),
        SettingDefinition(
            "target_directory",
            "目标文件夹",
            "path",
            "",
            description="压缩归档文件的输出目录。程序会将压缩后的 .7z/.zip 文件存放到此路径下。",
            path_mode="directory"),
        SettingDefinition(
            "save_depth",
            "保存深度",
            "integer",
            1,
            description=
            "从源路径根目录开始，保留多少层目录结构到目标路径中。1 表示仅保留第一层，数值越大保留的层级越多。范围 0 ~ 10。",
            grid=(2, 1)),
        SettingDefinition(
            "time_threshold",
            "时长阈值(S)",
            "integer",
            100,
            description="源文件夹最后一次修改至今需经过的最少秒数，到达此时间后才会触发压缩。范围 >= 0。",
            grid=(2, 2)),
        SettingDefinition("sep_compress", "压缩参数", "separator", None),
        SettingDefinition(
            "compression_format",
            "压缩格式",
            "choice",
            "7z",
            choices=["7z", "zip", "tar", "gzip"],
            description=
            "7z = 高压缩率，生成 .7z 文件 (推荐); zip = 通用格式，Windows/Mac/Linux 均可直接打开; tar = 仅打包不压缩; gzip = Linux 常用压缩格式。",
            grid=(3, 1)),
        SettingDefinition(
            "compression_level",
            "压缩等级",
            "choice",
            "normal",
            choices=["store", "fastest", "fast", "normal", "maximum", "ultra"],
            description=
            "store = 仅打包不压缩 (最快但体积最大); fastest = 最快压缩速度, 压缩率最低; fast = 较快; normal = 正常 (推荐, 速度与压缩率平衡); maximum = 压缩率更高, 速度较慢; ultra = 极限压缩率, 速度最慢。",
            grid=(3, 2)),
        SettingDefinition(
            "compression_threads",
            "压缩线程",
            "integer",
            0,
            description=
            "7-Zip 压缩时使用的 CPU 线程数。0 表示让 7-Zip 自动检测 CPU 核心数; 手动填写可限制线程数量 (如 2 = 使用 2 线程)。范围 0 ~ 64。",
            grid=(3, 3)),
        SettingDefinition(
            "extra_arguments",
            "自定义参数",
            "string",
            "",
            description=
            "可选。直接传递给 7-Zip 的额外命令行参数。多个参数用空格分隔, 如: -m0=LZMA2 -mfb=128。高级用户使用, 留空则忽略。\n参考文档: https://documentation.help/7-Zip-18.0/add1.html"
        ),
        SettingDefinition(
            "verify_archive",
            "压缩完整性校验",
            "boolean",
            True,
            description=
            "压缩完成后执行 7z 测试命令 (7z t) 检验压缩包完整性。校验通过才允许删除源文件，若损坏则拦截删除并报警。",
        ),
        SettingDefinition("sep_engine", "引擎配置", "separator", None),
        SettingDefinition(
            "compression_engine",
            "压缩引擎",
            "choice",
            "auto",
            choices=["auto", "system_7z", "bundled_7z 26.04"],
            description=
            "auto = 优先查找系统安装的 7-Zip，找不到则使用程序自带的 7-Zip 26.04；system_7z = 使用系统或指定路径中的 7-Zip；bundled_7z 26.04 = 强制使用程序自带的 7-Zip 26.04。",
            grid=(3, 1)),
        SettingDefinition(
            "seven_zip_path",
            "7z.exe 路径",
            "path",
            "",
            description=
            "手动指定 7z.exe 的完整路径。仅在压缩引擎设为 system_7z 时生效，留空则自动搜索常见安装目录和系统 PATH。",
            grid=(3, 2, 2),
            path_mode="file"),
        SettingDefinition("sep_naming", "文件命名", "separator", None),
        SettingDefinition("name_separator",
                          "路径连接符",
                          "string",
                          "_",
                          description="压缩包名称中各路径层级之间的连接字符，默认使用下划线 _。",
                          grid=(2, 1)),
        SettingDefinition(
            "name_timestamp_format",
            "时间戳格式",
            "string",
            "-%y%m%d%H%M%S",
            description="压缩包文件名末尾追加的时间戳 strftime 格式，留空则不附加时间戳。"
            "连接符请直接写在格式开头，例如 -%y%m%d%H%M%S 会生成 xxx-261117143025.7z。",
            grid=(2, 2)),
    ],
    execute=execute,
    order=30,
    version="1.0",
    module_translations=MODULE_TRANSLATIONS,
)

_LEVEL_MAP = {
    "store": "0",
    "fastest": "1",
    "fast": "3",
    "normal": "5",
    "maximum": "7",
    "ultra": "9",
}


def _build_zip_opts(settings: dict) -> List[str]:
    """从分字段设置组装 7-Zip 命令行参数。"""
    fmt = str(settings.get("compression_format", "7z") or "7z")
    level_key = str(settings.get("compression_level", "normal") or "normal")
    threads = settings.get("compression_threads", 0) or 0
    extra = str(settings.get("extra_arguments", "") or "").strip()

    if fmt == "gzip":
        fmt = "gz"
    opts = [f"-t{fmt}"]

    mx_val = _LEVEL_MAP.get(level_key, "5")
    opts.append(f"-mx{mx_val}")

    if int(threads) > 0:
        opts.append(f"-mmt{int(threads)}")

    if extra:
        extra_parts = extra.split()
        opts.extend(extra_parts)

    password = str(settings.get("password", "") or "").strip()
    if password:
        opts.append(f"-p{password}")

    return opts


class FileArchiver:
    """压缩任务类"""

    def __init__(self,
                 folder: LogFolderDir,
                 zip_opts: List[str],
                 target_path: str,
                 ctx: ModuleContext,
                 settings: dict | None = None,
                 delete: bool = True,
                 control=None,
                 progress_reporter: Optional[Callable[[float], None]] = None,
                 verify_archive: Optional[bool] = None,
                 stop_event: Optional[Any] = None):
        self.settings = settings or {}
        self.zip_opts = zip_opts
        sep = str(self.settings.get("name_separator", "_") or "_")
        self.new_name = sep.join(folder.relative_path)
        self.path = folder.orig_path
        self.relative_path = folder.relative_path
        basename = os.path.basename(folder.orig_path)
        crc = self._compute_workpath_suffix(folder.orig_path)
        self._workpath_name = f"{basename}_{crc}"
        self.target_path = target_path
        self.ctx = ctx

        if "delete_source" in self.settings:
            self.delete = _is_truthy(self.settings["delete_source"])
        elif "delete" in self.settings:
            self.delete = _is_truthy(self.settings["delete"])
        else:
            self.delete = delete

        if verify_archive is not None:
            self.verify_archive = bool(verify_archive)
        else:
            self.verify_archive = _is_truthy(
                self.settings.get("verify_archive", True))

        self.interrupted = False
        self.control = control
        self.stop_event = stop_event
        self._progress_reporter = progress_reporter
        self.name_created = False
        self.new_path_name = ""
        self.new_path_name_type = ""
        self.archive_sha256: Optional[str] = None
        self.executable_path = self._find_7zip()

    # ------------------------------------------------------------------
    # 工具方法与完整性校验
    # ------------------------------------------------------------------
    def _is_stop_requested(self) -> bool:
        """检查是否收到外部中断/停止信号。"""
        if self.interrupted:
            return True
        if self.stop_event is not None:
            se = self.stop_event
            if callable(se):
                if se():
                    return True
            elif hasattr(se, "is_set"):
                if se.is_set():
                    return True
            elif bool(se):
                return True
        if self.control is not None:
            stop_req = getattr(self.control, "stop_requested", None)
            if callable(stop_req):
                return bool(stop_req())
            elif isinstance(stop_req, bool):
                return stop_req
            elif hasattr(self.control, "is_set"):
                return bool(self.control.is_set())
        return False

    def _extract_password_opt(self) -> Optional[str]:
        """提取密码参数（若有）。优先从 settings 中获取，其次从 zip_opts 提取。"""
        pwd = self.settings.get("password")
        if pwd:
            return f"-p{pwd}"
        for opt in self.zip_opts:
            if opt.startswith("-p") or opt.startswith("-P"):
                return opt
        return None

    def calculate_sha256(self,
                         file_path: str,
                         chunk_size: int = 1024 * 1024) -> Optional[str]:
        """计算指定归档文件的 SHA-256 校验和，便于审计。支持中途响应中断。"""
        if not file_path or not os.path.isfile(file_path):
            return None
        sha256 = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                while True:
                    if self._is_stop_requested():
                        return None
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    sha256.update(chunk)
            return sha256.hexdigest()
        except Exception as e:
            self.ctx.log(f"计算 SHA-256 失败: {e}", level='warning')
            return None

    def verify_archive_integrity(self, archive_path: str) -> Tuple[bool, str]:
        """执行 7z t 完整性测试命令校验压缩包。

        返回 (is_valid, message)。
        若被中断返回 (False, "interrupted")。
        若校验失败返回 (False, error_details)。
        若校验通过返回 (True, "Everything is Ok")。
        """
        if not self.executable_path or not os.path.isfile(self.executable_path):
            return False, f"未找到可用的 7-Zip 可执行文件: {self.executable_path!r}"
        if not os.path.isfile(archive_path):
            return False, f"压缩包文件不存在: {archive_path}"

        cmd = [self.executable_path, "t", "-bso1", "-bse1"]
        pwd_opt = self._extract_password_opt()
        if pwd_opt:
            cmd.append(pwd_opt)
        cmd.append(archive_path)

        display_cmd = " ".join(
            re.sub(r'^-p.+', '-p******', arg) for arg in cmd)
        self.ctx.log(f"执行完整性校验: {display_cmd}", level='debug')

        output_lines: List[str] = []
        try:
            with subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    **hidden_process_kwargs(),
            ) as proc:
                q: "queue.Queue[Optional[str]]" = queue.Queue()

                def _reader():
                    try:
                        if proc.stdout is not None:
                            for ln in proc.stdout:
                                q.put(ln)
                    except Exception:
                        pass
                    finally:
                        q.put(None)

                reader_thread = threading.Thread(target=_reader, daemon=True)
                reader_thread.start()

                while True:
                    try:
                        line = q.get(timeout=0.2)
                    except queue.Empty:
                        if self._is_stop_requested():
                            self.interrupted = True
                            self.ctx.log(
                                _tr(self.ctx, "Verify_Interrupted",
                                    "压缩包校验任务被中断"),
                                level='warning')
                            proc.terminate()
                            try:
                                proc.wait(timeout=5)
                            except subprocess.TimeoutExpired:
                                proc.kill()
                                proc.wait()
                            return False, "interrupted"
                        continue

                    if self._is_stop_requested():
                        self.interrupted = True
                        self.ctx.log(
                            _tr(self.ctx, "Verify_Interrupted",
                                "压缩包校验任务被中断"),
                            level='warning')
                        proc.terminate()
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
                        return False, "interrupted"

                    if line is None:
                        break

                    stripped = line.strip()
                    if stripped:
                        output_lines.append(stripped)

                proc.wait()
                ret = proc.returncode

        except Exception as e:
            self.ctx.log(f"执行完整性校验子进程异常: {e}", level='error')
            return False, str(e)

        if ret != 0:
            err_detail = "\n".join(output_lines[-10:]) if output_lines else f"退出码 {ret}"
            return False, f"7-Zip 测试退出码非 0 ({ret})\n{err_detail}"

        # 检查输出中是否有错误关键词
        error_keywords = [
            "crc error",
            "crc failed",
            "data error",
            "headers error",
            "can't open as archive",
            "cannot open",
            "is not archive",
            "sub items errors",
            "archives with errors",
            "unexpected end of data",
            "errors:",
        ]
        detected_errors = []
        for ln in output_lines:
            ln_lower = ln.lower()
            for kw in error_keywords:
                if kw in ln_lower:
                    detected_errors.append(ln)
                    break

        if detected_errors:
            return False, "输出中检测到错误: " + "; ".join(detected_errors[:5])

        everything_ok = any("everything is ok" in ln.lower() for ln in output_lines)
        if not everything_ok:
            return False, "7-Zip 测试未返回 'Everything is Ok' 标识"

        return True, "Everything is Ok"
    @staticmethod
    def _compute_workpath_suffix(orig_path: str) -> str:
        h = binascii.crc32(orig_path.encode()) & 0xFFFFFFFF
        return format(h, '08x')

    @staticmethod
    def _match_workpath_name(name: str) -> Optional[tuple]:
        m = re.match(r'^(.+?)_([0-9a-fA-F]{8})$', name)
        return (m.group(1), m.group(2).lower()) if m else None

    def _find_7zip(self) -> str:
        engine = self.settings.get("compression_engine", "auto")
        custom = self.settings.get("seven_zip_path", "") or ""

        bundled = self._bundled_7zip_path()

        if self.ctx.debug:
            self.ctx.log(
                f"compression_engine={engine!r}, "
                f"custom_path={custom!r}, bundled={bundled}",
                level='debug')

        if engine == "bundled_7z 26.04":
            bundled_26_04 = self._bundled_7zip_26_04_path()
            if not bundled_26_04:
                self.ctx.log("未找到程序自带的 7-Zip 26.04", level='error')
                return ""
            self.ctx.log(f"使用程序自带 7-Zip 26.04: {bundled_26_04}", level='info')
            self._log_7z_version(bundled_26_04)
            return bundled_26_04

        if engine == "system_7z":
            found = _resolve_system_7z_path(custom)
            if found:
                self.ctx.log(f"使用系统 7-Zip: {found}", level='info')
                self._log_7z_version(found)
                return found
            self.ctx.log("未找到系统 7z.exe，回退到自带 7-Zip 26.04", level='warning')
            if not bundled:
                self.ctx.log("自带 7-Zip 26.04 不可用，无法执行压缩", level='error')
            return bundled

        found = _resolve_system_7z_path(custom)
        if found:
            self.ctx.log(f"使用系统 7-Zip: {found}", level='info')
            self._log_7z_version(found)
            return found
        if not bundled:
            self.ctx.log("未找到系统 7z.exe，且自带 7-Zip 26.04 不可用", level='error')
            return ""
        self.ctx.log("未找到系统 7z.exe，使用自带 7-Zip 26.04", level='info')
        self._log_7z_version(bundled)
        return bundled

    def _log_7z_version(self, exe_path: str):
        """debug 模式下读取并输出 7-Zip 版本"""
        if not self.ctx.debug or not exe_path or not os.path.isfile(exe_path):
            return
        try:
            result = subprocess.run([exe_path],
                                    capture_output=True,
                                    text=True,
                                    timeout=5,
                                    **hidden_process_kwargs())
            first_line = ""
            for line in (result.stdout or "").splitlines():
                if line.strip():
                    first_line = line.strip()
                    break
            if first_line:
                self.ctx.log(f"7-Zip 版本: {first_line}", level='debug')
        except Exception as e:
            self.ctx.log(f"读取 7-Zip 版本失败: {e}", level='debug')

    @staticmethod
    def _bundled_7zip_path() -> str:
        """自带 7-Zip 26.04 可执行文件的绝对路径。"""
        return FileArchiver._bundled_7zip_26_04_path()

    @staticmethod
    def _bundled_7zip_26_04_path() -> str:
        """程序内置的 7-Zip 26.04 x64 可执行文件路径。"""
        try:
            candidate = get_resources_dir() / "bin" / "7-Zip" / "7z.exe"
        except Exception:
            return ""
        return str(candidate) if _is_valid_7z(str(candidate)) else ""

    @staticmethod
    def _extract_filename(path_str: str) -> str:
        """从 7zip 输出的路径中提取文件名"""
        fname = path_str.split("\\")[-1].strip()
        return fname if fname else path_str.strip()

    def create_zip_name(self):
        ts_fmt = str(
            self.settings.get("name_timestamp_format", "-%y%m%d%H%M%S")
            or "").strip()

        base_name = self.new_name
        if ts_fmt:
            try:
                ts_str = time.strftime(ts_fmt, time.localtime())
            except Exception:
                ts_str = time.strftime("-%y%m%d%H%M%S", time.localtime())
            new_name = f"{base_name}{ts_str}"
        else:
            new_name = base_name

        self.new_path_name = os.path.join(self.target_path, new_name)
        all_opts = " ".join(self.zip_opts)
        m = re.search(r'-t(\S+)', all_opts)
        self.zip_type = m.group(1) if m else "7z"
        self.new_path_name_type = f'{self.new_path_name}.{self.zip_type}'
        self.name_created = True

    # ------------------------------------------------------------------
    # 安全文件操作
    # ------------------------------------------------------------------
    def _retry_file_operation(self,
                              action: str,
                              operation: Callable[[], None],
                              max_retries: int = 5,
                              delay: int = 2) -> bool:
        if max_retries < 1:
            raise ValueError("max_retries must be at least 1")
        if delay < 0:
            raise ValueError("delay must not be negative")

        last_error: Optional[OSError] = None
        for attempt in range(max_retries):
            try:
                operation()
                return True
            except OSError as e:
                last_error = e
                if attempt < max_retries - 1:
                    self.ctx.log(
                        f"{action}尝试 {attempt + 1}/{max_retries} 失败: {e}",
                        level='warning')
                    time.sleep(delay)

        self.ctx.log(f"{action}失败（尝试 {max_retries} 次）: {last_error}",
                     level='error')
        return False

    def _safe_rename(self,
                     src: str,
                     dst: str,
                     max_retries: int = 5,
                     delay: int = 2) -> bool:

        def rename():
            if os.path.lexists(dst):
                if os.path.isdir(dst) and not os.path.islink(dst):
                    shutil.rmtree(dst)
                else:
                    os.remove(dst)
            os.rename(src, dst)

        return self._retry_file_operation(f"重命名 {src} -> {dst}", rename,
                                          max_retries, delay)

    def _safe_remove(self,
                     path: str,
                     max_retries: int = 5,
                     delay: int = 2) -> bool:

        def remove():
            if not os.path.lexists(path):
                return
            if os.path.isfile(path) or os.path.islink(path):
                os.remove(path)
            else:
                shutil.rmtree(path)

        return self._retry_file_operation(f"删除 {path}", remove, max_retries,
                                          delay)

    def _safe_replace(self,
                      src: str,
                      dst: str,
                      max_retries: int = 5,
                      delay: int = 2) -> bool:

        def replace():
            os.replace(src, dst)

        return self._retry_file_operation(f"替换 {src} -> {dst}", replace,
                                          max_retries, delay)

    def _safe_move(self,
                   src: str,
                   dst: str,
                   max_retries: int = 5,
                   delay: int = 2) -> bool:
        source_existed = os.path.lexists(src)
        is_directory = os.path.isdir(src)
        previous_attempt = False

        def move():
            nonlocal previous_attempt
            if previous_attempt and source_existed:
                if not os.path.lexists(src) and os.path.lexists(dst):
                    return
                if is_directory and os.path.isdir(src) and os.path.isdir(dst):
                    # Resume a cross-volume move that left a partial destination.
                    if not self._merge_folders(src, dst):
                        raise OSError(f"恢复目录移动失败: {src} -> {dst}")
                    if not self._safe_remove(src):
                        raise OSError(f"删除已合并目录失败: {src}")
                    return
            previous_attempt = True
            shutil.move(src, dst)

        return self._retry_file_operation(f"移动 {src} -> {dst}", move,
                                          max_retries, delay)

    _MARKER_NAME = ".del_pending.json"
    _MARKER_TOLERANCE = 5.0

    def _write_delete_marker(self, workpath: str) -> None:
        marker_path = os.path.join(workpath, self._MARKER_NAME)
        try:
            open(marker_path, 'w').close()
            mtime = os.path.getmtime(workpath)
            with open(marker_path, 'w', encoding='utf-8') as f:
                json.dump(
                    {
                        "mtime":
                        mtime,
                        "created_at":
                        time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()),
                    }, f)
            self.ctx.log(f"已创建删除标志，等待下次清理: {marker_path}", level='warning')
        except Exception as e:
            self.ctx.log(f"创建删除标志失败: {e}", level='warning')

    def _check_delete_marker(self, workpath: str) -> bool:
        marker_path = os.path.join(workpath, self._MARKER_NAME)
        if not os.path.exists(marker_path):
            return False
        try:
            with open(marker_path, 'r', encoding='utf-8') as f:
                info = json.load(f)
            recorded = info.get("mtime", 0)
            current = os.path.getmtime(workpath)
            if abs(current - recorded) <= self._MARKER_TOLERANCE:
                self.ctx.log(f"发现删除标志，无新文件进入，跳过压缩直接删除: {workpath}",
                             level='warning')
                return True
            else:
                self.ctx.log(f"发现删除标志但 workpath 有新变更，需重新压缩", level='info')
                return False
        except Exception as e:
            self.ctx.log(f"读取删除标志失败: {e}", level='warning')
            return False

    def _clear_delete_marker(self, workpath: str) -> None:
        marker_path = os.path.join(workpath, self._MARKER_NAME)
        self._safe_remove(marker_path)

    def _merge_folders(self, src: str, dst: str) -> bool:
        try:
            os.makedirs(dst, exist_ok=True)
            for entry in os.listdir(src):
                s = os.path.join(src, entry)
                d = os.path.join(dst, entry)
                if os.path.exists(d):
                    if os.path.isdir(s):
                        if not self._merge_folders(s, d):
                            return False
                    else:
                        if not self._safe_replace(s, d):
                            return False
                else:
                    if not self._safe_move(s, d):
                        return False
            return True
        except Exception as e:
            self.ctx.log(f"合并文件夹失败 {src} -> {dst}: {e}", level='error')
            return False

    # ------------------------------------------------------------------
    # 7zip 输出解析与 tick 推送
    # ------------------------------------------------------------------
    def _zip_core(self, cmd: str) -> int:
        """
        执行 7zip 命令行并逐行解析输出，通过 ctx.tick() 推送进度。

        解析逻辑参考 Modules/Sevenzip/ZipLog.txt 中的 7zip 原生输出格式。
        """
        total_files = ""
        state = -1
        progress, data = -1, []
        action, filename = "", ""
        _RE_SCAN_RESULT = re.compile(
            r'^(?!Add new data to archive:)(\d+) folders, (\d+) files, (\d+) bytes'
        )
        _RE_PROGRESS_PLUS = re.compile(r'^\s*(\d+)%\s+(\d+)\s*\+\s+(.+)$')
        _RE_PROGRESS_EQ = re.compile(r'^\s*(\d+)%\s*=\s+(.+)$')
        _RE_SCAN_LINE = re.compile(r'^\s*(\d+)M\s+Scan\s+(.+)$')
        _RE_REMOVE_LINE = re.compile(
            r'^\s*(\d+)M\s+(?:(\d+)\s+)?Removing\s+(.+)$')
        prefixes = [
            "7-Zip",  # 0
            "Scanning the drive:",  # 1
            None,  # 2  Scan tick (regex)
            None,  # 3  bare scan result (regex)
            "Creating archive:",  # 4
            "Add new data to archive:",  # 5
            None,  # 6  + / = tick (regex)
            "Files read from disk:",  # 7
            "Archive size:",  # 8
            None,  # 9  Removing tick (regex)
            "Everything is Ok",  # 10
            "WARNING:",  # 11
            "WARNINGS for files:",  # 12
            "Warnings in archives:",  # 13
            "Open archive:",  # 14
            "Updating archive:",  # 15
            "Keep old data in archive:",  # 16
        ]

        try:
            with subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    **hidden_process_kwargs(),
            ) as proc:
                _q: "queue.Queue[str | None]" = queue.Queue()

                def _reader():
                    try:
                        if proc.stdout is not None:
                            for ln in proc.stdout:
                                _q.put(ln)
                    except Exception:
                        pass
                    finally:
                        _q.put(None)

                threading.Thread(target=_reader, daemon=True).start()

                while True:
                    try:
                        line = _q.get(timeout=0.5)
                    except queue.Empty:
                        if self.control and self.control.stop_requested:
                            self.interrupted = True
                            self.ctx.log("压缩任务被中断")
                            proc.terminate()
                            try:
                                proc.wait(timeout=5)
                            except subprocess.TimeoutExpired:
                                proc.kill()
                                proc.wait()
                            return -99
                        continue

                    if self.control and self.control.stop_requested:
                        self.interrupted = True
                        self.ctx.log("压缩任务被中断")
                        proc.terminate()
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
                        return -99

                    if line is None:
                        break

                    li = line.rstrip()
                    if not li.replace(" ", ""):
                        continue

                    matched = False
                    for idx, prefix in enumerate(prefixes):
                        if prefix and li.startswith(prefix):
                            matched = True
                            state = idx
                            action = prefix
                            filename = li[len(prefix):].strip()
                            progress, data = -1, []
                            if idx == 5:
                                m = re.search(r'(\d+)\s+files', li)
                                if m:
                                    total_files = m.group(1)
                            break

                    if matched:
                        if state == 0:
                            pass
                        elif state in (1, 4, 5, 7, 8, 10, 14, 15, 16):
                            self.ctx.log(f"{action}{filename}", level='info')
                            self.ctx.status(f"{action}{filename}",
                                            color='cyan')
                        elif state in (11, 12, 13):
                            self.ctx.log(f"{action} {filename}".strip(),
                                         level='warning')
                    else:

                        # ---- 裸扫描结果行 ----
                        if _RE_SCAN_RESULT.search(li):
                            state = 3
                            action, filename = ("", li)
                            progress, data = -1, []
                            self.ctx.log(f"{action}{filename}", level='info')
                            self.ctx.status(f"{action}{filename}",
                                            color='cyan')

                        # ---- 纯 "  0%" ----
                        elif li.strip() == "0%":
                            state = 6
                            action = "+"
                            filename = ""
                            progress = 0
                            data = [
                                f"{0:0{len(total_files)}d}", f"{total_files}"
                            ]

                        # ---- + 进度: "  XX% N + path\file" ----
                        elif (pm := _RE_PROGRESS_PLUS.match(li)):
                            pct, done, fpath = pm.groups()
                            state = 6
                            action = "+"
                            progress = int(pct)
                            filename = fpath.split("\\")[-1].strip()
                            data = [
                                f"{int(done):0{len(total_files)}d}",
                                f"{total_files}"
                            ]

                        # ---- = 进度: "  XX% = path\file" ----
                        elif (em := _RE_PROGRESS_EQ.match(li)):
                            pct, fpath = em.groups()
                            state = 6
                            action = "="
                            progress = int(pct)
                            filename = fpath.split("\\")[-1].strip()
                            data = [
                                f"{'?':0{len(total_files)}d}", f"{total_files}"
                            ]

                        # ---- Scan: "  NNM Scan  path" ----
                        elif (sm := _RE_SCAN_LINE.match(li)):
                            size_mb, fpath = sm.groups()
                            state = 2
                            action = "Scan"
                            progress = -1
                            filename = fpath.split("\\")[-1].strip()
                            data = [f"{size_mb}M"]

                        # ---- Removing: "  NNM [NNN] Removing path" ----
                        elif (rm := _RE_REMOVE_LINE.match(li)):
                            size_mb, count, fpath = rm.groups()
                            state = 9
                            action = "Removing"
                            progress = -1
                            filename = fpath.split("\\")[-1].strip()
                            done = count if count else "?"
                            data = [
                                f"{int(done):0{len(total_files)}d}"
                                if done != "?" else done, total_files
                            ]

                        # ---- WARNING 段续行 ----
                        elif state in (11, 12, 13):
                            if li.strip() == "----------------":
                                state = -1
                                continue
                            self.ctx.log(li, level='warning')
                            continue

                        else:
                            continue

                    # ---- tick 动画，持续刷新 ----
                    if state in (2, 6, 9):
                        self.ctx.tick(action, filename, progress, data)
                        if progress >= 0 and self._progress_reporter:
                            self._progress_reporter(progress)

                proc.wait()
                return proc.returncode

        except Exception as e:
            self.ctx.log(f"压缩进程错误: {e}", level='error')
            return -1

    # ------------------------------------------------------------------
    # 主流程
    # ------------------------------------------------------------------

    def _dir_size(self, path: str) -> int:
        total = 0
        if not os.path.exists(path):
            return 0
        if os.path.isfile(path):
            return os.path.getsize(path)
        for root, _, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    total += os.path.getsize(fp)
                except OSError:
                    pass
        return total

    @staticmethod
    def _human_size(n: int) -> str:
        size = float(n)
        for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
            if abs(size) < 1024:
                return f"{size:.1f} {unit}" if unit != 'B' else f"{int(size)} {unit}"
            size /= 1024
        return f"{size:.1f} PiB"

    def _do_compress_and_delete(self, workpath: str) -> int:
        if not self.executable_path or not os.path.isfile(
                self.executable_path):
            self.ctx.log(
                f"未找到可用的 7-Zip 可执行文件（当前: {self.executable_path!r}），"
                f"压缩中止: {workpath}",
                level='error')
            return -73
        self.ctx.tick_action("compressing", os.path.basename(workpath))
        list_txt = os.path.join(workpath, "Files List_by Yingest.txt")
        if os.path.exists(list_txt):
            self._safe_remove(list_txt)
        zip_txt = (f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} "
                   f"{self.path} ==> {self.new_path_name_type}")
        try:
            with open(list_txt, 'w', encoding='utf-8') as f:
                items = os.listdir(workpath)
                f.write(f"Files List  _  by Yingest\n{zip_txt}\r\n"
                        f"Zipped Items:\n" + '\n'.join(items))
        except Exception as e:
            self.ctx.log(f"创建文件列表失败: {e}", level='error')
            return -72

        pwd_opt = self._extract_password_opt()
        zip_opts = list(self.zip_opts)
        if pwd_opt and not any(
                opt.startswith("-p") or opt.startswith("-P") for opt in zip_opts):
            zip_opts.append(pwd_opt)

        cmd = (f'"{self.executable_path}" a -bso1 -bsp1 -bse1 '
               f'{" ".join(zip_opts)} '
               f'"{self.new_path_name}" "{os.path.join(workpath, "*")}"')
        display_cmd = re.sub(r'-p\S+', '-p******', cmd)
        self.ctx.log(f"执行: {display_cmd}", level='debug')

        if self.ctx.debug:
            work_size = self._dir_size(workpath)
            target_dir = os.path.dirname(self.new_path_name_type)
            target_free = -1
            try:
                if os.path.isdir(target_dir):
                    usage = shutil.disk_usage(target_dir)
                    target_free = usage.free
            except Exception:
                pass
            self.ctx.log(f"源目录大小: {self._human_size(work_size)}",
                         level='debug')
            self.ctx.log(f"目标目录: {target_dir}", level='debug')
            if target_free >= 0:
                self.ctx.log(f"目标盘剩余空间: {self._human_size(target_free)}",
                             level='debug')
            display_opts = [
                re.sub(r'^-p.+', '-p******', o) for o in zip_opts
            ]
            self.ctx.log(f"压缩参数: {' '.join(display_opts)}", level='debug')

        """        t0 = time.time()
                try:
                    returncode = self._zip_core(cmd)
                except ArchiveInterruptedError:
                    self.ctx.log("压缩子任务被用户停止，清理残存文件...")
                    self._safe_remove(self.new_path_name_type)
                    raise  # Propagate to FileArchiver.run()
                elapsed = time.time() - t0""

        if self.ctx.debug:
            self.ctx.log(f"7-Zip 进程耗时: {elapsed:.1f}s, 返回码: {returncode}",
                         level='debug')

        if returncode == 0:
            self.ctx.log(f"[AR]  [Created] {self.new_path_name_type}")
            self.ctx.tick_action("packed",
                                 os.path.basename(self.new_path_name_type))

            if self.ctx.debug and os.path.isfile(self.new_path_name_type):
                arc_size = os.path.getsize(self.new_path_name_type)
                orig_size = self._dir_size(workpath)
                ratio = (arc_size / orig_size * 100) if orig_size > 0 else 0
                self.ctx.log(
                    f"压缩比: {self._human_size(orig_size)} "
                    f"→ {self._human_size(arc_size)} "
                    f"({ratio:.1f}%)",
                    level='debug')

            # ----------------------------------------------------------
            # 完整性检验与安全删除门禁 (Safety Deletion Gate)
            # ----------------------------------------------------------
            if self.verify_archive:
                self.ctx.tick_action("verifying",
                                     os.path.basename(self.new_path_name_type))
                self.ctx.log(
                    _tr(self.ctx, "Verify_Start", "正在验证压缩包完整性..."),
                    level='info')

                is_valid, verify_msg = self.verify_archive_integrity(
                    self.new_path_name_type)

                if self.interrupted or self._is_stop_requested():
                    return -99

                if not is_valid:
                    self.ctx.log(
                        _tr(self.ctx, "Verify_Fail",
                            "压缩包损坏，已拦截删除源文件操作并报警"),
                        level='critical')
                    self.ctx.log(f"完整性校验失败详情: {verify_msg}", level='error')
                    self.ctx.store_log(
                        action="VERIFY",
                        msg=f"{self.new_path_name_type} 校验失败: {verify_msg}",
                        result="FAIL",
                        level="error")
                    # 安全删除门禁拦截：校验失败绝对禁止删除源文件！
                    return -85

                self.ctx.log(
                    _tr(self.ctx, "Verify_Pass", "压缩包完整性校验通过"),
                    level='info')

                sha256_hash = self.calculate_sha256(self.new_path_name_type)
                self.archive_sha256 = sha256_hash
                if sha256_hash:
                    digest_fmt = _tr(self.ctx, "Verify_Digest",
                                     "压缩包校验摘要 (SHA-256): %s")
                    try:
                        digest_msg = (digest_fmt % sha256_hash) if "%s" in digest_fmt else f"{digest_fmt}: {sha256_hash}"
                    except Exception:
                        digest_msg = f"压缩包校验摘要 (SHA-256): {sha256_hash}"
                    self.ctx.log(digest_msg, level='info')
                    self.ctx.store_log(
                        action="VERIFY",
                        msg=f"{self.new_path_name_type} SHA256={sha256_hash}",
                        result="PASS",
                        level="info")

            if self.delete:
                self.ctx.tick_action("deleting", os.path.basename(workpath))
                self.ctx.log(f"开始删除源文件: {workpath}")
                if self._safe_remove(workpath):
                    self.ctx.log(f"[AR]  [Deleted] {workpath}")
                else:
                    self.ctx.log(f"删除源文件失败，已创建标志等待下次清理: {workpath}",
                                 level='error')
                    self._write_delete_marker(workpath)
                    returncode = -90
        else:
            self.ctx.log(f"7-Zip 返回错误码: {returncode}", level='error')
            if self.ctx.debug:
                self.ctx.log(f"错误码解读: {_explain_exit_code(returncode)}",
                             level='debug')

        return returncode

    def _evict_workpath(self, workpath: str, max_renames: int = 5) -> bool:
        if self._safe_remove(workpath):
            return True
        for i in range(2, max_renames + 2):
            candidate = f"{workpath}_{i}"
            if not os.path.exists(candidate):
                if self._safe_rename(workpath,
                                     candidate,
                                     max_retries=2,
                                     delay=1):
                    self.ctx.log(f"workpath 被占用无法删除，已改名为 {candidate}",
                                 level='warning')
                    return True
        self.ctx.log(f"workpath 无法删除也无法改名让开", level='error')
        return False

    def run(self) -> int:
        if not self.name_created:
            self.create_zip_name()

        workpath = os.path.join(os.path.dirname(self.path),
                                self._workpath_name)
        original_path = self.path
        renamed_successfully = False
        returncode = -1
        self_name = os.path.basename(self.path)

        match = self._match_workpath_name(self_name)
        if match:
            base_part, crc_suffix = match
            natural_crc = self._compute_workpath_suffix(
                os.path.join(os.path.dirname(self.path), base_part))
            is_renamed = (crc_suffix == natural_crc
                          or self._check_delete_marker(self.path))
        else:
            is_renamed = self._check_delete_marker(self.path)

        try:
            # ======================================================
            # 分支 A: 当前文件夹已经是重命名后的 workpath 状态
            # ======================================================
            if is_renamed:
                has_marker = self._check_delete_marker(self.path)
                if has_marker:
                    # 安全删除门禁：检查待删除标志对应的压缩包是否存在且完整
                    if self.verify_archive:
                        if not os.path.isfile(self.new_path_name_type):
                            self.ctx.log(
                                f"发现待删除标志但压缩包不存在: {self.new_path_name_type}，拦截删除源文件",
                                level='critical')
                            returncode = -85
                            return returncode
                        is_valid, verify_msg = self.verify_archive_integrity(
                            self.new_path_name_type)
                        if not is_valid:
                            self.ctx.log(
                                _tr(self.ctx, "Verify_Fail",
                                    "压缩包损坏，已拦截删除源文件操作并报警"),
                                level='critical')
                            returncode = -85
                            return returncode

                    self._clear_delete_marker(self.path)
                    self.ctx.tick_action(
                        "deleting",
                        os.path.basename(self.path) +
                        self.ctx.mtr("ContinueDel"))
                    if self._safe_remove(self.path):
                        self.ctx.log(f"[AR]  [Deleted] {self.path}")
                        returncode = 0
                        return returncode
                    else:
                        self._write_delete_marker(self.path)
                        self.ctx.log(f"删除失败，已重写标志等待下次: {self.path}",
                                     level='error')
                        returncode = -90
                        return returncode
                else:
                    self.ctx.log(f"当前路径已是 workpath 但无标志，重新压缩: {self.path}")
                    returncode = self._do_compress_and_delete(self.path)
                    return returncode

            # ======================================================
            # 分支 B: 正常新文件夹
            # ======================================================

            # ---- B1. workpath 不存在 → 正常流程 ----
            if not os.path.exists(workpath):
                self.ctx.tick_action("renaming", os.path.basename(workpath))
                self.ctx.log(f"重命名为 {workpath}")
                if not self._safe_rename(self.path, workpath):
                    self.ctx.log(f"重命名失败 {self.path}", level='error')
                    returncode = -71
                    return returncode
                renamed_successfully = True
                returncode = self._do_compress_and_delete(workpath)
                return returncode

            # ---- B2. workpath 存在 ----
            # ---- B2a. 有标志且时间未变 → 删 workpath（删不掉就改名让开）----
            if self._check_delete_marker(workpath):
                self._clear_delete_marker(workpath)
                self.ctx.tick_action("evicting", os.path.basename(workpath))
                if not self._evict_workpath(workpath):
                    self._write_delete_marker(workpath)
                    returncode = -90
                    return returncode

                self.ctx.tick_action("renaming", os.path.basename(workpath))
                self.ctx.log(f"重命名为 {workpath}")
                if not self._safe_rename(self.path, workpath):
                    self.ctx.log(f"重命名失败 {self.path}", level='error')
                    returncode = -71
                    return returncode
                renamed_successfully = True
                returncode = self._do_compress_and_delete(workpath)
                return returncode

            # ---- B2b. 有标志但时间变了 → 合并后一起压缩 ----
            if os.path.exists(os.path.join(workpath, self._MARKER_NAME)):
                self.ctx.log(f"workpath 有标志但时间已变，合并当前文件夹后一起压缩")
                self._clear_delete_marker(workpath)
                try:
                    self.ctx.tick_action(
                        "merging",
                        f"{os.path.basename(self.path)} → {os.path.basename(workpath)}"
                    )
                    if self._merge_folders(self.path, workpath):
                        self.ctx.tick_action("deleting",
                                             os.path.basename(self.path))
                        self._safe_remove(self.path)
                        renamed_successfully = True
                        returncode = self._do_compress_and_delete(workpath)
                        return returncode
                    else:
                        returncode = -70
                        return returncode
                except Exception as e:
                    self.ctx.log(f"合并文件夹失败: {e}", level='error')
                    returncode = -70
                    return returncode

            # ---- B2c. 无标志 → 旧压缩失败遗留，合并回当前文件夹 ----
            self.ctx.log(self.ctx.mtr('TarExist') % workpath, level='error')
            try:
                self.ctx.tick_action(
                    "merging",
                    f"{os.path.basename(workpath)} → {os.path.basename(self.path)}"
                )
                if self._merge_folders(workpath, self.path):
                    self.ctx.tick_action("delete", os.path.basename(workpath))
                    self._safe_remove(workpath)
                else:
                    returncode = -70
                    return returncode
            except Exception as e:
                self.ctx.log(f"合并已存在文件夹失败: {e}", level='error')
                returncode = -70
                return returncode

            if not os.path.exists(workpath):
                self.ctx.tick_action("renaming", os.path.basename(workpath))
                self.ctx.log(f"重命名为 {workpath}")
                if not self._safe_rename(self.path, workpath):
                    self.ctx.log(f"重命名失败 {self.path}", level='error')
                    returncode = -71
                    return returncode
                renamed_successfully = True
                returncode = self._do_compress_and_delete(workpath)
                return returncode

        except KeyboardInterrupt:
            self.interrupted = True
            self.ctx.log("压缩任务被用户中断")
            returncode = -99
            return returncode
        except Exception as e:
            self.ctx.log(f"压缩过程中出现意外错误: {e}", level='error')
            returncode = -100
            return returncode
        finally:
            if renamed_successfully:
                should_restore = (returncode != 0 or self.interrupted
                                  or (returncode == 0 and not self.delete))
                if should_restore and os.path.exists(workpath) \
                        and not os.path.exists(original_path):
                    self.ctx.log(f"恢复原始文件夹: {original_path}")
                    if self._safe_rename(workpath, original_path):
                        self.ctx.log("文件夹恢复成功")
                    else:
                        self.ctx.log(f"恢复文件夹失败: {original_path}",
                                     level='error')

            if self.interrupted:
                self.ctx.log("压缩任务被中断")
            elif returncode == 0:
                self.ctx.log("压缩任务完成")
            else:
                self.ctx.log(f"压缩任务结束, 返回码: {returncode}")

        return returncode
