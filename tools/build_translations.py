# tools/build_translations.py
"""生成 .qm 翻译文件的构建脚本"""
"""使用说明

翻译系统完整工作流程总结
你可以把 build_translations.py 理解为一个 三步流水线：

第一步：lupdate —— 扫描源码，更新 ts 模板
bash

lupdate src/**/*.py -ts app_zh.ts app_en.ts -no-obsolete
遍历 src/ 下所有 .py 文件里的 self.tr("...") 调用
在 .ts 文件里 新增 从未出现过的字符串（状态为 unfinished）
删除 已不存在于源码中的旧条目（因为加了 -no-obsolete）
⚠️ 注意：它不会删除旧的"过时"条目，只是把 tr() 调用的位置更新了
第二步：fill_ts —— 用字典填充翻译
脚本里内置了 EN_TRANSLATIONS 字典（key=中文原文, value=英文翻译），遍历 ts 文件把每个 <source> 匹配上的翻译文本填进去。

第三步：lrelease —— 编译成 .qm
bash

lrelease app_en.ts -qm en_us.qm
只编译 <translation> 有实际文本的条目
type="unfinished" 的条目会被完全忽略，运行时遇到这些条目会直接显示中文原文
你的问题原因
旧代码字符串	新代码字符串
"任务: %1 | 活动: %2"	"任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4"
这是完全不同的两个字符串。旧 key 在字典里有，新 key 没有 → ts 里新条目保持 unfinished → lrelease 忽略 → 英文下显示中文。

以后改代码加新 tr() 的正确姿势
改好代码里的 self.tr("新的中文")
在 build_translations.py 的 EN_TRANSLATIONS 字典里加上对应的英文翻译："新的中文": "New English text"
运行 python build_translations.py
看输出里的 Unmatched 列表确认没有漏掉（如果有，继续补字典）

"""
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer,
                              encoding='utf-8',
                              errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer,
                              encoding='utf-8',
                              errors='replace')

import xml.etree.ElementTree as ET
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LOCALES = BASE / "src" / "resources" / "locales"

LUPDATE = str(BASE / ".venv" / "Lib" / "site-packages" / "PySide6" /
              "lupdate.exe")
LRELEASE = str(BASE / ".venv" / "Lib" / "site-packages" / "PySide6" /
               "lrelease.exe")

