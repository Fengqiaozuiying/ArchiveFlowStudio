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
    "失败":
    "Failed",
    "已中断":
    "Interrupted",
    "已暂停":
    "Paused",
    "任务 '%1': %2":
    "Task '%1': %2",
    "确认退出":
    "Confirm Exit",
    "还有 %1 个任务正在运行，\n关闭窗口不会停止这些任务。\n\n确定要退出吗？":
    "%1 task(s) are still running.\nClosing the window will not stop them.\n\nAre you sure you want to exit?",
    "循环任务":
    "Loop task",
    "单次任务":
    "One-time task",
    "%1已开始":
    "%1 started",
    "任务 '%1' 配置无效或无法启动":
    "Task '%1' is misconfigured or cannot start",
    "确认停止":
    "Confirm Stop",
    "确定要停止任务 '%1' 吗？":
    "Are you sure you want to stop task '%1'?",
    "正在停止任务":
    "Stopping task...",
    "任务当前无法停止":
    "Task cannot be stopped right now",
    "保存设置":
    "Save Settings",
    "主题设置":
    "Theme Settings",
    "主题模式:":
    "Theme mode:",
    "跟随系统":
    "Follow System",
    "浅色 (Light)":
    "Light",
    "深色 (Dark)":
    "Dark",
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
    "启用全局定时":
    "Enable global schedule",
    "定时时间 (秒):":
    "Schedule interval (seconds):",
    "提示":
    "Hint",
    "选择左侧项目查看详细说明":
    "Select an item on the left to see details",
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
    "📥 载入":
    "📥 Load",
    "保存模板":
    "Save Template",
    "💾 保存":
    "💾 Save",
    "📋 通用":
    "📋 General",
    "🎯 开始":
    "🎯 Start",
    "🍵 处理":
    "🍵 Process",
    "🏁 结束":
    "🏁 End",
    "💡 提示: 点击左侧列表快速定位设置项":
    "💡 Tip: Click items on the left to quickly navigate settings",
    "📋 通用 / General":
    "📋 通用 / General",
    "名称 / Name:":
    "Name:",
    "当前机器名称 (将显示在 info 界面)":
    "Current machine name (shown on info page)",
    "模式 / Mode:":
    "Mode:",
    "单次 (Once)":
    "Once",
    "循环 (Scheduled)":
    "Scheduled",
    "循环时间 / Schedule:":
    "Schedule interval:",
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
    "单处理文件夹最大数量:":
    "Max folders per run:",
    "不限制":
    "Unlimited",
    "🎯 开始 / Start":
    "🎯 Start",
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
    "⚙️ 处理 / Process":
    "⚙️ Process",
    "以下为当前已注册的处理模块，每个模块可独立启用并配置。":
    "Registered process modules below. Each can be enabled and configured independently.",
    "📦 %1 / %2":
    "📦 %1 / %2",
    "启用模块":
    "Enable module",
    "\u3000➤ %1":
    "　➤ %1",
    "🏁 结束 / End":
    "🏁 End",
    "清理空文件夹":
    "Clean up empty folders",
    "完成所有任务后清理空的文件夹":
    "Clean empty folders after all tasks complete",
    "清理空文件夹设置":
    "Empty folder cleanup settings",
    "清理深度:":
    "Cleanup depth:",
    "文件夹黑名单 (跳过):":
    "Folder blacklist (skip):",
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
    "✅ 设置已保存":
    "✅ Settings saved",
    "源文件夹路径不能为空":
    "Source folder path cannot be empty",
    "源文件夹路径无效: %1":
    "Invalid source folder path: %1",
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
    "📦 %1 / %2: 版本不匹配（模板 v%3，当前 v%4）":
    "📦 %1 / %2: version mismatch (template v%3, current v%4)",
    "📦 %1 / %2: enabled 应为 bool，实际 %3":
    "📦 %1 / %2: enabled should be bool, got %3",
    "📦 %1 / %2.%3: 应为 %4，实际 %5":
    "📦 %1 / %2.%3: expected %4, got %5",
    "📦 %1: 模板中存在但当前系统未注册该模块，已跳过":
    "📦 %1: in template but not registered, skipped",
    "模板载入完成，以下模块已被跳过：\n\n":
    "Template loaded. The following modules were skipped:\n\n",
    "\n\n建议配置完成后覆盖保存该模板，使其与当前模块版本同步。":
    "\n\nConsider overwriting the template after configuration to keep it in sync with current module versions.",
    "模板部分跳过":
    "Template Partially Skipped",
    "✅ 已载入机器模板%1":
    "✅ Machine template loaded%1",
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
    "✅ 机器模板已保存":
    "✅ Machine template saved",
    "保存机器模板失败":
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
    "欢迎":
    "Welcome",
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
    "单次":
    "Once",
    "循环":
    "Loop",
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
    "任务: %1 | 活动: %2":
    "Task: %1 | Active: %2",
    "🔗 外部接口: 运行中":
    "🔗 API: Running",
    "🔗 外部接口: 已停止":
    "🔗 API: Stopped",
    "状态: 就绪":
    "Status: Ready",
    "耗时: 00:00:00":
    "Duration: 00:00:00",
    "▶ 开始":
    "▶ Start",
    "⏹ 停止":
    "⏹ Stop",
    "未知":
    "Unknown",
    "状态: %1":
    "Status: %1",
    "⏳ 等待中...":
    "⏳ Waiting...",
    "Ⅱ 暂停":
    "Ⅱ Pause",
    "▶ 继续":
    "▶ Resume",
    "✅ 已完成":
    "✅ Completed",
    "❌ 失败":
    "❌ Failed",
    "⏹ 已停止":
    "⏹ Stopped",
    "耗时: --:--:--":
    "Duration: --:--:--",
    "耗时: %1":
    "Duration: %1",
    "清空":
    "Clear",
    "保存日志":
    "Save Log",
    "行数: %1":
    "Lines: %1",
    "文本文件 (*.txt);;所有文件 (*.*)":
    "Text Files (*.txt);;All Files (*.*)",
    "日志已保存到: %1":
    "Log saved to: %1",
    "📁 文件列表":
    "📁 File List",
    "📋 运行日志":
    "📋 Run Log",
    "⚙️ 任务设置":
    "⚙️ Task Settings",
    "全部":
    "All",
    "处理中":
    "Processing",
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
    "CC状态":
    "CC Status",
    "压缩状态":
    "Archive Status",
    "压缩中":
    "Archiving",
    "已处理":
    "Processed",
    "跳过":
    "Skipped",
    "✓ 已完成":
    "✓ Done",
    "✓ 完成":
    "✓ Done",
    "✗ 错误":
    "✗ Error",
    "总计: %1 | 已完成: %2 | 失败: %3 | 跳过: %4":
    "Total: %1 | Done: %2 | Failed: %3 | Skipped: %4",
    "✗":
    "✗",
    '暂无任务\n\n请点击侧边栏顶部的\u201c+\u201d按钮添加任务':
    'No tasks yet.\n\nClick the "+" button at the top of the sidebar to add a task',
    "已加载模块":
    "Loaded Modules",
    "拖拽模块卡片调整任务设置顺序。":
    "Drag module cards to reorder task settings.",
    "保存模块顺序":
    "Save Module Order",
    "设置：%1":
    "Settings: %1",
    "默认设置":
    "Default Settings",
    "保存默认设置":
    "Save Default Settings",
    "模块顺序已保存":
    "Module order saved",
    "模块默认设置已保存":
    "Module default settings saved",
    "最小化":
    "Minimize",
    "最大化":
    "Maximize",
    "关闭":
    "Close",
    "还原":
    "Restore",
    "版本 %1 - 作者: %2":
    "Version %1 - Author: %2",
    "任务将在当前文件夹完成后暂停":
    "Pausing after current folder finishes",
    "任务继续执行":
    "Task resumed",
    "任务启动中...":
    "Task starting...",
    "任务 [%1] 开始执行":
    "Task [%1] started",
    "[LogSave]  启用额外日志保存 -> %1":
    "[LogSave] Additional log save enabled -> %1",
    "找到 %1 个文件夹":
    "Found %1 folder(s)",
    "任务被中断":
    "Task interrupted",
    "任务被用户中断":
    "Task interrupted by user",
    "任务完成":
    "Task completed",
    "任务 [%1] 执行完成":
    "Task [%1] completed",
    "任务执行失败: %1":
    "Task failed: %1",
    "错误: %1":
    "Error: %1",
    "[LogSave] 无法创建额外日志目录 %1: %2":
    "[LogSave] Cannot create log directory %1: %2",
    "任务 '%1' 已进入循环倒计时":
    "Task '%1' entered loop countdown",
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
    '此时间作为全局默认值，每个任务可在自身设置中勾选"使用全局设置"来引用此处':
    "This is the global default. Each task can reference it by checking 'Use global settings'.",
    "全局定时时间 (秒):":
    "Global schedule (seconds):",
    "任务管理":
    "Task Management",
    "文件列表留存上限:":
    "File list retention limit:",
    "0 = 不限制":
    "0 = unlimited",
    "运行日志最大行数:":
    "Max log lines:",
    "超过此上限时自动清理最早的已完成任务；单个任务的文件夹列表也会在每次运行开始时裁剪到此上限。运行日志超过最大行数时自动删除最早的内容":
    "Auto-clean oldest completed tasks beyond this limit; folder list per task is also trimmed at each run start. Oldest log entries are auto-deleted when exceeding max lines.",
    "循环运行中":
    "Running in loop",
    "循环运行":
    "Loop",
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
    "▶ 立即执行":
    "▶ Run Now",
    "⏳ 启动中...":
    "⏳ Starting...",
    "Ⅱ 取消暂停":
    "Ⅱ Cancel Pause",
    "⏹ 停止中...":
    "⏹ Stopping...",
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
    "执行":
    "Run",
    "开始循环":
    "Start Loop",
    "停止循环":
    "Stop Loop",
    "改名":
    "Rename",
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
    "在此组新建任务":
    "New Task in This Group",
    "上移一组":
    "Move Group Up",
    "下移一组":
    "Move Group Down",
    "创建新组":
    "Create New Group",
    "▶ 再次运行":
    "▶ Run Again",
    "▶ 重试":
    "▶ Retry",
    "名称:":
    "Name:",
    "模式:":
    "Mode:",
    "循环时间:":
    "Loop interval:",
    "无限制":
    "Unlimited",
    "⚙️ 处理":
    "⚙️ Process",
    "📦 %1":
    "📦 %1",
    '暂无任务\n\n请点击侧边栏顶部的"＋"按钮添加任务':
    "No tasks yet.\n\nClick the \"+\" button at the top of the sidebar to add a task",
    "操作文档":
    "Documentation",
    "模块默认配置":
    "Module Default Config",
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
    "📦 安装模块":
    "📦 Install Module",
    "🗑 卸载模块":
    "🗑 Uninstall Module",
    "所有模块":
    "All Modules",
    "模块信息":
    "Module Info",
    "已加载（执行顺序）":
    "Loaded (execution order)",
    "选中左侧的模块查看详情":
    "Select a module on the left to view details",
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
    "模块包 (*.zip *.module);;所有文件 (*)":
    "Module Package (*.zip *.module);;All Files (*)",
    "安装成功":
    "Installation successful",
    "安装失败":
    "Installation failed",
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
    "切换界面显示语言。保存后将立即生效。":
    "Switch the interface language. Takes effect immediately after saving.",
    "运行日志超过最大行数时自动删除最早的内容，防止日志文件无限增长。范围 50 ~ 50000 行。":
    "Automatically deletes the oldest entries when the log exceeds max lines to prevent unbounded growth. Range: 50 ~ 50000 lines.",
    "此时间作为全局默认值，每个任务可在自身设置中勾选\"使用全局设置\"来引用此处的时间。范围 60 ~ 86400 秒。":
    "This is the global default. Each task can check \"Use global settings\" in its own settings to reference this value. Range: 60 ~ 86400 seconds.",
    "超过此上限时自动清理最早的已完成任务；单个任务的文件夹列表也会在每次运行开始时裁剪到此上限。0 表示不限制。":
    "Auto-clean oldest completed tasks beyond this limit; each task's folder list is also trimmed to this limit at each run start. 0 means unlimited.",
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
    "已跳转到: %1":
    "Jumped to: %1",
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
    "点击列表项可快速跳转到对应的设置分组，分组会短暂闪烁以提示位置。":
    "Click list items to quickly jump to the corresponding settings group. The group will flash briefly to indicate its location.",
    "保存":
    "Save",
    "保存当前任务的所有设置。保存成功后任务将按照新配置运行。":
    "Save all current task settings. The task will run with the new config after saving.",
    "当前机器的名称。该名称会显示在 info 界面和日志中，便于在多机器部署时区分来源。":
    "Name of the current machine. Shown on the info page and in logs to distinguish sources in multi-machine deployments.",
    "单次最多处理文件夹数:":
    "Max folders per run:",
    "限制每次运行最多能处理完成的文件夹数量（所有模块都执行成功且全部完成才计数）。0 表示不限制。":
    "Limits how many folders can be completed per run (counted only when all modules succeed and finish). 0 means unlimited.",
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
    "以下模块必须成功执行:":
    "Previous modules must succeed:",
    "勾选的前置模块若执行失败，则跳过当前模块。":
    "If a checked prerequisite module fails, the current module is skipped.",
    "若 %1 执行失败则跳过本模块":
    "Skip this module if %1 fails",
    "以下模块必须全部完成:":
    "Previous modules must all complete:",
    "勾选的前置模块若存在文件未全部处理，则跳过当前模块。":
    "If a checked prerequisite module has files not fully processed, the current module is skipped.",
    "若 %1 未全部完成则跳过本模块":
    "Skip this module if %1 is not fully complete",
    "如果失败则:":
    "On failure:",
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
    "运行日志":
    "Run Log",
    "任务设置":
    "Task Settings",
    "版本 %1  |  作者: %2":
    "Version %1  |  Author: %2",
    "Tasks_Start":
    "Tasks_Start",
    "Zip_TimeCheck":
    "Zip_TimeCheck",
    "FH_CheckFail":
    "FH_CheckFail",
    "FH_CheckError":
    "FH_CheckError",
    "ArchiveManager.LogA_ConflictErr":
    "ArchiveManager.LogA_ConflictErr",
    "AR_Stop":
    "AR_Stop",
    "Task_Interrupt":
    "Task_Interrupt",
    "Task_Disabled":
    "Task_Disabled",
    "No_Tasks_Configured":
    "No_Tasks_Configured",
    "Done":
    "Done",
    "Skip":
    "Skip",
    "NotAllDone":
    "NotAllDone",
    "AllDone":
    "AllDone",
    "Zero":
    "Zero",
    "CC_Disabled_Time":
    "CC_Disabled_Time",
    "CC_Config_Disabled":
    "CC_Config_Disabled",
    "CC_Config_Empty":
    "CC_Config_Empty",
    "CC_Config_Loaded":
    "CC_Config_Loaded",
    "CC_Done":
    "CC_Done",
    "CC_Skip":
    "CC_Skip",
    "CC_NotAllDone":
    "CC_NotAllDone",
    "CC_AllDone":
    "CC_AllDone",
    "CC_Zero":
    "CC_Zero",
    "TarExist":
    "TarExist",
    "Action_Error":
    "Action_Error",
    "InvidPath":
    "InvidPath",
    "OSError":
    "OSError",
    "Lookup_Error":
    "Lookup_Error",
    "Update_Mark_File_Failed":
    "Update_Mark_File_Failed",
    "Write_Mark_File_Failed":
    "Write_Mark_File_Failed",
    "Start":
    "Start",
    "Keyboard_Interrupt":
    "Keyboard_Interrupt",
    "未检测到硬盘":
    "No hard drive detected",
    "剩余":
    "Remaining",
    "硬盘容量监测":
    "Disk Capacity Monitor",
    "侧边栏显示 GIF Logo":
    "Show GIF logo in sidebar",
    "勾选后主窗口侧边栏右下角将显示 Yingest 品牌 GIF Logo。悬浮窗口的 Logo 始终显示。":
    "When enabled, the Yingest brand GIF logo will appear at the bottom-right of the main window sidebar. The floating window logo is always shown.",
    "同时运行的任务数量:":
    "Max concurrent tasks:",
    "允许同时并行执行的任务数。超过此数量时新启动的任务将进入队列等待前序任务完成后自动执行。默认 1（单任务串行）。":
    "Number of tasks allowed to run in parallel. New tasks beyond this limit will enter a queue and run automatically after previous ones finish. Default: 1 (serial execution).",
    "Web 监控服务":
    "Web Monitor Service",
    "启用 Web 监控服务 (局域网实时查看悬浮窗口)":
    "Enable Web Monitor Service (view floating window in real-time over LAN)",
    "启用后将在后台启动一个轻量级 Web 服务，同局域网内的其他设备 (手机/平板/其他电脑) 可通过浏览器实时查看当前电脑的悬浮窗口数据，包括任务进度、CPU/内存/网络曲线、硬盘容量等。\n\n保存设置后需重启软件生效。":
    "When enabled, a lightweight web service will start in the background. Other devices on the same LAN (phone/tablet/other PC) can view this computer's floating window data in real-time via a browser, including task progress, CPU/memory/network charts, disk capacity, etc.\n\nA restart is required after saving settings.",
    "监听地址:":
    "Listen address:",
    "0.0.0.0 = 允许局域网内所有设备访问 (推荐)\n127.0.0.1 = 仅本机浏览器可访问 (更安全)\n\n保存设置后需重启软件生效。":
    "0.0.0.0 = allow all LAN devices (recommended)\n127.0.0.1 = local browser only (safer)\n\nA restart is required after saving settings.",
    "监听端口:":
    "Listen port:",
    "默认 8765。修改后访问地址变为 http://你的IP:新端口。\n\n保存设置后需重启软件生效。":
    "Default: 8765. After changing, access URL becomes http://your-IP:new-port.\n\nA restart is required after saving settings.",
    "💡 提示：启用后请确保 Windows 防火墙允许该端口入站连接，否则局域网其他设备无法访问。":
    "💡 Tip: After enabling, make sure Windows Firewall allows inbound connections on this port, otherwise other LAN devices cannot access it.",
    "Web 监控":
    "Web Monitor",
    "🌐 Web 监控: 已停止":
    "🌐 Web Monitor: Stopped",
    "🌐 Web 监控: 运行中 · %1 连接":
    "🌐 Web Monitor: Running · %1 connection(s)",
    "🌐 Web 监控: 运行中":
    "🌐 Web Monitor: Running",
    "性能":
    "Performance",
    "硬盘":
    "Disks",
    "仪表盘":
    "Dashboard",
    "标题":
    "Title",
    "系统仪表盘":
    "System Dashboard",
    "性能监控":
    "Performance Monitor",
    "硬盘(多选)":
    "Disks (multi-select)",
    "网卡(多选)":
    "Network adapters (multi-select)",
    "硬盘监控":
    "Disk Monitor",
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
    "▸ 模块执行前置条件":
    "▸ Module Prerequisites",
    "配置当前模块对前置模块的依赖条件，任一不满足则跳过执行。":
    "Configure dependency conditions for prerequisite modules. Execution will be skipped if any condition is not met.",
    "模块名":
    "Module Name",
    "必须成功完成":
    "Must Complete Successfully",
    "必须全部完成":
    "All Must Complete",
    "完成新鲜度检查":
    "Freshness Check on Completion",
    "若 %1 完成后有新文件变更则跳过本模块":
    "Skip this module if new files have changed after %1 completes",
    "Debug 操作日志":
    "Debug Operation Log",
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
    "单次运行时间上限(秒):":
    "Max runtime per run (seconds):",
    "限制每次运行的最长时间（秒），到达上限后安全退出。0 表示不限制。":
    "Max duration per run in seconds. Safe exit when limit reached. 0 = unlimited.",
    "%1":
    "%1",
    "结束":
    "End",
    "Stop":
    "Stop",
    "ContinueDel":
    "ContinueDel",
    "程序已在运行":
    "Already Running",
    "检测到该软件正在运行。\n本程序不支持多开，请先关闭已运行的程序。":
    "Another instance is already running.\nMultiple instances are not supported. Please close the running instance first.",
    "启动失败":
    "Startup Failed",
    "无法创建单实例锁 (错误码: %1)。\n如果程序确实未运行，请尝试删除残留的锁文件或重启电脑。":
    "Cannot create single-instance lock (error code: %1).\nIf no instance is actually running, try deleting the residual lock file or restart your computer.",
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
    check_stale_entries()
    fill_ts(LOCALES / "app_zh.ts", ZH_TRANSLATIONS)
    fill_ts(LOCALES / "app_en.ts", EN_TRANSLATIONS)
    run_lrelease()
    print("\nDone! .qm files generated in", LOCALES)


if __name__ == "__main__":
    main()
