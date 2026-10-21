# build_translations.py
"""生成 .qm 翻译文件的构建脚本"""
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

BASE = Path(__file__).resolve().parent
LOCALES = BASE / "src" / "resources" / "locales"

LUPDATE = str(BASE / ".venv" / "Lib" / "site-packages" / "PySide6" /
              "lupdate.exe")
LRELEASE = str(BASE / ".venv" / "Lib" / "site-packages" / "PySide6" /
               "lrelease.exe")

EN_TRANSLATIONS = {
    "请保存当前任务后继续": "Please save the current task first",
    "就绪": "Ready",
    "任务 '%1' 已创建": "Task '%1' created",
    "等待中": "Pending",
    "运行中": "Running",
    "已完成": "Completed",
    "失败": "Failed",
    "已中断": "Interrupted",
    "已暂停": "Paused",
    "任务 '%1': %2": "Task '%1': %2",
    "确认退出": "Confirm Exit",
    "还有 %1 个任务正在运行，\n关闭窗口不会停止这些任务。\n\n确定要退出吗？":
    "%1 task(s) are still running.\nClosing the window will not stop them.\n\nAre you sure you want to exit?",
    "循环任务": "Loop task",
    "单次任务": "One-time task",
    "%1已开始": "%1 started",
    "任务 '%1' 配置无效或无法启动": "Task '%1' is misconfigured or cannot start",
    "确认停止": "Confirm Stop",
    "确定要停止任务 '%1' 吗？": "Are you sure you want to stop task '%1'?",
    "正在停止任务": "Stopping task...",
    "任务当前无法停止": "Task cannot be stopped right now",
    "保存设置": "Save Settings",
    "主题设置": "Theme Settings",
    "主题模式:": "Theme mode:",
    "跟随系统": "Follow System",
    "浅色 (Light)": "Light",
    "深色 (Dark)": "Dark",
    "语言设置": "Language Settings",
    "界面语言:": "Interface language:",
    "中文 (zh_cn)": "中文 (zh_cn)",
    "English (en_us)": "English (en_us)",
    "全局定时设置": "Global Schedule Settings",
    "启用全局定时": "Enable global schedule",
    "定时时间 (秒):": "Schedule interval (seconds):",
    "提示": "Hint",
    "选择左侧项目查看详细说明": "Select an item on the left to see details",
    "成功": "Success",
    "设置已保存": "Settings saved",
    "错误": "Error",
    "保存失败: %1": "Failed to save: %1",
    "机器模板:": "Machine template:",
    "📥 载入": "📥 Load",
    "保存模板": "Save Template",
    "💾 保存": "💾 Save",
    "📋 通用": "📋 General",
    "🎯 开始": "🎯 Start",
    "🍵 处理": "🍵 Process",
    "🏁 结束": "🏁 End",
    "💡 提示: 点击左侧列表快速定位设置项":
    "💡 Tip: Click items on the left to quickly navigate settings",
    "📋 通用 / General": "📋 通用 / General",
    "名称 / Name:": "Name:",
    "当前机器名称 (将显示在 info 界面)": "Current machine name (shown on info page)",
    "模式 / Mode:": "Mode:",
    "单次 (Once)": "Once",
    "循环 (Scheduled)": "Scheduled",
    "循环时间 / Schedule:": "Schedule interval:",
    "使用全局设置": "Use global settings",
    "(秒)": "(sec)",
    "高级设置:": "Advanced:",
    "调试模式": "Debug mode",
    "启用详细的调试日志": "Enable detailed debug logging",
    "单处理文件夹最大数量:": "Max folders per run:",
    "不限制": "Unlimited",
    "🎯 开始 / Start": "🎯 Start",
    "源文件夹路径 *:": "Source folder path *:",
    "选择需要处理的源文件夹": "Select the source folder to process",
    "浏览...": "Browse...",
    "文件索引深度:": "File index depth:",
    "(递归扫描子目录的最大层数)": "(Max depth for recursive subdirectory scan)",
    "⚙️ 处理 / Process": "⚙️ Process",
    "以下为当前已注册的处理模块，每个模块可独立启用并配置。":
    "Registered process modules below. Each can be enabled and configured independently.",
    "📦 %1 / %2": "📦 %1 / %2",
    "启用模块": "Enable module",
    "\u3000➤ %1": "　➤ %1",
    "🏁 结束 / End": "🏁 End",
    "清理空文件夹": "Clean up empty folders",
    "完成所有任务后清理空的文件夹": "Clean empty folders after all tasks complete",
    "清理空文件夹设置": "Empty folder cleanup settings",
    "清理深度:": "Cleanup depth:",
    "文件夹黑名单 (跳过):": "Folder blacklist (skip):",
    "多个名称用逗号分隔, 如 .git, cache, temp":
    "Comma-separated, e.g. .git, cache, temp",
    "保存日志到文件": "Save logs to file",
    "勾选后任务日志将保存到指定路径": "Task logs will be saved to the specified path",
    "日志保存设置": "Log save settings",
    "保存路径:": "Save path:",
    "留空使用默认路径 (全局log路径\\任务名\\)":
    "Leave empty for default path (global log dir\\task name\\)",
    "✅ 设置已保存": "✅ Settings saved",
    "源文件夹路径不能为空": "Source folder path cannot be empty",
    "源文件夹路径无效: %1": "Invalid source folder path: %1",
    "清理深度必须小于或等于文件索引深度": "Cleanup depth must be <= file index depth",
    "日志保存路径无效: %1": "Invalid log save path: %1",
    "发现以下问题:\n\n": "The following issues were found:\n\n",
    "验证失败": "Validation failed",
    "源文件夹": "Source folder",
    "清理深度": "Cleanup depth",
    "日志保存路径": "Log save path",
    "选择目录": "Select Directory",
    "模板不存在": "Template not found",
    "未找到机器模板：%1": "Machine template not found: %1",
    "确认载入": "Confirm Load",
    "载入模板「%1」将覆盖当前设置，是否继续？":
    "Loading template '%1' will overwrite current settings. Continue?",
    "📦 %1 / %2: 版本不匹配（模板 v%3，当前 v%4）":
    "📦 %1 / %2: version mismatch (template v%3, current v%4)",
    "📦 %1 / %2: enabled 应为 bool，实际 %3":
    "📦 %1 / %2: enabled should be bool, got %3",
    "📦 %1 / %2.%3: 应为 %4，实际 %5": "📦 %1 / %2.%3: expected %4, got %5",
    "📦 %1: 模板中存在但当前系统未注册该模块，已跳过":
    "📦 %1: in template but not registered, skipped",
    "模板载入完成，以下模块已被跳过：\n\n":
    "Template loaded. The following modules were skipped:\n\n",
    "\n\n建议配置完成后覆盖保存该模板，使其与当前模块版本同步。":
    "\n\nConsider overwriting the template after configuration to keep it in sync with current module versions.",
    "模板部分跳过": "Template Partially Skipped",
    "✅ 已载入机器模板%1": "✅ Machine template loaded%1",
    "（部分跳过）": " (partially skipped)",
    "请填写机器名称后再保存模板": "Please fill in machine name before saving template",
    "无法保存": "Cannot Save",
    "机器名称不能为空": "Machine name cannot be empty",
    "模板已存在": "Template Exists",
    "模板「%1」已存在，是否覆盖？": "Template '%1' already exists. Overwrite?",
    "✅ 机器模板已保存": "✅ Machine template saved",
    "保存机器模板失败": "Failed to save machine template",
    "通用: 配置名称、模式、循环时间及高级设置":
    "General: name, mode, schedule, advanced settings",
    "开始: 配置源文件夹及索引深度": "Start: source folder and index depth",
    "处理: 配置各个处理模块的详细参数": "Process: detailed params for each module",
    "%1: 配置模块参数": "%1: configure module params",
    "结束: 配置清理空文件夹及日志保存": "End: empty folder cleanup and log saving",
    "💡 %1": "💡 %1",
    "欢迎": "Welcome",
    "总览": "Overview",
    "帮助": "Help",
    "主题": "Theme",
    "语言": "Language",
    "定时": "Schedule",
    "模块总览": "Module Overview",
    "新建任务%1": "New Task %1",
    "新建任务": "New Task",
    "任务名称已存在": "Task name already exists",
    "新建名称重复：%1": "Duplicate name: %1",
    "无法删除": "Cannot Delete",
    "任务 '%1' 正在运行，请先停止任务后再删除。":
    "Task '%1' is running. Stop it first before deleting.",
    "确定要删除任务 '%1' 吗？": "Are you sure you want to delete task '%1'?",
    "新建": "New",
    "删除": "Delete",
    "单次": "Once",
    "循环": "Loop",
    "停止": "Stop",
    "详细信息:": "Details:",
    "确定": "OK",
    "取消": "Cancel",
    "是": "Yes",
    "否": "No",
    "警告": "Warning",
    "询问": "Question",
    "主页": "Home",
    "任务": "Tasks",
    "模块": "Modules",
    "设置": "Settings",
    "确认删除": "Confirm Delete",
    "任务: %1 | 活动: %2": "Task: %1 | Active: %2",
    "🔗 外部接口: 运行中": "🔗 API: Running",
    "🔗 外部接口: 已停止": "🔗 API: Stopped",
    "状态: 就绪": "Status: Ready",
    "耗时: 00:00:00": "Duration: 00:00:00",
    "▶ 开始": "▶ Start",
    "⏹ 停止": "⏹ Stop",
    "未知": "Unknown",
    "状态: %1": "Status: %1",
    "⏳ 等待中...": "⏳ Waiting...",
    "Ⅱ 暂停": "Ⅱ Pause",
    "▶ 继续": "▶ Resume",
    "✅ 已完成": "✅ Completed",
    "❌ 失败": "❌ Failed",
    "⏹ 已停止": "⏹ Stopped",
    "耗时: --:--:--": "Duration: --:--:--",
    "耗时: %1": "Duration: %1",
    "清空": "Clear",
    "保存日志": "Save Log",
    "行数: %1": "Lines: %1",
    "文本文件 (*.txt);;所有文件 (*.*)": "Text Files (*.txt);;All Files (*.*)",
    "日志已保存到: %1": "Log saved to: %1",
    "📁 文件列表": "📁 File List",
    "📋 运行日志": "📋 Run Log",
    "⚙️ 任务设置": "⚙️ Task Settings",
    "全部": "All",
    "处理中": "Processing",
    "筛选:": "Filter:",
    "总计: 0 | 已完成: 0 | 失败: 0 | 跳过: 0":
    "Total: 0 | Done: 0 | Failed: 0 | Skipped: 0",
    "序号": "#",
    "文件夹名": "Folder Name",
    "修改时间": "Modified",
    "CC状态": "CC Status",
    "压缩状态": "Archive Status",
    "压缩中": "Archiving",
    "已处理": "Processed",
    "跳过": "Skipped",
    "✓ 已完成": "✓ Done",
    "✓ 完成": "✓ Done",
    "✗ 错误": "✗ Error",
    "总计: %1 | 已完成: %2 | 失败: %3 | 跳过: %4":
    "Total: %1 | Done: %2 | Failed: %3 | Skipped: %4",
    "✗": "✗",
    '暂无任务\n\n请点击侧边栏顶部的\u201c+\u201d按钮添加任务':
    'No tasks yet.\n\nClick the "+" button at the top of the sidebar to add a task',
    "已加载模块": "Loaded Modules",
    "拖拽模块卡片调整任务设置顺序。": "Drag module cards to reorder task settings.",
    "保存模块顺序": "Save Module Order",
    "设置：%1": "Settings: %1",
    "默认设置": "Default Settings",
    "保存默认设置": "Save Default Settings",
    "模块顺序已保存": "Module order saved",
    "模块默认设置已保存": "Module default settings saved",
    "最小化": "Minimize",
    "最大化": "Maximize",
    "关闭": "Close",
    "还原": "Restore",
    "版本 %1 - 作者: %2": "Version %1 - Author: %2",
    "任务将在当前文件夹完成后暂停": "Pausing after current folder finishes",
    "任务继续执行": "Task resumed",
    "任务启动中...": "Task starting...",
    "任务 [%1] 开始执行": "Task [%1] started",
    "[LogSave]  启用额外日志保存 -> %1": "[LogSave] Additional log save enabled -> %1",
    "找到 %1 个文件夹": "Found %1 folder(s)",
    "任务被中断": "Task interrupted",
    "任务被用户中断": "Task interrupted by user",
    "任务完成": "Task completed",
    "任务 [%1] 执行完成": "Task [%1] completed",
    "任务执行失败: %1": "Task failed: %1",
    "错误: %1": "Error: %1",
    "[LogSave] 无法创建额外日志目录 %1: %2":
    "[LogSave] Cannot create log directory %1: %2",
    "任务 '%1' 已进入循环倒计时": "Task '%1' entered loop countdown",
    "任务 '%1' 无法启动循环": "Task '%1' cannot start loop",
    "单次任务 '%1' 已开始": "One-time task '%1' started",
    "暂停请求已发出": "Pause request issued",
    "当前无法暂停": "Cannot pause right now",
    "任务已继续执行": "Task resumed",
    "当前无法继续": "Cannot resume right now",
    "已取消暂停, 任务继续运行": "Pause cancelled, task continues",
    "当前无法取消暂停": "Cannot cancel pause right now",
    "循环任务 '%1' 已停止": "Loop task '%1' stopped",
    "确定要强制停止任务 '%1' 吗？\n当前模块将被立即中止。":
    "Force stop task '%1'?\nCurrent module will be aborted immediately.",
    "正在停止任务...": "Stopping task...",
    '此时间作为全局默认值，每个任务可在自身设置中勾选"使用全局设置"来引用此处':
    "This is the global default. Each task can reference it by checking 'Use global settings'.",
    "全局定时时间 (秒):": "Global schedule (seconds):",
    "任务管理": "Task Management",
    "文件列表留存上限:": "File list retention limit:",
    "0 = 不限制": "0 = unlimited",
    "运行日志最大行数:": "Max log lines:",
    "超过此上限时自动清理最早的已完成任务；单个任务的文件夹列表也会在每次运行开始时裁剪到此上限。运行日志超过最大行数时自动删除最早的内容":
    "Auto-clean oldest completed tasks beyond this limit; folder list per task is also trimmed at each run start. Oldest log entries are auto-deleted when exceeding max lines.",
    "循环运行中": "Running in loop",
    "循环运行": "Loop",
    "单次运行": "Once",
    "暂停": "Pause",
    "继续": "Resume",
    "进行中": "In progress",
    " (+)": " (+)",
    " (-)": " (-)",
    "本次不执行": "Skip this run",
    "▶ 立即执行": "▶ Run Now",
    "⏳ 启动中...": "⏳ Starting...",
    "Ⅱ 取消暂停": "Ⅱ Cancel Pause",
    "⏹ 停止中...": "⏹ Stopping...",
    "已请求暂停, 当前模块完成后生效":
    "Pause requested, effective after current module finishes",
    "已取消暂停, 继续运行": "Pause cancelled, continuing",
    "当前模块完成, 任务暂停": "Current module done, task paused",
    "任务被强制中止": "Task forcefully aborted",
    "任务被用户强制中止": "Task forcefully aborted by user",
    "默认组": "Default Group",
    "执行": "Run",
    "开始循环": "Start Loop",
    "停止循环": "Stop Loop",
    "改名": "Rename",
    "移动到组": "Move to Group",
    "创建副本": "Duplicate",
    "重命名任务": "Rename Task",
    "任务名称:": "Task name:",
    "重命名失败": "Rename failed",
    "任务名称 '%1' 已存在": "Task name '%1' already exists",
    "重命名组": "Rename Group",
    "组名:": "Group name:",
    "新建组": "New Group",
    "新组": "New Group",
    "删除组": "Delete Group",
    "确定要删除组 '%1' 吗？组内任务将移至默认组。":
    "Delete group '%1'? Tasks inside will be moved to the default group.",
    "在此组新建任务": "New Task in This Group",
    "上移一组": "Move Group Up",
    "下移一组": "Move Group Down",
    "创建新组": "Create New Group",
    "▶ 再次运行": "▶ Run Again",
    "▶ 重试": "▶ Retry",
    "名称:": "Name:",
    "模式:": "Mode:",
    "循环时间:": "Loop interval:",
    "无限制": "Unlimited",
    "⚙️ 处理": "⚙️ Process",
    "📦 %1": "📦 %1",
}

ZH_TRANSLATIONS = {k: k for k in EN_TRANSLATIONS.keys()}


def run_lupdate():
    print("==> Running lupdate ...")
    py_files = [str(p) for p in (BASE / "src").rglob("*.py")]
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
    fill_ts(LOCALES / "app_zh.ts", ZH_TRANSLATIONS)
    fill_ts(LOCALES / "app_en.ts", EN_TRANSLATIONS)
    run_lrelease()
    print("\nDone! .qm files generated in", LOCALES)


if __name__ == "__main__":
    main()