EN_TRANSLATIONS = {
    "导出任务":
    "Export Task",
    "导出分组":
    "Export Group",
    "新建分组":
    "New Group",
    "导入配置...":
    "Import Config...",
    "导出任务配置":
    "Export Task Configuration",
    "导出分组配置":
    "Export Group Configuration",
    "导入任务配置":
    "Import Task Configuration",
    "JSON 配置文件 (*.json);;所有文件 (*.*)":
    "JSON Config Files (*.json);;All Files (*.*)",
    "导出成功":
    "Export Successful",
    "导出失败":
    "Export Failed",
    "导入成功":
    "Import Successful",
    "导入失败":
    "Import Failed",
    "导入完成（包含警告）":
    "Import Completed (with warnings)",
    "任务配置已成功导出至：\n%1":
    "Task configuration successfully exported to:\n%1",
    "无法导出任务配置至指定路径。":
    "Failed to export task configuration to the specified path.",
    "分组配置及组内任务已成功导出至：\n%1":
    "Group configuration and tasks successfully exported to:\n%1",
    "无法导出分组配置至指定路径。":
    "Failed to export group configuration to the specified path.",
    "未能导入任何任务配置。":
    "No task configurations were imported.",
    "成功导入 %1 个任务。":
    "Successfully imported %1 tasks.",
    "已重命名冲突任务：%1":
    "Renamed conflicting tasks: %1",
    "已覆盖同名任务：%1":
    "Overwritten existing tasks: %1",
    "已跳过同名任务：%1":
    "Skipped duplicate tasks: %1",
    "部分错误：\n%1":
    "Partial errors:\n%1",
    "⚠️ 路径警告（源目录在当前主机不存在，请稍后检查配置）：\n%1":
    "⚠️ Path warning (source directory does not exist on current host, please check configuration later):\n%1",
    "任务导入冲突":
    "Task Import Conflict",
    "检测到同名任务冲突":
    "Conflicting Task Names Detected",
    "导入的配置文件中存在与现有任务同名的配置。请选择冲突解决策略：":
    "The imported configuration contains tasks with the same names as existing tasks. Please choose a conflict resolution policy:",
    "冲突任务列表 (%1 项)：":
    "Conflicting Tasks (%1 items):",
    "跳过同名":
    "Skip Duplicates",
    "忽略同名任务，仅导入其他不重名的任务":
    "Ignore duplicate tasks and only import non-conflicting tasks",
    "覆盖现有":
    "Overwrite Existing",
    "使用导入的配置覆盖同名任务（空闲任务生效，运行中任务将阻止覆盖）":
    "Overwrite existing tasks with imported configurations (applies to idle tasks only; running tasks will block overwrite)",
    "重命名创建副本":
    "Rename and Create Copy",
    "自动为导入任务重命名（如：任务名 (1)），保留现有任务":
    "Automatically rename imported tasks (e.g., Task Name (1)), keeping existing tasks intact",
    "扫描数量上限:":
    "Scan count limit:",
    "扫描黑名单:":
    "Scan blacklist",
    "名称与黑名单完全匹配的文件夹将跳过扫描，其下级目录也不会扫描。多个名称用英文逗号分隔，如 .git, cache, temp。":
    "Folders whose names exactly match an entry in the blacklist are skipped, including all subfolders. Separate names with commas, e.g. .git, cache, temp.",
    "(超过上限时提前结束扫描)":
    "(Stop scanning when the limit is exceeded)",
    "扫描时排除空文件夹":
    "Exclude empty folders while scanning",
    "启用后，扫描时跳过不包含任何文件或子文件夹的目录。":
    "When enabled, folders with no files or subfolders are skipped during scanning.",
    "请保存当前任务后继续":
    "Please save the current task first",
    "就绪":
    "Ready",
    "任务 '%1' 已创建":
    "Task '%1' created",
    "等待中":
    "Pending",
    "运行中":
    "Running",
    "已完成":
    "Completed",
    "未知原因":
    "Unknown reason",
    "执行失败：%1":
    "Execution failed: %1",
    "前置不满足！":
    "Prerequisite not met!",
    "此次跳过：%1":
    "Skipped this time: %1",
    "前置失败跳过：%1":
    "Skipped because a prerequisite failed: %1",
    "前置失败跳过":
    "Skipped because a prerequisite failed",
    "执行被中止":
    "Execution aborted",
    "中止后跳过：%1":
    "Skipped after interruption: %1",
    "中止后跳过":
    "Skipped after interruption",
    "，耗时%1min%2s":
    ", took %1 min %2 s",
    "，耗时%1s":
    ", took %1 s",
    "失败":
    "Failed",
    "任务 '%1': %2":
    "Task '%1': %2",
    "确认退出":
    "Confirm Exit",
    "退出":
    "Exit",
    "立即应用":
    "Apply now",
    "下次启动":
    "Next startup",
    "强制停止":
    "Force stop",
    "移除模块":
    "Remove module",
    "保留模块":
    "Keep module",
    "永久移除":
    "Remove permanently",
    "继续安装":
    "Continue installation",
    "卸载":
    "Uninstall",
    "覆盖":
    "Overwrite",
    "确定要退出 %1 吗？":
    "Are you sure you want to exit %1?",
    "还有 %1 个任务正在运行，\n关闭窗口不会停止这些任务。\n\n确定要退出吗？":
    "%1 task(s) are still running.\nClosing the window will not stop them.\n\nAre you sure you want to exit?",
    "任务 '%1' 配置无效或无法启动":
    "Task '%1' is misconfigured or cannot start",
    "确认停止":
    "Confirm Stop",
    "停止确认":
    "Stop Confirmation",
    "任务 '%1' 正在运行且已开启循环模式。\n请选择停止操作：":
    "Task '%1' is running and loop mode is enabled.\nPlease choose a stop action:",
    "停止任务":
    "Stop Task",
    "终止循环":
    "End Loop",
    "停止任务并终止循环":
    "Stop Task & End Loop",
    "立即停止任务":
    "Stop Task Immediately",
    "任务当前无法停止":
    "Task cannot be stopped right now",
    "保存设置":
    "Save Settings",
    "主题设置":
    "Theme Settings",
    "主题模式:":
    "Theme mode:",
    "主题颜色:":
    "Theme color:",
    "跟随系统":
    "Follow System",
    "浅色 (Light)":
    "Light",
    "深色 (Dark)":
    "Dark",
    "无":
    "None",
    "绛红":
    "Garnet",
    "珊瑚":
    "Coral",
    "琥珀":
    "Amber",
    "苔绿":
    "Moss",
    "青岚":
    "Ying",
    "选择强调色；选择“无”时使用标准浅色或深色配色。":
    "Choose an accent color, or use the standard light/dark palette with None.",
    "主题模式与强调色可独立选择，支持五种强调色。":
    "Choose a theme mode and accent color independently, with five accent colors available.",
    "语言设置":
    "Language Settings",
    "界面语言:":
    "Interface language:",
    "中文 (zh_cn)":
    "中文 (zh_cn)",
    "English (en_us)":
    "English (en_us)",
    "全局定时设置":
    "Global Schedule Settings",
    "提示":
    "Hint",
    "成功":
    "Success",
    "设置已保存":
    "Settings saved",
    "错误":
    "Error",
    "保存失败: %1":
    "Failed to save: %1",
    "机器模板:":
    "Machine template:",
    "保存模板":
    "Save Template",
    "当前机器名称 (将显示在 info 界面)":
    "Current machine name (shown on info page)",
    "使用全局设置":
    "Use global settings",
    "(秒)":
    "(sec)",
    "高级设置:":
    "Advanced:",
    "调试模式":
    "Debug mode",
    "启用详细的调试日志":
    "Enable detailed debug logging",
    "不限制":
    "Unlimited",
    "源文件夹路径 *:":
    "Source folder path *:",
    "选择需要处理的源文件夹":
    "Select the source folder to process",
    "浏览...":
    "Browse...",
    "文件索引深度:":
    "File index depth:",
    "(递归扫描子目录的最大层数)":
    "(Max depth for recursive subdirectory scan)",
    "以下为当前已注册的处理模块，每个模块可独立启用并配置。":
    "Registered process modules below. Each can be enabled and configured independently.",
    "启用模块":
    "Enable module",
    "清理空文件夹":
    "Clean up empty folders",
    "完成所有任务后清理空的文件夹":
    "Clean empty folders after all tasks complete",
    "清理空文件夹设置":
    "Empty folder cleanup settings",
    "清理深度:":
    "Cleanup depth:",
    "清理黑名单":
    "Cleanup blacklist",
    "多个名称用逗号分隔, 如 .git, cache, temp":
    "Comma-separated, e.g. .git, cache, temp",
    "保存日志到文件":
    "Save logs to file",
    "勾选后任务日志将保存到指定路径":
    "Task logs will be saved to the specified path",
    "日志保存设置":
    "Log save settings",
    "保存路径:":
    "Save path:",
    "留空使用默认路径 (全局log路径\\任务名\\)":
    "Leave empty for default path (global log dir\\task name\\)",
    "✅ 任务 '%1' 设置已保存":
    "✅ Task '%1' settings saved",
    "源文件夹路径不能为空":
    "Source folder path cannot be empty",
    "源文件夹路径无效: %1":
    "Invalid source folder path: %1",
    "源文件夹不能是程序所在目录":
    "The source folder cannot be the program directory",
    "清理深度必须小于或等于文件索引深度":
    "Cleanup depth must be <= file index depth",
    "日志保存路径无效: %1":
    "Invalid log save path: %1",
    "发现以下问题:\n\n":
    "The following issues were found:\n\n",
    "验证失败":
    "Validation failed",
    "源文件夹":
    "Source folder",
    "清理深度":
    "Cleanup depth",
    "日志保存路径":
    "Log save path",
    "选择目录":
    "Select Directory",
    "模板不存在":
    "Template not found",
    "未找到机器模板：%1":
    "Machine template not found: %1",
    "确认载入":
    "Confirm Load",
    "载入模板「%1」将覆盖当前设置，是否继续？":
    "Loading template '%1' will overwrite current settings. Continue?",
    "%1 / %2: 版本不匹配（模板 v%3，当前 v%4）":
    "%1 / %2: version mismatch (template v%3, current v%4)",
    "%1 / %2: enabled 应为 bool，实际 %3":
    "%1 / %2: enabled should be bool, got %3",
    "%1 / %2.%3: 应为 %4，实际 %5":
    "%1 / %2.%3: expected %4, got %5",
    "%1: 模板中存在但当前系统未注册该模块，已跳过":
    "%1: in template but not registered, skipped",
    "模板载入完成，以下模块已被跳过：\n\n":
    "Template loaded. The following modules were skipped:\n\n",
    "\n\n建议配置完成后覆盖保存该模板，使其与当前模块版本同步。":
    "\n\nConsider overwriting the template after configuration to keep it in sync with current module versions.",
    "模板部分跳过":
    "Template Partially Skipped",
    "✅ 任务 '%1' 已载入机器模板%2":
    "✅ Task '%1' machine template loaded%2",
    "（部分跳过）":
    " (partially skipped)",
    "请填写机器名称后再保存模板":
    "Please fill in machine name before saving template",
    "无法保存":
    "Cannot Save",
    "机器名称不能为空":
    "Machine name cannot be empty",
    "模板已存在":
    "Template Exists",
    "模板「%1」已存在，是否覆盖？":
    "Template '%1' already exists. Overwrite?",
    "✅ 机器模板「%1」已保存":
    "✅ Machine template '%1' saved",
    "机器模板保存已取消":
    "Machine template save cancelled",
    "机器模板保存失败":
    "Failed to save machine template",
    "通用: 配置名称、模式、循环时间及高级设置":
    "General: name, mode, schedule, advanced settings",
    "开始: 配置源文件夹及索引深度":
    "Start: source folder and index depth",
    "处理: 配置各个处理模块的详细参数":
    "Process: detailed params for each module",
    "%1: 配置模块参数":
    "%1: configure module params",
    "结束: 配置清理空文件夹及日志保存":
    "End: empty folder cleanup and log saving",
    "💡 %1":
    "💡 %1",
    "总览":
    "Overview",
    "帮助":
    "Help",
    "主题":
    "Theme",
    "语言":
    "Language",
    "定时":
    "Schedule",
    "模块总览":
    "Module Overview",
    "新建任务%1":
    "New Task %1",
    "新建任务":
    "New Task",
    "任务名称已存在":
    "Task name already exists",
    "新建名称重复：%1":
    "Duplicate name: %1",
    "无法删除":
    "Cannot Delete",
    "任务 '%1' 正在运行，请先停止任务后再删除。":
    "Task '%1' is running. Stop it first before deleting.",
    "确定要删除任务 '%1' 吗？":
    "Are you sure you want to delete task '%1'?",
    "新建":
    "New",
    "删除":
    "Delete",
    "停止":
    "Stop",
    "详细信息:":
    "Details:",
    "确定":
    "OK",
    "取消":
    "Cancel",
    "是":
    "Yes",
    "否":
    "No",
    "警告":
    "Warning",
    "询问":
    "Question",
    "主页":
    "Home",
    "任务":
    "Tasks",
    "模块":
    "Modules",
    "设置":
    "Settings",
    "确认删除":
    "Confirm Delete",
    "任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4":
    "Tasks: %1 | Active: %2 -- Pending: %3 | Running: %4",
    "状态: 就绪":
    "Status: Ready",
    "耗时: 00:00:00":
    "Duration: 00:00:00",
    "状态: %1":
    "Status: %1",
    "耗时: --:--:--":
    "Duration: --:--:--",
    "耗时: %1":
    "Duration: %1",
    "清空":
    "Clear",
    "清空文件列表":
    "Clear File List",
    "保存日志":
    "Save Log",
    "行数: %1":
    "Lines: %1",
    "文本文件 (*.txt);;所有文件 (*.*)":
    "Text Files (*.txt);;All Files (*.*)",
    "日志已保存到: %1":
    "Log saved to: %1",
    "全部":
    "All",
    "筛选:":
    "Filter:",
    "总计: 0 | 已完成: 0 | 失败: 0 | 跳过: 0":
    "Total: 0 | Done: 0 | Failed: 0 | Skipped: 0",
    "序号":
    "#",
    "文件夹名":
    "Folder Name",
    "修改时间":
    "Modified",
    "总计: %1 | 已完成: %2 | 失败: %3 | 跳过: %4":
    "Total: %1 | Done: %2 | Failed: %3 | Skipped: %4",
    "已加载模块":
    "Loaded Modules",
    "默认设置":
    "Default Settings",
    "最小化":
    "Minimize",
    "最大化":
    "Maximize",
    "关闭":
    "Close",
    "还原":
    "Restore",
    "任务继续执行":
    "Task resumed",
    "任务启动中...":
    "Task starting...",
    "任务 [%1] 开始执行":
    "Task [%1] started",
    "任务完成":
    "Task completed",
    "任务 [%1] 执行完成":
    "Task [%1] completed",
    "任务执行失败: %1":
    "Task failed: %1",
    "任务 '%1' 已开启循环模式":
    "Task '%1' loop mode enabled",
    " %1":
    " %1",
    "任务 '%1' 无法启动循环":
    "Task '%1' cannot start loop",
    "单次任务 '%1' 已开始":
    "One-time task '%1' started",
    "暂停请求已发出":
    "Pause request issued",
    "当前无法暂停":
    "Cannot pause right now",
    "任务已继续执行":
    "Task resumed",
    "当前无法继续":
    "Cannot resume right now",
    "已取消暂停, 任务继续运行":
    "Pause cancelled, task continues",
    "当前无法取消暂停":
    "Cannot cancel pause right now",
    "循环任务 '%1' 已停止":
    "Loop task '%1' stopped",
    "确定要强制停止任务 '%1' 吗？\n当前模块将被立即中止。":
    "Force stop task '%1'?\nCurrent module will be aborted immediately.",
    "正在停止任务...":
    "Stopping task...",
    "全局定时时间 (秒):":
    "Global schedule (seconds):",
    "任务管理":
    "Task Management",
    "已完成任务保留上限:":
    "Completed task retention limit:",
    "完成记录保留数量:":
    "Completed record limit:",
    "超过此上限时自动清理最早完成的任务配置。0 表示不限制。":
    "Automatically remove the oldest completed task configurations when this limit is exceeded. 0 means unlimited.",
    "每个任务的完成记录页面最多保留的行数，范围 0 ~ 200；超过后删除最旧记录。0 表示不保存完成记录。":
    "Maximum rows kept on each task's completed-records page (0–200). Oldest records are removed when the limit is exceeded; 0 disables history.",
    "0 = 不保存":
    "0 = disabled",
    "0 = 不限制":
    "0 = unlimited",
    "运行日志最大行数:":
    "Max log lines:",
    "循环运行中":
    "Running in loop",
    "循环运行":
    "Loop",
    "停止循环":
    "Stop Loop",
    "任务 '%1' 将在本次运行完成后自动进入循环模式":
    "Task '%1' will enter loop mode after current run finishes",
    "已取消任务 '%1' 的循环模式，本次运行完成后停止":
    "Loop mode cancelled for task '%1', will stop after current run",
    "任务 '%1' 无法停止循环":
    "Failed to stop loop for task '%1'",
    "单次运行":
    "Once",
    "暂停":
    "Pause",
    "继续":
    "Resume",
    "进行中":
    "In progress",
    " (+)":
    " (+)",
    " (-)":
    " (-)",
    "本次不执行":
    "Skip this run",
    "已请求暂停, 当前模块完成后生效":
    "Pause requested, effective after current module finishes",
    "已取消暂停, 继续运行":
    "Pause cancelled, continuing",
    "当前模块完成, 任务暂停":
    "Current module done, task paused",
    "任务被强制中止":
    "Task forcefully aborted",
    "任务被用户强制中止":
    "Task forcefully aborted by user",
    "默认组":
    "Default Group",
    "开始循环":
    "Start Loop",
    "移动到组":
    "Move to Group",
    "创建副本":
    "Duplicate",
    "重命名任务":
    "Rename Task",
    "任务名称:":
    "Task name:",
    "重命名失败":
    "Rename failed",
    "任务名称 '%1' 已存在":
    "Task name '%1' already exists",
    "重命名组":
    "Rename Group",
    "组名:":
    "Group name:",
    "新建组":
    "New Group",
    "新组":
    "New Group",
    "删除组":
    "Delete Group",
    "确定要删除组 '%1' 吗？组内任务将移至默认组。":
    "Delete group '%1'? Tasks inside will be moved to the default group.",
    "上移一组":
    "Move Group Up",
    "下移一组":
    "Move Group Down",
    "名称:":
    "Name:",
    "循环时间:":
    "Loop interval:",
    '暂无任务\n\n请点击侧边栏顶部的"＋"按钮添加任务':
    "No tasks yet.\n\nClick the \"+\" button at the top of the sidebar to add a task",
    "操作文档":
    "Documentation",
    "模块默认配置":
    "Module Default Config",
    "测试模块 (Template)":
    "Test Module (Template)",
    "图片压缩模块":
    "Image Compression Module",
    "通用设置":
    "General Settings",
    "推送间隔(S)":
    "Tick Interval (s)",
    "强制结果":
    "Force Result",
    "阶段设置":
    "Phase Settings",
    "P1检测时长(S)":
    "P1 Detection Duration (s)",
    "P2扫描条目上限":
    "P2 Scan Item Limit",
    "P3处理时长(S)":
    "P3 Processing Duration (s)",
    "模拟错误数量":
    "Simulated Error Count",
    "全局时阈(S)":
    "Global Time Threshold (s)",
    "标记位置深度":
    "Marker Depth",
    "任务配置列表":
    "Task Configuration List",
    "任务名称":
    "Task Name",
    "目标格式":
    "Output Format",
    "文件时长阈值(S)":
    "File Age Threshold (s)",
    "正则匹配数组":
    "Regular Expression Patterns",
    "以下为已加载模块的默认配置，新建任务时会自动加载这些值。修改后点击保存生效。":
    "Default configurations for loaded modules below. These values are auto-loaded when creating new tasks. Click Save to apply changes.",
    "保存默认配置":
    "Save Default Config",
    "暂无已加载模块，请先在「编辑模块」页添加。":
    "No modules loaded yet. Please add modules on the \"Edit Modules\" page first.",
    "已保存 %1 个模块的默认配置。":
    "Saved default config for %1 module(s).",
    "保存模块设置":
    "Save Module Settings",
    "安装模块":
    "Install Module",
    "卸载模块":
    "Uninstall Module",
    "已安装模块":
    "Installed Modules",
    "模块信息":
    "Module Info",
    "已加载模块（执行顺序）":
    "Loaded Modules (execution order)",
    "请选择已安装模块或已加载模块查看详情":
    "Select a module from either list to view its details",
    "名称: %1":
    "Name: %1",
    "显示名: %1":
    "Display name: %1",
    "版本: v%1":
    "Version: v%1",
    "作者: %1":
    "Author: %1",
    "★ 用户安装模块":
    "★ User-installed module",
    "安装时间: %1":
    "Installed: %1",
    "模块设置未变更。":
    "Module settings unchanged.",
    "存在正在运行或倒计时中的任务，请先停止所有任务后再保存模块设置。":
    "There are running or countdown tasks. Please stop all tasks before saving module settings.",
    "确认移除模块":
    "Confirm Remove Module",
    "以下模块将被移除：\n  %1\n\n此操作将使得所有任务移除该模块的配置，重新加载也无法恢复。\n是否继续？":
    "The following modules will be removed:\n  %1\n\nThis will remove the module config from all tasks and cannot be undone even by reloading.\nContinue?",
    "再次确认":
    "Please Confirm Again",
    "移除后该模块的配置将永久丢失。\n确定要继续吗？":
    "The module config will be permanently lost after removal.\nAre you sure you want to continue?",
    "模块设置已保存，新的配置将在下次打开任务设置时生效。":
    "Module settings saved. The new config will take effect the next time you open task settings.",
    "选择模块安装包":
    "Select Module Package",
    "信任插件代码":
    "Trust Plugin Code",
    "该模块包包含可执行代码。安装验证时会在本进程中执行，之后运行模块时也会以当前用户权限运行，可访问本机文件、网络和应用数据。\n\n请仅安装来自可信来源的模块。是否继续？":
    "This module package contains executable code. It runs in this process during installation checks and later with your current-user permissions, with access to local files, the network, and app data.\n\nInstall modules only from sources you trust. Continue?",
    "模块包包含可执行代码，会在应用进程内运行并拥有当前用户权限。应用不提供沙箱隔离，请仅安装来自可信来源的模块。":
    "Module packages contain executable code and run in the application process with your current-user permissions. The app does not sandbox plugins. Install modules only from sources you trust.",
    "安装成功":
    "Installation successful",
    "安装失败":
    "Installation failed",
    "模块包包含可执行代码；安装前请确认其来源可信。":
    "This package contains executable code. Confirm that its source is trustworthy before installing.",
    "安装文件不存在。":
    "Installation file does not exist.",
    "仅支持 .ygtpkg 格式的安装包。":
    "Only .ygtpkg packages are supported.",
    "模块安装目录无效。":
    "Invalid module installation directory.",
    "模块注册表路径无效。":
    "Invalid module registry path.",
    "临时安装路径无效。":
    "Invalid temporary installation path.",
    "安装包文件已损坏或无效。":
    "The package file is corrupted or invalid.",
    "安装包中的 manifest 路径无效。":
    "Invalid manifest path in package.",
    "安装包缺少 manifest.json。":
    "The package is missing manifest.json.",
    "manifest.json 无效。":
    "manifest.json is invalid.",
    "manifest.json 必须包含有效的 module 对象。":
    "manifest.json must contain a valid module object.",
    "manifest.json 中的 module.name 无效。":
    "manifest.json contains an invalid module.name.",
    "manifest.json 中的 entry_dir 无效。":
    "manifest.json contains an invalid entry_dir.",
    "manifest.json 中的 entry_dir 必须与 module.name 一致。":
    "manifest.json entry_dir must match module.name.",
    "安装包中未找到有效的模块源码。":
    "The package does not contain valid module source.",
    "模块缺少 __init__.py 或 main.py。":
    "The module is missing __init__.py or main.py.",
    "模块安装目标路径无效。":
    "Invalid module installation target path.",
    "模块备份路径无效。":
    "Invalid module backup path.",
    "无法加载模块入口。":
    "Unable to load module entry point.",
    "模块必须定义有效的 MODULE，且其名称必须与 manifest.module.name 一致。":
    "The module must define a valid MODULE whose name matches manifest.module.name.",
    "安装失败: %1":
    "Installation failed: %1",
    "不安全的压缩包路径: %1":
    "Unsafe archive path: %1",
    "压缩包包含符号链接: %1":
    "Archive contains a symbolic link: %1",
    "压缩包路径超出目标目录: %1":
    "Archive path escapes the destination: %1",
    "依赖安装目录无效: %1":
    "Invalid dependency installation directory: %1",
    "wheel 路径无效: %1":
    "Invalid wheel path: %1",
    "wheel 安装路径无效: %1":
    "Invalid wheel installation path: %1",
    "模块导入失败: %1":
    "Module import failed: %1",
    "模块 %1 安装成功。":
    "Module %1 installed successfully.",
    "模块 %1 安装成功。已安装依赖：%2 个，跳过：%3 个。":
    "Module %1 installed successfully. Dependencies installed: %2; skipped: %3.",
    "安装成功。":
    "Installation successful.",
    "内置模块无法卸载。":
    "Built-in modules cannot be uninstalled.",
    "该模块当前已加载，请先移除以卸载。":
    "This module is currently loaded. Please remove it from the loaded list first.",
    "确认卸载":
    "Confirm Uninstall",
    "确定要卸载模块「%1」吗？此操作不可恢复。":
    "Uninstall module \"%1\"? This action cannot be undone.",
    "模块已卸载。":
    "Module uninstalled.",
    "卸载失败。":
    "Uninstall failed.",
    "以下显示当前已启用的模块，编辑/管理请切换到「编辑模块」页。":
    "Enabled modules are shown below. Switch to the \"Edit Modules\" page to manage them.",
    "管理模块的启用状态与执行顺序，也可安装或卸载自定义模块。":
    "Manage enabled modules and their execution order, and install or uninstall custom modules.",
    "暂无可显示的模块，请在「编辑模块」页添加。":
    "No modules to display. Please add modules on the \"Edit Modules\" page.",
    "设置: %1":
    "Settings: %1",
    "信息":
    "Info",
    "任务总览":
    "Task Overview",
    "总任务数":
    "Total Tasks",
    "倒计时中":
    "Countdown",
    "就绪 / 空闲":
    "Ready / Idle",
    "活跃任务":
    "Active Tasks",
    "暂无任务，请点击左侧「任务」按钮创建":
    "No tasks yet. Click the \"Tasks\" button on the left to create one.",
    "所有任务均处于空闲状态":
    "All tasks are idle",
    "将鼠标悬停在设置项上方以获取提示":
    "Hover over settings for hints",
    "选择界面主题样式。跟随系统会自动读取 Windows 当前的浅色/深色设置。":
    "Select the interface theme. Follow System reads the current Windows light/dark setting automatically.",
    "启动设置":
    "Startup Settings",
    "打开软件时进入:":
    "Open at startup:",
    "决定软件启动时默认打开哪个页面。选择「上次打开的页面」会自动记住并恢复上一次关闭前停留的页面。":
    "Decides which page opens by default at startup. \"Last opened page\" automatically remembers and restores the page you were on before closing.",
    "上次打开的页面":
    "Last opened page",
    "主页 - 总览":
    "Home - Overview",
    "主页 - 统计":
    "Home - Statistics",
    "信息 - 关于":
    "Info - About",
    "信息 - 帮助":
    "Info - Help",
    "任务界面":
    "Tasks page",
    "模组界面":
    "Modules page",
    "设置界面":
    "Settings page",
    "关闭按钮最小化到系统托盘":
    "Minimize to system tray on close",
    "勾选后点击窗口关闭按钮只会隐藏界面，软件继续在托盘后台运行。托盘右键菜单可随时打开主窗口或完全退出。":
    "When enabled, clicking the window close button only hides the window; the app continues running in the tray. Right-click the tray icon to open the main window or fully exit.",
    "打开软件后最小化到系统托盘":
    "Minimize to system tray on startup",
    "勾选后启动软件时主窗口不会显示，直接最小化到系统托盘后台运行。托盘右键菜单或双击托盘图标可随时打开主窗口。":
    "When enabled, the main window will not appear on startup; the app minimizes directly to the system tray. Right-click or double-click the tray icon to open the main window.",
    "打开软件后自动打开悬浮窗口":
    "Open floating window automatically on startup",
    "勾选后启动软件时自动显示悬浮窗口（系统仪表盘），无需手动点击标题栏的悬浮窗按钮。":
    "When enabled, the floating window (system dashboard) opens automatically on startup without needing to click the floating window button on the title bar.",
    "选择界面语言后，点击保存设置以应用。":
    "Choose an interface language, then click Save Settings to apply it.",
    "运行日志超过最大行数时自动删除最早的内容，防止日志文件无限增长。范围 50 ~ 50000 行。":
    "Automatically deletes the oldest entries when the log exceeds max lines to prevent unbounded growth. Range: 50 ~ 50000 lines.",
    "此时间作为全局默认值，每个任务可在自身设置中勾选\"使用全局设置\"来引用此处的时间。范围 60 ~ 86400 秒。":
    "This is the global default. Each task can check \"Use global settings\" in its own settings to reference this value. Range: 60 ~ 86400 seconds.",
    "统计":
    "Statistics",
    "启动页":
    "Startup Page",
    "编辑模块":
    "Edit Modules",
    "关于":
    "About",
    "以下任务正在运行，确定要强制停止吗？\n\n%1":
    "The following tasks are running. Force stop them?\n\n%1",
    "Log Compression & Cleanup Utility":
    "Log Compression & Cleanup Utility",
    "模块统计":
    "Module Statistics",
    "重置":
    "Reset",
    "删除记录":
    "Delete Records",
    "统计模块每次运行的成功/失败/跳过等数量。卸载模块后记录不会消失，可删除历史记录。已安装模块仅允许重置，未安装模块可删除记录。":
    "Tracks per-run success/fail/skip counts for each module. Records persist after uninstall and can be deleted. Installed modules can only be reset; uninstalled modules can be deleted.",
    "暂无统计数据":
    "No statistics yet",
    "将 %1 的统计数据清零":
    "Reset all statistics for %1",
    "模块未安装，无法重置。请使用「删除记录」移除。":
    "Module not installed, cannot reset. Use \"Delete Records\" to remove.",
    "删除 %1 的统计记录":
    "Delete all statistics for %1",
    "模块正在使用中，无法删除记录。请先卸载模块。":
    "Module is in use, cannot delete records. Please uninstall the module first.",
    "打开 %1":
    "Open %1",
    "退出程序":
    "Exit Program",
    "还有 %1 个任务正在运行。\n\n确定要退出 %2 吗？\n退出后所有运行中的任务都将停止。":
    "%1 task(s) are still running.\n\nExit %2?\nAll running tasks will be stopped.",
    "共 %1 个任务":
    "%1 task(s) total",
    "无任务":
    "No tasks",
    "组批量运行":
    "Run Group",
    "开始":
    "Start",
    "立即执行":
    "Run Now",
    "启动中...":
    "Starting...",
    "取消暂停":
    "Cancel Pause",
    "停止中...":
    "Stopping...",
    "再次运行":
    "Run Again",
    "重试":
    "Retry",
    "倒计时: %1":
    "Countdown: %1",
    "将鼠标悬停在设置项或按钮上方以获取提示":
    "Hover over settings or buttons for hints",
    "选择要载入的机器模板。模板包含源路径、索引深度、模块配置等预设值，一键套用。":
    "Select a machine template to load. Templates contain presets for source path, index depth, module configs, etc.",
    "载入":
    "Load",
    "从机器模板中载入所有设置（源路径、索引深度、模块配置等）到当前任务。":
    "Load all settings (source path, index depth, module configs, etc.) from the machine template into the current task.",
    "将当前任务的所有设置保存为机器模板，方便下次一键复用。":
    "Save all current task settings as a machine template for one-click reuse next time.",
    "点击列表项可快速跳转到对应的设置分组。":
    "Click a list item to jump to the corresponding settings group.",
    "保存":
    "Save",
    "保存当前任务的所有设置。保存成功后任务将按照新配置运行。":
    "Save all current task settings. The task will run with the new config after saving.",
    "当前机器的名称。该名称会显示在 info 界面和日志中，便于在多机器部署时区分来源。":
    "Name of the current machine. Shown on the info page and in logs to distinguish sources in multi-machine deployments.",
    "两次循环运行之间的间隔时间（单位: 秒）。范围 60 ~ 86400 秒。勾选「使用全局设置」可引用全局设置页的值。":
    "Interval between loop runs (in seconds). Range: 60 ~ 86400 seconds. Check \"Use global settings\" to reference the global settings page value.",
    "勾选后将使用全局设置页中配置的循环时间，本任务自己的循环时间设置将被忽略。":
    "When enabled, the loop interval configured on the global settings page will be used, ignoring this task's own loop interval setting.",
    "调试模式可输出更详细的运行日志，方便排查问题。":
    "Debug mode outputs more detailed run logs for troubleshooting.",
    "启用后会输出更详细的运行日志，包含每个步骤的耗时、判断条件等信息。":
    "When enabled, more detailed logs will be output, including timing info and condition checks for each step.",
    "任务需要处理的根文件夹路径。程序会从该路径开始递归扫描子目录，所有发现的文件和子文件夹将作为模块的输入。":
    "Root folder path for the task to process. The program recursively scans subdirectories from this path. All found files and subfolders are used as module input.",
    "打开文件夹选择对话框，快速定位源文件夹路径。":
    "Opens a folder selection dialog to quickly locate the source folder path.",
    "递归扫描子目录的最大层数。1 表示只扫描源文件夹本身，2 表示包括一级子文件夹，以此类推。范围 1 ~ 10。":
    "Maximum depth for recursive subdirectory scanning. 1 = scan only the source folder itself, 2 = include first-level subfolders, and so on. Range: 1 ~ 10.",
    "勾选后该模块将在任务运行时执行。取消勾选则跳过此模块。":
    "When checked, this module will execute during task runs. Uncheck to skip this module.",
    "若 %1 执行报错或中止则跳过本模块；因文件未达到时间阈值而正常跳过不视为失败":
    "Skip this module if %1 errors or is aborted; files skipped because they have not met the time threshold do not count as a failure",
    "要求 %1 中所有符合匹配条件且达到时间阈值的文件均已尝试处理；处理结果不影响此条件":
    "Require every matching file in %1 that meets the time threshold to be attempted; the result does not affect this condition",
    "若 %1 执行结束后文件夹有新增或变更则跳过本模块":
    "Skip this module if the folder has new or changed files after %1 finishes",
    "继续下一个模块":
    "Continue to next module",
    "跳过该文件剩余模块":
    "Skip remaining modules for this file",
    "当前模块执行失败时的处理策略。":
    "Strategy to use when the current module fails.",
    "所有模块执行完毕后，自动清理扫描过程中产生的空文件夹。常用于文件归档后清理遗留空目录。":
    "After all modules finish, automatically clean empty folders produced during scanning. Often used to clean up empty directories left after archiving.",
    "清理空文件夹时向上递归的最大层数。必须小于或等于文件索引深度。范围 1 ~ 10。":
    "Maximum upward recursion depth for empty folder cleanup. Must be less than or equal to the file index depth. Range: 1 ~ 10.",
    "包含在黑名单中的文件夹将跳过清理。多个名称用英文逗号分隔，如 .git, cache, temp。":
    "Folders in the blacklist will be skipped during cleanup. Multiple names separated by commas, e.g. .git, cache, temp.",
    "勾选后每次运行的完整日志将保存到文件，方便事后排查问题。日志文件名会自动带时间戳。":
    "When checked, the full run log will be saved to a file for later troubleshooting. The log filename automatically includes a timestamp.",
    "日志文件的保存目录。留空则自动使用全局日志路径下的「任务名」子目录。":
    "Directory where log files are saved. Leave empty to automatically use the \"task name\" subfolder under the global log path.",
    "打开文件夹选择对话框，自定义日志保存位置。":
    "Opens a folder selection dialog to customize the log save location.",
    "文件列表":
    "File List",
    "完成记录":
    "Completed Records",
    "刷新":
    "Refresh",
    "上一页":
    "Previous",
    "下一页":
    "Next",
    "批次":
    "Batch",
    "文件夹名":
    "Folder Name",
    "开始时间":
    "Start Time",
    "结束时间":
    "End Time",
    "模块执行总结":
    "Module Summary",
    "暂无完成记录":
    "No completed records",
    "批次总结":
    "Batch Summary",
    "%1 / %2 页":
    "%1 / %2 pages",
    "%1-%2/%3":
    "%1-%2/%3",
    "完成记录加载失败: %1":
    "Failed to load completed records: %1",
    "完成记录保存失败: %1":
    "Failed to save completed records: %1",
    "本批次：文件夹 %1 个；模块完成 %2，失败 %3，跳过 %4，中止 %5，待执行 %6。":
    "This batch: %1 folders; modules completed %2, failed %3, skipped %4, aborted %5, waiting %6.",
    "运行日志":
    "Run Log",
    "任务设置":
    "Task Settings",
    "版本 %1  |  作者: %2":
    "Version %1  |  Author: %2",
    "未检测到硬盘":
    "No hard drive detected",
    "剩余":
    "Remaining",
    "选择性能面板中硬盘指标的显示方式":
    "Choose how disk metrics are displayed in the performance panel",
    "容量":
    "Capacity",
    "读写速度":
    "Read/write speed",
    "运行占用":
    "Disk busy time",
    "容量=存储空间占用率, 速度=读写MB/s, 占用=磁盘忙碌时间%":
    "Capacity = storage usage, speed = read/write MB/s, busy = disk active time (%)",
    "硬盘容量":
    "Disk capacity",
    "硬盘容量监测":
    "Disk Capacity Monitor",
    "任务状态总览":
    "Task Status Overview",
    "系统实时性能":
    "System Real-time Performance",
    "局域数据共享":
    "LAN Data Sharing",
    "悬浮窗设置":
    "Floating Window Settings",
    "侧边栏显示 GIF Logo":
    "Show GIF logo in sidebar",
    "勾选后主窗口侧边栏右下角将显示 Yingest 品牌 GIF Logo。悬浮窗口的 Logo 始终显示。":
    "When enabled, the Yingest brand GIF logo will appear at the bottom-right of the main window sidebar. The floating window logo is always shown.",
    "同时运行的任务数量:":
    "Max concurrent tasks:",
    "允许同时并行执行的任务数。超过此数量时新启动的任务将进入队列等待前序任务完成后自动执行。默认 1（单任务串行）。":
    "Number of tasks allowed to run in parallel. New tasks beyond this limit will enter a queue and run automatically after previous ones finish. Default: 1 (serial execution).",
    "信息共享":
    "Information Sharing",
    "数据共享":
    "Data Sharing",
    "启用数据共享（发送本机数据）":
    "Enable sharing (send this computer's data)",
    "共享端口:":
    "Sharing port:",
    "本机名称:":
    "Device name:",
    "留空使用电脑名称":
    "Leave blank to use the computer name",
    "任务状态分享:":
    "Share task status:",
    "不共享":
    "Do not share",
    "共享的硬盘:":
    "Shared disk:",
    "同𐓏硬盘容量":
    "Same as 𐓏 Disk Capacity",
    "共享口令:":
    "Shared password:",
    "所有电脑必须设置相同口令（至少 12 个字符）":
    "Use the same password on all computers (at least 12 characters)",
    "端口和口令必须与其他电脑一致；数据加密传输。口令明文保存在本机设置文件中，请勿分享该文件。设置保存后立即生效；关闭发送后仍保持接收。":
    "Use the same port and password on all computers. Data is encrypted in transit. The password is stored in plaintext in this computer's settings file; do not share that file. Changes apply immediately; receiving continues when sending is disabled.",
    "共享口令至少需要 12 个字符。":
    "The shared password must contain at least 12 characters.",
    "共享口令长度不能超过 1024 个字符。":
    "The shared password cannot exceed 1024 characters.",
    "六、局域网数据共享":
    "6. LAN Data Sharing",
    "启用后，本机每秒通过局域网发送 CPU、内存和所选硬盘数据。关闭发送时仍会继续接收其他电脑的数据。":
    "When enabled, this computer broadcasts CPU, memory, and selected disk data to the LAN every second. Receiving from other computers continues when sending is off.",
    "📋 开启步骤":
    "📋 Setup",
    "在悬浮窗「设置」页的「数据共享」中，为所有设备设置相同端口和至少 12 个字符的共享口令。":
    "In the floating window's Settings page under Data Sharing, set the same port and a shared password of at least 12 characters on every computer.",
    "启用数据共享后，本机数据会发送给使用相同口令的设备；可在悬浮窗的「信息共享」页面查看。":
    "When sharing is enabled, this computer sends telemetry to devices using the same password. View it on the floating window's Information Sharing page.",
    "设置保存后立即生效。请确认系统防火墙允许该端口的 UDP 广播与接收。":
    "Settings apply immediately. Ensure the system firewall permits UDP broadcasts and reception on this port.",
    "设置文件格式无效。":
    "The settings file format is invalid.",
    "⚠️ 注意事项":
    "⚠️ Note",
    "共享口令用于加密和认证，明文保存在本机设置文件中，请勿分享该文件。":
    "The shared password authenticates and encrypts the data. It is stored in plaintext in this computer's settings file; do not share that file.",
    "接收监听已启动，端口 %1":
    "Listening for shared data on port %1",
    "监听端口 %1 已启动；请设置共享口令以接收数据":
    "Listening on port %1; set a shared password to receive data",
    "共享端口必须在 1024 到 65535 之间。":
    "The sharing port must be between 1024 and 65535.",
    "共享设置无效：%1":
    "Invalid sharing settings: %1",
    "无法监听共享端口 %1：%2":
    "Could not listen on sharing port %1: %2",
    "正在接收，端口 %1":
    "Receiving on port %1",
    "共享网络连接中断":
    "The sharing network connection was interrupted",
    "CPU":
    "CPU",
    "内存":
    "Memory",
    "无共享数据":
    "No shared data",
    "%1 已用 / %2 总容量":
    "%1 used / %2 total",
    "性能":
    "Performance",
    "硬盘":
    "Disks",
    "性能监控":
    "Performance Monitor",
    "硬盘(多选)":
    "Disks (multi-select)",
    "网卡(多选)":
    "Network adapters (multi-select)",
    "显示哪些硬盘":
    "Which disks to show",
    "任务面板":
    "Task Panel",
    "完成/终止任务保留时间":
    "Retention time for completed/terminated tasks",
    " 秒":
    " sec",
    "迷你模式":
    "Mini Mode",
    "离开时透明度":
    "Opacity when inactive",
    "20% = 最低可见, 100% = 完全可见 (默认)":
    "20% = barely visible, 100% = fully visible (default)",
    "无 IP":
    "No IP",
    "默认：系统盘":
    "Default: system drive",
    "✓ %d 个路径有效":
    "✓ %d path(s) valid",
    "✗ 所有路径不存在":
    "✗ All paths do not exist",
    "⚠ %d/%d 路径有效":
    "⚠ %d/%d path(s) valid",
    "打开主窗口":
    "Open Main Window",
    "置顶":
    "Always on Top",
    "主窗口已打开":
    "Main window opened",
    "取消置顶":
    "Cancel Always on Top",
    "迷你模式: 锁定置顶":
    "Mini Mode: Always on Top locked",
    "退出迷你模式":
    "Exit Mini Mode",
    "请先退出迷你模式":
    "Please exit Mini Mode first",
    "打开悬浮窗":
    "Open Floating Window",
    "队列中等待...":
    "Waiting in queue...",
    "队列等待中":
    "Queued",
    "待执行":
    "Pending",
    "已结束":
    "Ended",
    "暂无激活中的任务":
    "No active tasks",
    "置顶窗口":
    "Always on Top Window",
    "关闭悬浮窗":
    "Close Floating Window",
    "模块安装包 (*.ygtpkg);;所有文件 (*)":
    "Module Install Package (*.ygtpkg);;All Files (*)",
    "请先完成当前任务设置":
    "Please finish the current task setup first",
    "全部匹配文件已处理":
    "All matching files processed",
    "前置模块无错误":
    "No errors in prerequisite module",
    "处理后无文件变动":
    "No folder changes afterward",
    "前置条件可分别要求前置模块无错误、所有匹配且达到时间阈值的文件均已尝试处理（处理结果不影响此条件），或检查模块结束后文件夹是否有新增或变更。多个条件同时勾选时必须全部满足。":
    "Prerequisites can require the preceding module to finish without errors, every matching file that meets its time threshold to be attempted (regardless of outcome), or the folder to remain unchanged after the module finishes. All selected conditions must be met.",
    "💡 关于模块前置条件":
    "💡 About module prerequisites",
    "启用 Debug 模式 (记录用户操作到日志)":
    "Enable Debug mode (log user operations to file)",
    "开启后，程序将自动记录你的关键操作到日志文件，例如：主题/语言切换、任务创建/删除/编辑、手动触发任务、定时自动触发、设置变更等。\n\n用于排查问题时追踪软件行为。保存设置后立即生效，无需重启。":
    "When enabled, the app will automatically log your key operations to file, e.g.: theme/language switch, task create/delete/edit, manual trigger, scheduled auto-trigger, setting changes, etc.\n\nUsed to track app behavior for troubleshooting. Takes effect immediately after saving, no restart needed.",
    "💡 开启后立即生效，关闭后也立即停止记录。日志保存到程序 Logs 目录下的主日志文件中，标记为 [OP] 前缀。":
    "💡 Takes effect immediately on enable, stops recording immediately on disable. Logs are saved to the main log file in the app's Logs directory, marked with [OP] prefix.",
    "应用主题":
    "Apply Theme",
    "主题切换可能耗时较长，是否立即生效？\n\n• 立即使用 — 应用新主题（可能卡顿几秒）\n• 下次开启生效 — 下次启动时自动应用":
    "Theme switching may take a while. Apply now?\n\n• Apply Now — Apply the new theme (may freeze for a few seconds)\n• Apply on Next Launch — Auto-apply on next startup",
    "设置已保存\n主题将在下次启动时生效":
    "Settings saved\nTheme will apply on next startup",
    "警告: 合作式停止超时 (%1s), 线程仍未退出. 状态已强制标记, 线程将在后台被清理.":
    "Warning: Cooperative stop timed out (%1s). Thread still alive. Status forcefully marked; thread will be cleaned up in background.",
    "通用":
    "General",
    "处理":
    "Process",
    "运行时限(秒):":
    "Runtime limit (s):",
    "限制每次运行的最长时间（秒），到达上限后安全退出。0 表示不限制。":
    "Max duration per run in seconds. Safe exit when limit reached. 0 = unlimited.",
    "结束":
    "End",
    "程序已在运行":
    "Already Running",
    "检测到该软件正在运行。\n本程序不支持多开，请先关闭已运行的程序。":
    "Another instance is already running.\nMultiple instances are not supported. Please close the running instance first.",
    "启动失败":
    "Startup Failed",
    "无法创建单实例锁 (错误码: %1)。\n如果程序确实未运行，请尝试删除残留的锁文件或重启电脑。":
    "Cannot create single-instance lock (error code: %1).\nIf no instance is actually running, try deleting the residual lock file or restart your computer.",
    "保存模块默认配置需要身份验证。":
    "Authentication required to save module default config.",
    "保存模块设置需要身份验证。":
    "Authentication required to save module settings.",
    "安装模块需要身份验证。":
    "Authentication required to install module.",
    "卸载模块需要身份验证。":
    "Authentication required to uninstall module.",
    "身份验证":
    "Authentication",
    "密码管控已启用":
    "Password protection enabled",
    "启用密码管控，密码请询问管理员。":
    "Password protection is enabled. Ask your administrator for the password.",
    "请输入密码":
    "Enter password",
    "确认":
    "OK",
    "密码错误":
    "Wrong password",
    "密码不正确，请重新输入。":
    "Incorrect password, please try again.",
    "开机自动启动软件":
    "Auto-start software on boot",
    "勾选后 Windows 开机时将自动启动本软件（最小化到后台）。保存设置后生效，不需要管理员权限。":
    "When enabled, this software will auto-start at Windows boot (minimized to background). Takes effect after saving. No admin privileges needed.",
    "高级设置":
    "Advanced",
    "日志保存目录:":
    "Log save directory:",
    "指定软件所有运行日志的保存位置（包括全局日志和各任务日志）。\n留空则使用软件同目录下的 Logs/ 文件夹。修改后立即生效。":
    "Specifies where all runtime logs are saved (global + per-task). Leave empty to use the Logs/ folder next to the app. Takes effect immediately.",
    "默认（软件同目录 Logs/）":
    "Default (Logs/ next to app)",
    "选择日志保存目录":
    "Select Log Save Directory",
    "启用密码管控 (所有保存操作需输入密码)":
    "Enable password protection (password required for all save operations)",
    "启用密码管控后，所有涉及数据写入的操作（全局设置保存、任务保存、模块保存/安装/卸载等）都需要输入管理员密码。\n\n密码请询问管理员。保存设置后立即生效。":
    "When enabled, an admin password is required for all write operations (global settings save, task save, module install/uninstall, etc.).\n\nAsk your administrator for the password. Takes effect immediately after saving.",
    "保存全局设置需要身份验证。":
    "Authentication required to save global settings.",
    "如果失败则：":
    "On failure:",
    "模块执行前置条件是以下模块 ->":
    "Module prerequisites:",
    "保存任务设置需要身份验证。":
    "Authentication required to save task settings.",
    "保存机器模板需要身份验证。":
    "Authentication required to save machine template.",
    "总览任务排序:":
    "Overview task sorting:",
    "总览界面中任务条目的排序方式。固定排序，并随任务状态自动更新。":
    "How task entries are sorted in the overview. The order is fixed and updates automatically as task status changes.",
    "串行扫描任务文件夹":
    "Serialize task folder scans",
    "启用后，不同任务的文件夹扫描将依次执行；扫描完成后，任务处理仍按并行任务设置运行。关闭后允许同时扫描，可能增加磁盘和 CPU 负载。保存后对新启动的任务生效。":
    "When enabled, tasks scan folders one at a time; processing still follows the parallel task limit. When disabled, tasks may scan simultaneously, increasing disk and CPU load. Applies to newly started tasks after saving.",
    "立即运行":
    "Run Now",
    "立即停止":
    "Stop Now",
    "上移一行":
    "Move Up",
    "下移一行":
    "Move Down",
    "重命名":
    "Rename",
    "删除任务":
    "Delete Task",
    "被跳过":
    "Skipped",
    "打开文件夹所在目录":
    "Open Containing Folder",
    "优先处理":
    "Prioritize",
    "处理前暂停":
    "Pause Before Processing",
    "恢复处理":
    "Resume Processing",
    "此次跳过":
    "Skip This Time",
    "此次跳过，本次运行不处理该文件夹":
    "Skipped this time; this folder will not be processed in this run.",
    "开始循环组":
    "Start Group Loop",
    "停止循环组":
    "Stop Group Loop",
    "组内排序":
    "Sort Within Group",
    "按任务名":
    "By Task Name",
    "按创建时间":
    "By Creation Time",
    "按状态":
    "By Status",
    "按任务组":
    "By Task Group",
    "组内创建任务":
    "New Task in Group",
    "在下方创建新组":
    "Create New Group Below",
    "已暂停, 等待继续":
    "Paused, waiting to resume",
}

