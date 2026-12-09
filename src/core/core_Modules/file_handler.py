"""File_Handler 模块 — 按匹配规则处理文件/文件夹。

本模块独立自包含:
  - FileHandler 类: 文件处理核心逻辑
  - MODULE 定义: 注册到模块发现器
"""

import os
import re
import time
import shutil
import hashlib
from pathlib import Path
from pathlib import PurePosixPath
from typing import List, Tuple, Optional

from .module_api import ModuleDefinition, SettingDefinition, ValidationError
from .file_processing_base import (BASE_MODULE_TRANSLATIONS,
                                   FileProcessingBase, PermanentActionError,
                                   retry_setting_definitions,
                                   validate_retry_settings)
from .rclone_transfer import RcloneTransfer
from ..errors import ArchiveInterruptedError
from ..archive_file_traversal import LogFolderDir
from ..archive_manager import LogArchiveManager
from ..module_context import ModuleContext

MODULE_TRANSLATIONS = {
    **BASE_MODULE_TRANSLATIONS,
    "Start": "开始处理文件..",
    "Task_Interrupt": "File_Handler任务被中断",
    "Task_Disabled": "File_Handler任务 %s 已禁用",
    "Tasks_Start": "[>>>>] 已加载 %d 个文件处理任务, 处理任务开始执行...",
    "Failure_Notification_Title": "文件处理失败",
    "Failure_Subject": "文件操作",
    "File_TargetExist": "目标文件已存在: %s",
    "File_MergeFail": "合并文件夹失败: %s -> %s",
    "File_RenameErr": "重命名失败: %s",
    "File_DelStart": "删除源文件: %s",
    "File_DelErr": "删除源文件失败: %s",
    "Converter_No_Detail": "转换器未提供错误详情",
    "Rclone_Cleanup_Failed": "清理 rclone 临时配置失败",
}


def _normalized_local_path(path: str) -> str:
    return os.path.normcase(os.path.realpath(path))