MANUAL_TRANSLATION_SOURCES = {
    "WelcomeTab": ("主题模式与强调色可独立选择，支持五种强调色。", ),
    "HelpTab": (
        "💡 关于模块前置条件",
        "前置条件可分别要求前置模块无错误、所有匹配且达到时间阈值的文件均已尝试处理（处理结果不影响此条件），或检查模块结束后文件夹是否有新增或变更。多个条件同时勾选时必须全部满足。",
        "模块包包含可执行代码，会在应用进程内运行并拥有当前用户权限。应用不提供沙箱隔离，请仅安装来自可信来源的模块。",
        "六、局域网数据共享",
        "启用后，本机每秒通过局域网发送 CPU、内存和所选硬盘数据。关闭发送时仍会继续接收其他电脑的数据。",
        "📋 开启步骤",
        "在悬浮窗「设置」页的「数据共享」中，为所有设备设置相同端口和至少 12 个字符的共享口令。",
        "启用数据共享后，本机数据会发送给使用相同口令的设备；可在悬浮窗的「信息共享」页面查看。",
        "设置保存后立即生效。请确认系统防火墙允许该端口的 UDP 广播与接收。",
        "⚠️ 注意事项",
        "共享口令用于加密和认证，明文保存在本机设置文件中，请勿分享该文件。",
    ),
    "ModuleEditPage": (
        "模块包包含可执行代码；安装前请确认其来源可信。",
        "安装文件不存在。",
        "仅支持 .ygtpkg 格式的安装包。",
        "模块安装目录无效。",
        "模块注册表路径无效。",
        "临时安装路径无效。",
        "安装包文件已损坏或无效。",
        "安装包中的 manifest 路径无效。",
        "安装包缺少 manifest.json。",
        "manifest.json 无效。",
        "manifest.json 必须包含有效的 module 对象。",
        "manifest.json 中的 module.name 无效。",
        "manifest.json 中的 entry_dir 无效。",
        "manifest.json 中的 entry_dir 必须与 module.name 一致。",
        "安装包中未找到有效的模块源码。",
        "模块缺少 __init__.py 或 main.py。",
        "模块安装目标路径无效。",
        "模块备份路径无效。",
        "无法加载模块入口。",
        "模块必须定义有效的 MODULE，且其名称必须与 manifest.module.name 一致。",
        "安装失败: %1",
        "不安全的压缩包路径: %1",
        "压缩包包含符号链接: %1",
        "压缩包路径超出目标目录: %1",
        "依赖安装目录无效: %1",
        "wheel 路径无效: %1",
        "wheel 安装路径无效: %1",
        "模块导入失败: %1",
        "模块 %1 安装成功。",
        "模块 %1 安装成功。已安装依赖：%2 个，跳过：%3 个。",
    ),
    "ModuleDefaultsPage": (
        "测试模块 (Template)",
        "图片压缩模块",
        "通用设置",
        "推送间隔(S)",
        "强制结果",
        "阶段设置",
        "P1检测时长(S)",
        "P2扫描条目上限",
        "P3处理时长(S)",
        "模拟错误数量",
        "全局时阈(S)",
        "标记位置深度",
        "任务配置列表",
        "任务名称",
        "目标格式",
        "文件时长阈值(S)",
        "正则匹配数组",
    ),
    "TaskSettingsTab": (
        "测试模块 (Template)",
        "图片压缩模块",
    ),
}