def paraCheck(module_def: ModuleDefinition, values: dict) -> list:
    errors = []
    validate_retry_settings(values, errors)
    current_path = str(values.get("_current_path", "") or "").strip()

    g_threshold = values.get("time_threshold")
    if g_threshold is not None and g_threshold != "":
        try:
            t = int(g_threshold)
            if t < 0:
                errors.append(
                    ValidationError(
                        key="time_threshold",
                        message="全局时长阈值不能为负数",
                    ))
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="time_threshold",
                    message="全局时长阈值必须是整数",
                ))

    mark_depth = values.get("markDepth")
    parsed_mark_depth: Optional[int] = None
    if mark_depth is not None and mark_depth != "":
        try:
            d = int(mark_depth)
            parsed_mark_depth = d
            if d < 0 or d > 10:
                errors.append(
                    ValidationError(
                        key="markDepth",
                        message="标记文件位置深度应在 0 ~ 10 之间",
                    ))
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="markDepth",
                    message="标记文件位置深度必须是整数",
                ))

    task_lists = values.get("task_lists", [])
    if not isinstance(task_lists, list):
        return errors

    min_depth: int | None = None
    for idx, task in enumerate(task_lists):
        if not isinstance(task, dict):
            continue
        scope = f"task_lists[{idx}]"

        name = str(task.get("name", "") or "").strip()
        if name.startswith("-"):
            continue

        if not name:
            errors.append(
                ValidationError(
                    key=f"{scope}.name",
                    message="任务名称不能为空；以 '-' 开头可临时关闭该任务",
                ))

        action = str(task.get("action", "") or "").strip()
        if action not in ("copy", "cut", "delete"):
            errors.append(
                ValidationError(
                    key=f"{scope}.action",
                    message=f"操作类型无效: {action or '(空)'}，应为 copy/cut/delete",
                ))

        if action in ("copy", "cut"):
            protocol = str(task.get("targetProtocol", "本地") or "本地")
            if protocol not in ("本地", "SFTP", "FTP", "FTPS", "local", "sftp",
                                "ftp", "ftps"):
                errors.append(
                    ValidationError(
                        key=f"{scope}.targetProtocol",
                        message=f"目标协议无效: {protocol}",
                    ))
            if protocol in ("本地", "local"):
                target_dir = str(task.get("targetDir", "") or "").strip()
                if not target_dir:
                    errors.append(
                        ValidationError(
                            key=f"{scope}.targetDir",
                            message=
                            f"任务 \"{name or idx}\" 选择了 {action}，目标文件夹不能为空",
                        ))
                else:
                    p = Path(target_dir)
                    if p.exists() and not p.is_dir():
                        errors.append(
                            ValidationError(
                                key=f"{scope}.targetDir",
                                message=f"目标路径不是文件夹: {target_dir}",
                            ))
                    if current_path and _normalized_local_path(
                            target_dir) == _normalized_local_path(current_path):
                        errors.append(
                            ValidationError(
                                key=f"{scope}.targetDir",
                                message="目标路径不能与当前路径相同",
                            ))
            else:
                host = str(task.get("remoteHost", "") or "").strip()
                if not host:
                    errors.append(
                        ValidationError(
                            key=f"{scope}.remoteHost",
                            message=f"任务 \"{name or idx}\" 的远程主机不能为空",
                        ))
                port = task.get("remotePort", 0)
                try:
                    port = int(port or 0)
                    if port < 0 or port > 65535:
                        raise ValueError
                except (ValueError, TypeError):
                    errors.append(
                        ValidationError(
                            key=f"{scope}.remotePort",
                            message="远程端口必须为 0 ~ 65535 的整数，0 表示使用协议默认端口",
                        ))
                for key in ("remoteHost", "remoteUser", "remotePassword",
                            "remotePath", "remoteKnownHosts"):
                    value = str(task.get(key, "") or "")
                    if "\n" in value or "\r" in value:
                        errors.append(
                            ValidationError(
                                key=f"{scope}.{key}",
                                message="远程设置不能包含换行符",
                            ))
                if protocol in ("SFTP", "sftp"):
                    known_hosts = str(task.get("remoteKnownHosts", "")
                                      or "").strip()
                    if not known_hosts or not Path(
                            known_hosts).expanduser().is_file():
                        errors.append(
                            ValidationError(
                                key=f"{scope}.remoteKnownHosts",
                                message="SFTP 需要有效的 known_hosts 文件以校验服务器身份",
                            ))

        remaining = task.get("remaining")
        if remaining is not None and remaining != "":
            try:
                r = int(remaining)
                if r < 0:
                    errors.append(
                        ValidationError(
                            key=f"{scope}.remaining",
                            message="文件时长阈值不能为负数",
                        ))
            except (ValueError, TypeError):
                errors.append(
                    ValidationError(
                        key=f"{scope}.remaining",
                        message="文件时长阈值必须是整数",
                    ))

        matchs = task.get("matchs", [])
        if isinstance(matchs, list):
            for m_idx, pattern in enumerate(matchs):
                if not pattern:
                    continue
                try:
                    re.compile(str(pattern))
                except re.error as exc:
                    errors.append(
                        ValidationError(
                            key=f"{scope}.matchs[{m_idx}]",
                            message=f"正则表达式无效: {exc}",
                        ))
            min_depth = len(matchs) if min_depth is None else min(
                min_depth, len(matchs))

    if min_depth is not None and parsed_mark_depth is not None and \
            min_depth <= parsed_mark_depth:
        errors.append(
            ValidationError(
                key="markDepth",
                message=
                f"标记文件位置深度 {parsed_mark_depth} 应小于所有任务中最小匹配数组长度 {min_depth}",
            ))

    return errors


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context
    g_threshold = int(settings.get("time_threshold", 10))

    if manager._check_interrupted():
        ctx.log(ctx.mtr('Task_Interrupt'))
        return

    if ctx.debug:
        ctx.log(f"File_Handler 源路径: {folder.orig_path}", level='debug')
        ctx.log(f"相对路径: {folder.relative_path}", level='debug')
        ctx.log(
            f"文件夹 m_time: "
            f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(folder.m_time))}",
            level='debug')

    raw_tasks = settings.get("task_lists", [])
    mark_depth = int(settings.get("markDepth", 0))

    if ctx.debug:
        ctx.log(
            f"原始任务数: {len(raw_tasks)}, "
            f"mark_depth={mark_depth}, "
            f"全局阈值={g_threshold}s",
            level='debug')

    prepared_tasks = []
    transfer_clients = []
    for task in raw_tasks:
        name = task.get('name', '') if isinstance(task, dict) else ''
        if name.startswith('-'):
            ctx.log(ctx.mtr('Task_Disabled') % name[1:])
            continue
        l_threshold = task.get('remaining', 0)
        threshold = l_threshold if l_threshold > 0 else g_threshold
        protocol = str(task.get("targetProtocol", "本地") or "本地")
        transfer = None
        if task.get("action") in ("copy", "cut") and protocol not in ("本地",
                                                                      "local"):
            transfer = RcloneTransfer(
                protocol=protocol,
                host=str(task.get("remoteHost", "") or "").strip(),
                port=task.get("remotePort", 0),
                user=str(task.get("remoteUser", "") or ""),
                password=str(task.get("remotePassword", "") or ""),
                known_hosts_file=str(task.get("remoteKnownHosts", "") or ""),
            )
            transfer_clients.append(transfer)
        options = {
            "protocol": protocol,
            "host": str(task.get("remoteHost", "") or "").strip(),
            "port": task.get("remotePort", 0),
            "user": str(task.get("remoteUser", "") or ""),
            "password": str(task.get("remotePassword", "") or ""),
            "known_hosts_file": str(task.get("remoteKnownHosts", "") or ""),
            "remotePath": str(task.get("remotePath", "") or ""),
            "verify": bool(task.get("verify", True)),
            "transfer": transfer,
        }
        prepared_tasks.append([
            name,
            task.get('action', ''),
            threshold,
            task.get('matchs', []),
            task.get('targetDir', ''),
            options,
        ])
        if ctx.debug:
            ctx.log(
                f"加载任务 name={name!r}, "
                f"action={task.get('action', '')}, "
                f"threshold={threshold}s, "
                f"matchs={task.get('matchs', [])}, "
                f"targetProtocol={protocol}, "
                f"targetDir={task.get('targetDir', '')}",
                level='debug')

    if not prepared_tasks:
        ctx.log(ctx.mtr('No_Tasks_Configured'))
        return

    try:
        ctx.log(ctx.mtr('Tasks_Start') % len(prepared_tasks))
        handler = FileHandler(
            folder.orig_path,
            folder.relative_path,
            ctx,
            progress_reporter=manager.report_module_progress,
            retry_count=settings.get("retry_count", 3),
            retry_delay=settings.get("retry_delay", 0.1),
            force_mark_success=settings.get("force_mark_success", False),
            delete_on_failure=settings.get("delete_on_failure", False),
            windows_notification=settings.get("windows_notification", False),
            control=manager.control)
        ccd, skd, all_ok = handler.run(prepared_tasks, mark_depth)
    except ArchiveInterruptedError:
        ctx.log(ctx.mtr('Task_Interrupt'))
        all_ok = False
        ccd, skd = handler.ccd, handler.skd
    finally:
        for transfer in transfer_clients:
            try:
                transfer.close()
            except OSError as exc:
                ctx.log(f"清理 rclone 临时配置失败: {exc}", level="warning")

    cc_count, sk_count = ccd, skd

    if cc_count > 0 or sk_count > 0:
        ctx.log(ctx.mtr('Done') % (cc_count, folder.orig_path))

    if sk_count > 0:
        ctx.log(ctx.mtr('Skip') % sk_count, level='warning')
    if sk_count > 0 or not all_ok:
        ctx.log(ctx.mtr('NotAllDone'), level='warning')
    else:
        ctx.log(ctx.mtr('AllDone') if cc_count > 0 else ctx.mtr('Zero'))

    total = cc_count + sk_count
    completion = (cc_count / total * 100.0) if total > 0 else 100.0
    folder.set_module_status(
        MODULE.name,
        success=all_ok,
        completion=completion,
        all_done=(sk_count == 0 and all_ok),
        all_processed=handler.all_processed,
        skipped_due_to_time=(handler.time_skip_count > 0),
        error_message=handler.error_summary(),
    )


MODULE = ModuleDefinition(
    name="File_Handler",
    display_name="文件处理模块",
    description="按匹配规则处理文件或文件夹，支持并行复制、本地/FTP/FTPS/SFTP 目标、删除与剪切。",
    settings=[
        SettingDefinition(
            "time_threshold",
            "全局时阈(S)",
            "integer",
            10,
            description=
            "文件最后一次修改至今需经过的最少秒数，作为所有任务的默认时长阈值。仅当任务自身的文件时长阈值为 0 时生效。",
            grid=(2, 1)),
        SettingDefinition(
            "markDepth",
            "标记位深",
            "integer",
            0,
            description="标记文件存放的目录层级。0 表示放在源目录根路径，1 表示放在第一级子目录内。范围 0 ~ 10。",
            grid=(2, 2)),
        SettingDefinition(
            "task_lists",
            "任务配置列表",
            "list",
            default=[],
            item_label="任务",
            add_label="+ 添加 处理任务",
            description="定义文件处理规则列表，每个任务可按正则匹配文件并执行复制/删除/剪切操作。",
            schema=[
                SettingDefinition(
                    "name",
                    "任务名称",
                    "string",
                    "",
                    description="任务名称，用于标记文件追踪执行进度。以 '-' 开头可禁用该任务，不会被加载执行。"),
                SettingDefinition(
                    "action",
                    "执行操作",
                    "choice",
                    "copy",
                    choices=["copy", "delete", "cut"],
                    description=
                    "对匹配文件执行的操作类型。copy = 复制到目标目录，delete = 直接删除文件，cut = 剪切（复制后删除源文件）。"
                ),
                SettingDefinition(
                    "remaining",
                    "文件时长阈值(S)",
                    "integer",
                    0,
                    description=
                    "文件最后一次修改至今需经过的最少秒数。0 表示使用全局 time_threshold 的值。设为正数则以此任务自己的阈值为准。"
                ),
                SettingDefinition(
                    "matchs",
                    "正则匹配数组",
                    "list",
                    default=[],
                    description=
                    "按目录层级渐进的正则表达式列表。每一层对应源目录下的一级子目录。留空则匹配该层所有文件/文件夹。"),
                SettingDefinition(
                    "targetProtocol",
                    "目标协议",
                    "choice",
                    "本地",
                    choices=["本地", "SFTP", "FTP", "FTPS"],
                    description="选择目标位置类型。FTP 使用明文连接；敏感网络建议选择 SFTP 或 FTPS。",
                ),
                SettingDefinition(
                    "targetDir",
                    "目标目录路径",
                    "path",
                    "",
                    description="复制或剪切操作的本地目标文件夹路径。仅当目标协议为本地时使用。",
                    path_mode="directory",
                    visible_when=("targetProtocol", "本地")),
                SettingDefinition("remoteHost",
                                  "远程主机",
                                  "string",
                                  "",
                                  description="SFTP/FTP/FTPS 服务器地址或 IP。",
                                  visible_when=("targetProtocol",
                                                ["SFTP", "FTP", "FTPS"])),
                SettingDefinition(
                    "remotePort",
                    "远程端口",
                    "integer",
                    0,
                    description="0 表示使用协议默认端口（SFTP 22，FTP/FTPS 21）。",
                    visible_when=("targetProtocol", ["SFTP", "FTP", "FTPS"])),
                SettingDefinition("remoteUser",
                                  "远程用户名",
                                  "string",
                                  "",
                                  visible_when=("targetProtocol",
                                                ["SFTP", "FTP", "FTPS"])),
                SettingDefinition("remotePassword",
                                  "远程密码",
                                  "password",
                                  "",
                                  description="密码会保存在当前任务配置文件中。",
                                  visible_when=("targetProtocol",
                                                ["SFTP", "FTP", "FTPS"])),
                SettingDefinition(
                    "remoteKnownHosts",
                    "SSH known_hosts 文件",
                    "path",
                    str(Path.home() / ".ssh" /
                        "known_hosts") if (Path.home() / ".ssh" /
                                           "known_hosts").is_file() else "",
                    description="SFTP 必填：使用已验证服务器密钥的 OpenSSH known_hosts 文件。",
                    path_mode="file",
                    visible_when=("targetProtocol", "SFTP")),
                SettingDefinition("remotePath",
                                  "远程目标路径",
                                  "string",
                                  "",
                                  description="留空表示远程根目录；路径分隔符使用 /。",
                                  visible_when=("targetProtocol",
                                                ["SFTP", "FTP", "FTPS"])),
                SettingDefinition(
                    "verify",
                    "启用哈希校验",
                    "boolean",
                    True,
                    description="启用后使用 rclone 支持的哈希校验；是否可校验取决于目标服务端能力，校验会增加耗时。",
                    visible_when=("action", ["copy", "cut"])),
            ]),
        *retry_setting_definitions(),
    ],
    execute=execute,
    order=10,
    version="1.0",
    module_translations=MODULE_TRANSLATIONS,
)