ZH_TRANSLATIONS = {k: k for k in EN_TRANSLATIONS.keys()}


def run_lupdate():
    print("==> Running lupdate ...")
    py_files = [
        str(p) for p in (BASE / "src").rglob("*.py")
        if "resources" not in p.parts and "__pycache__" not in p.parts
    ]
    ts_zh = str(LOCALES / "app_zh.ts")
    ts_en = str(LOCALES / "app_en.ts")

    result = subprocess.run([LUPDATE] + py_files + [
        "-extensions",
        "py",
        "-ts",
        ts_zh,
        ts_en,
        "-no-obsolete",
    ],
                            capture_output=True,
                            text=True,
                            encoding="utf-8")
    print(result.stdout.strip())
    if result.returncode != 0:
        print(result.stderr)
        raise SystemExit(1)


def ensure_manual_translation_entries(filepath: Path):
    """Keep dynamic/f-string translations in TS catalogs across lupdate runs."""
    tree = ET.parse(filepath)
    root = tree.getroot()
    contexts = {
        context.findtext("name"): context
        for context in root.findall("context")
    }
    added = 0

    for context_name, sources in MANUAL_TRANSLATION_SOURCES.items():
        context = contexts.get(context_name)
        if context is None:
            context = ET.SubElement(root, "context")
            context.text = "\n    "
            name = ET.SubElement(context, "name")
            name.text = context_name
            name.tail = "\n    "
            context.tail = "\n"
            contexts[context_name] = context

        known_sources = {
            message.findtext("source", "")
            for message in context.findall("message")
        }
        for source_text in sources:
            if source_text in known_sources:
                continue
            if len(context):
                context[-1].tail = "\n    "
            else:
                context.text = "\n    "
            message = ET.SubElement(context, "message")
            message.text = "\n        "
            source = ET.SubElement(message, "source")
            source.text = source_text
            source.tail = "\n        "
            translation = ET.SubElement(message, "translation",
                                        {"type": "unfinished"})
            translation.tail = "\n    "
            message.tail = "\n"
            known_sources.add(source_text)
            added += 1

    if added:
        tree.write(filepath, encoding="utf-8", xml_declaration=True)
    print(f"    Preserved {added} manual translation(s) in {filepath.name}")