# ======================================================================
# FileHandler — 核心类
# ======================================================================


class FileHandler(FileProcessingBase):
    """文件处理器；共享遍历与状态逻辑由 FileProcessingBase 提供。"""
    MARK_PREFIX = 'FileHandlerTasks'

    @staticmethod
    def _safe_remove_file(path: str):
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
    MARK_PATTERN = re.compile(rf'{MARK_PREFIX}(?:\[(.*?)\])?(?:_(\d+))?\.mark')
    PARALLEL_ACTIONS = {"copy", "cut"}

    def _failure_action_label(self, task: Tuple) -> str:
        return str(task[1])

    @staticmethod
    def _history_key(kind: str, file_name: str) -> str:
        action = kind
        return f"{action}|{file_name}"

    # ------------------------------------------------------------------
    # 文件支持
    # ------------------------------------------------------------------

    def _copy_with_cancellation(self, src: str, dst: str, chunk_size=4 * 1024 * 1024):
        """Copies a file in chunks, checking for cancellation at each chunk."""
        if self.control and self.control.stop_requested:
            raise ArchiveInterruptedError("复制操作启动前被中断")
        try:
            with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
                while True:
                    if self.control and self.control.stop_requested:
                        raise ArchiveInterruptedError("复制大文件时被用户中断")
                    chunk = fsrc.read(chunk_size)
                    if not chunk:
                        break
                    fdst.write(chunk)
        except ArchiveInterruptedError:
            self._safe_remove_file(dst)
            raise
        except Exception:
            self._safe_remove_file(dst)
            raise

    def _verify_local_copy(self, source: str, destination: str) -> bool:
        if os.path.isfile(source):
            return (os.path.isfile(destination) and self._file_hash(source)
                    == self._file_hash(destination))

        source_files = {}
        destination_files = {}
        for root, dirs, files in os.walk(source, followlinks=False):
            if self.control and self.control.stop_requested:
                raise ArchiveInterruptedError("校验目录哈希时被用户中断")
            dirs[:] = [
                name for name in dirs
                if self._is_safe_source_path(os.path.join(root, name))
            ]
            for name in files:
                source_path = os.path.join(root, name)
                if self._is_safe_source_path(source_path):
                    source_files[os.path.relpath(
                        source_path, source)] = (self._file_hash(source_path))
        for root, _dirs, files in os.walk(destination, followlinks=False):
            for name in files:
                destination_path = os.path.join(root, name)
                if self._is_symlink_or_junction(destination_path):
                    continue
                relative = os.path.relpath(destination_path, destination)
                destination_files[relative] = self._file_hash(destination_path)
        return all(
            destination_files.get(name) == digest
            for name, digest in source_files.items())

    @staticmethod
    def _task_options(task: Tuple) -> dict:
        return task[5] if len(task) > 5 and isinstance(task[5], dict) else {}

    def _build_target_path(self, task: Tuple, re_ph: List[str],
                           file_name: str) -> str:
        options = self._task_options(task)
        protocol = str(options.get("protocol", "本地")).lower()
        if protocol in ("本地", "local"):
            return os.path.join(task[4], *self.relative, *re_ph, file_name)

        root = str(options.get("remotePath", "") or "").replace("\\", "/")
        target = PurePosixPath(root)
        for part in (*self.relative, *re_ph, file_name):
            target /= part
        result = target.as_posix()
        if root.startswith("/") and not result.startswith("/"):
            result = "/" + result
        return "" if result == "." else result

    def _ignore_links(self, directory: str, names: List[str]) -> List[str]:
        ignored = []
        for name in names:
            path = os.path.join(directory, name)
            if not self._is_safe_source_path(path):
                self._log_skipped_link(path)
                ignored.append(name)
        return ignored

    # ------------------------------------------------------------------
    # 单个文件动作
    # ------------------------------------------------------------------

    def _perform_action(self, path: str, task: Tuple,
                        relative_parts: List[str], file_name: str):
        action = task[1]
        if action in ("copy", "cut"):
            options = self._task_options(task)
            target_path = self._build_target_path(task, relative_parts,
                                                  file_name)
            protocol = str(options.get("protocol", "本地")).lower()
            verify = bool(options.get("verify", True))
            is_directory = os.path.isdir(path)
            if protocol in ("本地", "local"):
                target_dir = str(task[4] or "")
                if target_dir and (
                        _normalized_local_path(target_dir)
                        == _normalized_local_path(self.path)
                        or _normalized_local_path(path)
                        == _normalized_local_path(target_path)):
                    raise PermanentActionError(
                        "目标路径不能与当前路径相同")
                if not is_directory:
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    self._copy_with_cancellation(path, target_path)
                else:
                    shutil.copytree(path,
                                    target_path,
                                    dirs_exist_ok=True,
                                    ignore=self._ignore_links)
                if verify and not self._verify_local_copy(path, target_path):
                    raise OSError(self.ctx.mtr("Hash_Check_Failed"))
            else:
                transfer = options.get("transfer")
                if transfer is None:
                    transfer = RcloneTransfer(
                        protocol=options.get("protocol", ""),
                        host=options.get("host", ""),
                        port=options.get("port", 0),
                        user=options.get("user", ""),
                        password=options.get("password", ""),
                        known_hosts_file=options.get("known_hosts_file", ""),
                    )

                def _on_rclone_progress(pct: float, detail: str):
                    self.ctx.tick(action="COPY",
                                  filename=os.path.basename(path),
                                  progress=pct,
                                  data=[detail])
                    if self._progress_reporter:
                        self._progress_reporter(pct)

                try:
                    transfer.copy(path,
                                  target_path,
                                  is_directory,
                                  verify,
                                  progress_callback=_on_rclone_progress)
                finally:
                    if options.get("transfer") is None:
                        transfer.close()

            if action == "cut":
                if is_directory:
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                self._record_log(action="[CUT]",
                                 msg=f"{path} -> {target_path}")
            else:
                self._record_log(action="COPY", msg=f"{path} -> {target_path}")
            return

        if action == "delete":
            if os.path.isfile(path):
                os.remove(path)
            else:
                shutil.rmtree(path)
            self._record_log(action="[DELETE]", msg=path)
            return

        raise PermanentActionError(
            f"{self.ctx.mtr('Invalid_Action')}: {action}")