def fill_ts(filepath: Path, translations: dict):
    print(f"==> Filling translations: {filepath.name}")
    tree = ET.parse(filepath)
    root = tree.getroot()

    matched = 0
    unmatched = []
    for msg in root.iter("message"):
        src = msg.find("source")
        trans = msg.find("translation")
        if src is None or trans is None:
            continue
        src_text = src.text or ""

        if src_text in translations:
            trans.text = translations[src_text]
            if "type" in trans.attrib:
                del trans.attrib["type"]
            matched += 1
        else:
            unmatched.append(src_text)

    tree.write(filepath, encoding="utf-8", xml_declaration=True)
    print(f"    Matched: {matched}/{matched + len(unmatched)}")
    if unmatched:
        print(f"    Unmatched ({len(unmatched)}):")
        for u in unmatched:
            print(f"      {u!r}")


def check_stale_entries():
    print("==> Checking stale dict entries ...")
    tree = ET.parse(LOCALES / "app_en.ts")
    ts_sources = {(src.text or "")
                  for src in tree.iter("source") if src.text is not None}
    stale = [k for k in EN_TRANSLATIONS if k not in ts_sources]
    if stale:
        print(
            f"    Found {len(stale)} stale key(s) in EN_TRANSLATIONS (no longer in source):"
        )
        for s in stale:
            print(f"      {s!r}")
        print("    💡 建议: 从字典中删除这些已废弃的条目，保持整洁")
    else:
        print("    OK — 字典中无废弃条目")


def run_lrelease():
    print("==> Running lrelease ...")
    ts_zh = str(LOCALES / "app_zh.ts")
    ts_en = str(LOCALES / "app_en.ts")
    qm_zh = str(LOCALES / "zh_cn.qm")
    qm_en = str(LOCALES / "en_us.qm")

    r1 = subprocess.run([LRELEASE, ts_zh, "-qm", qm_zh],
                        capture_output=True,
                        text=True,
                        encoding="utf-8")
    r2 = subprocess.run([LRELEASE, ts_en, "-qm", qm_en],
                        capture_output=True,
                        text=True,
                        encoding="utf-8")
    print(f"    zh_cn: {r1.stdout.strip()}")
    print(f"    en_us: {r2.stdout.strip()}")


def main():
    run_lupdate()
    ensure_manual_translation_entries(LOCALES / "app_zh.ts")
    ensure_manual_translation_entries(LOCALES / "app_en.ts")
    check_stale_entries()
    fill_ts(LOCALES / "app_zh.ts", ZH_TRANSLATIONS)
    fill_ts(LOCALES / "app_en.ts", EN_TRANSLATIONS)
    run_lrelease()
    print("\nDone! .qm files generated in", LOCALES)


if __name__ == "__main__":
    main()
