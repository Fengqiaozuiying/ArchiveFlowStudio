<?xml version='1.0' encoding='utf-8'?>
<TS version="2.1" language="en_US">
<context>
    <name>ContentWidget</name>
    <message>
        <location filename="../../gui/content/content_widget.py" line="118" />
        <location filename="../../gui/content/content_widget.py" line="298" />
        <source>暂无任务

请点击侧边栏顶部的"＋"按钮添加任务</source>
        <translation>No tasks yet.

Click the "+" button at the top of the sidebar to add a task</translation>
    </message>
</context>
<context>
    <name>DiskMetricRow</name>
    <message>
        <location filename="../../gui/sticky/sharing_view.py" line="357" />
        <source>%1 已用 / %2 总容量</source>
        <translation>%1 used / %2 total</translation>
    </message>
</context>
<context>
    <name>DrivesChart</name>
    <message>
        <location filename="../../gui/sticky/drives_view.py" line="189" />
        <source>未检测到硬盘</source>
        <translation>No hard drive detected</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/drives_view.py" line="278" />
        <source>剩余</source>
        <translation>Remaining</translation>
    </message>
</context>
<context>
    <name>HelpTab</name>
    <message>
        <location filename="../../gui/content/help_tab.py" line="107" />
        <location filename="../../gui/content/help_tab.py" line="465" />
        <source>操作文档</source>
        <translation>Documentation</translation>
    </message>
    <message>
        <source>💡 关于模块前置条件</source>
        <translation>💡 About module prerequisites</translation>
    </message>
    <message>
        <source>前置条件可分别要求前置模块无错误、所有匹配且达到时间阈值的文件均已尝试处理（处理结果不影响此条件），或检查模块结束后文件夹是否有新增或变更。多个条件同时勾选时必须全部满足。</source>
        <translation>Prerequisites can require the preceding module to finish without errors, every matching file that meets its time threshold to be attempted (regardless of outcome), or the folder to remain unchanged after the module finishes. All selected conditions must be met.</translation>
    </message>
    <message>
        <source>模块包包含可执行代码，会在应用进程内运行并拥有当前用户权限。应用不提供沙箱隔离，请仅安装来自可信来源的模块。</source>
        <translation>Module packages contain executable code and run in the application process with your current-user permissions. The app does not sandbox plugins. Install modules only from sources you trust.</translation>
    </message>
    <message>
        <source>六、局域网数据共享</source>
        <translation>6. LAN Data Sharing</translation>
    </message>
    <message>
        <source>启用后，本机每秒通过局域网发送 CPU、内存和所选硬盘数据。关闭发送时仍会继续接收其他电脑的数据。</source>
        <translation>When enabled, this computer broadcasts CPU, memory, and selected disk data to the LAN every second. Receiving from other computers continues when sending is off.</translation>
    </message>
    <message>
        <source>📋 开启步骤</source>
        <translation>📋 Setup</translation>
    </message>
    <message>
        <source>在悬浮窗「设置」页的「数据共享」中，为所有设备设置相同端口和至少 12 个字符的共享口令。</source>
        <translation>In the floating window's Settings page under Data Sharing, set the same port and a shared password of at least 12 characters on every computer.</translation>
    </message>
    <message>
        <source>启用数据共享后，本机数据会发送给使用相同口令的设备；可在悬浮窗的「信息共享」页面查看。</source>
        <translation>When sharing is enabled, this computer sends telemetry to devices using the same password. View it on the floating window's Information Sharing page.</translation>
    </message>
    <message>
        <source>设置保存后立即生效。请确认系统防火墙允许该端口的 UDP 广播与接收。</source>
        <translation>Settings apply immediately. Ensure the system firewall permits UDP broadcasts and reception on this port.</translation>
    </message>
    <message>
        <source>⚠️ 注意事项</source>
        <translation>⚠️ Note</translation>
    </message>
    <message>
        <source>共享口令用于加密和认证，明文保存在本机设置文件中，请勿分享该文件。</source>
        <translation>The shared password authenticates and encrypts the data. It is stored in plaintext in this computer's settings file; do not share that file.</translation>
    </message>
</context>
<context>
    <name>LanSharingService</name>
    <message>
        <location filename="../../network/lan_sharing.py" line="97" />
        <source>共享端口必须在 1024 到 65535 之间。</source>
        <translation>The sharing port must be between 1024 and 65535.</translation>
    </message>
    <message>
        <location filename="../../network/lan_sharing.py" line="99" />
        <source>共享口令至少需要 12 个字符。</source>
        <translation>The shared password must contain at least 12 characters.</translation>
    </message>
    <message>
        <location filename="../../network/lan_sharing.py" line="101" />
        <source>共享口令长度不能超过 1024 个字符。</source>
        <translation>The shared password cannot exceed 1024 characters.</translation>
    </message>
    <message>
        <location filename="../../network/lan_sharing.py" line="104" />
        <source>共享设置无效：%1</source>
        <translation>Invalid sharing settings: %1</translation>
    </message>
    <message>
        <location filename="../../network/lan_sharing.py" line="121" />
        <location filename="../../network/lan_sharing.py" line="152" />
        <source>正在接收，端口 %1</source>
        <translation>Receiving on port %1</translation>
    </message>
    <message>
        <location filename="../../network/lan_sharing.py" line="128" />
        <source>无法监听共享端口 %1：%2</source>
        <translation>Could not listen on sharing port %1: %2</translation>
    </message>
    <message>
        <location filename="../../network/lan_sharing.py" line="298" />
        <source>共享网络连接中断</source>
        <translation>The sharing network connection was interrupted</translation>
    </message>
</context>
<context>
    <name>Main</name>
    <message>
        <location filename="../../gui/application.py" line="151" />
        <source>程序已在运行</source>
        <translation>Already Running</translation>
    </message>
    <message>
        <location filename="../../gui/application.py" line="152" />
        <source>检测到该软件正在运行。
本程序不支持多开，请先关闭已运行的程序。</source>
        <translation>Another instance is already running.
Multiple instances are not supported. Please close the running instance first.</translation>
    </message>
    <message>
        <location filename="../../gui/application.py" line="160" />
        <source>无法创建单实例锁 (错误码: %1)。
如果程序确实未运行，请尝试删除残留的锁文件或重启电脑。</source>
        <translation>Cannot create single-instance lock (error code: %1).
If no instance is actually running, try deleting the residual lock file or restart your computer.</translation>
    </message>
    <message>
        <location filename="../../gui/application.py" line="166" />
        <source>启动失败</source>
        <translation>Startup Failed</translation>
    </message>
</context>
<context>
    <name>MainWindow</name>
    <message>
        <location filename="../../gui/main_window.py" line="333" />
        <location filename="../../gui/main_window.py" line="367" />
        <source>请保存当前任务后继续</source>
        <translation>Please save the current task first</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="347" />
        <source>就绪</source>
        <translation>Ready</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="506" />
        <source>任务 '%1' 已创建</source>
        <translation>Task '%1' created</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="691" />
        <source>任务 '%1' 已进入循环倒计时</source>
        <translation>Task '%1' entered loop countdown</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="695" />
        <source>任务 '%1' 无法启动循环</source>
        <translation>Task '%1' cannot start loop</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="706" />
        <source>单次任务 '%1' 已开始</source>
        <translation>One-time task '%1' started</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="526" />
        <source>任务 '%1': %2</source>
        <translation>Task '%1': %2</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="608" />
        <source>确认退出</source>
        <translation>Confirm Exit</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="609" />
        <source>还有 %1 个任务正在运行，
关闭窗口不会停止这些任务。

确定要退出吗？</source>
        <translation>%1 task(s) are still running.
Closing the window will not stop them.

Are you sure you want to exit?</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="710" />
        <source>任务 '%1' 配置无效或无法启动</source>
        <translation>Task '%1' is misconfigured or cannot start</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="717" />
        <source>暂停请求已发出</source>
        <translation>Pause request issued</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="720" />
        <source>当前无法暂停</source>
        <translation>Cannot pause right now</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="727" />
        <source>任务已继续执行</source>
        <translation>Task resumed</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="730" />
        <source>当前无法继续</source>
        <translation>Cannot resume right now</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="737" />
        <source>已取消暂停, 任务继续运行</source>
        <translation>Pause cancelled, task continues</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="740" />
        <source>当前无法取消暂停</source>
        <translation>Cannot cancel pause right now</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="751" />
        <source>循环任务 '%1' 已停止</source>
        <translation>Loop task '%1' stopped</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="763" />
        <source>确认停止</source>
        <translation>Confirm Stop</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="764" />
        <source>确定要强制停止任务 '%1' 吗？
当前模块将被立即中止。</source>
        <translation>Force stop task '%1'?
Current module will be aborted immediately.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="770" />
        <source>正在停止任务...</source>
        <translation>Stopping task...</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="773" />
        <source>任务当前无法停止</source>
        <translation>Task cannot be stopped right now</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1041" />
        <source>接收监听已启动，端口 %1</source>
        <translation>Listening for shared data on port %1</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1045" />
        <source>监听端口 %1 已启动；请设置共享口令以接收数据</source>
        <translation>Listening on port %1; set a shared password to receive data</translation>
    </message>
</context>
<context>
    <name>MessageDialog</name>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="105" />
        <location filename="../../gui/dialogs/message_dialog.py" line="305" />
        <source>详细信息:</source>
        <translation>Details:</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="139" />
        <location filename="../../gui/dialogs/message_dialog.py" line="301" />
        <source>确定</source>
        <translation>OK</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="144" />
        <location filename="../../gui/dialogs/message_dialog.py" line="302" />
        <source>取消</source>
        <translation>Cancel</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="150" />
        <location filename="../../gui/dialogs/message_dialog.py" line="303" />
        <source>是</source>
        <translation>Yes</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="156" />
        <location filename="../../gui/dialogs/message_dialog.py" line="304" />
        <source>否</source>
        <translation>No</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="234" />
        <location filename="../../gui/dialogs/message_dialog.py" line="241" />
        <source>提示</source>
        <translation>Hint</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="235" />
        <source>警告</source>
        <translation>Warning</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="236" />
        <source>错误</source>
        <translation>Error</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="237" />
        <source>询问</source>
        <translation>Question</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/message_dialog.py" line="238" />
        <source>成功</source>
        <translation>Success</translation>
    </message>
</context>
<context>
    <name>ModuleDefaultsPage</name>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="734" />
        <source>模块默认配置</source>
        <translation>Module Default Config</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="738" />
        <source>以下为已加载模块的默认配置，新建任务时会自动加载这些值。修改后点击保存生效。</source>
        <translation>Default configurations for loaded modules below. These values are auto-loaded when creating new tasks. Click Save to apply changes.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="758" />
        <source>保存默认配置</source>
        <translation>Save Default Config</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="780" />
        <source>暂无已加载模块，请先在「编辑模块」页添加。</source>
        <translation>No modules loaded yet. Please add modules on the "Edit Modules" page first.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="882" />
        <source>保存模块默认配置需要身份验证。</source>
        <translation>Authentication required to save module default config.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="905" />
        <source>成功</source>
        <translation>Success</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="906" />
        <source>已保存 %1 个模块的默认配置。</source>
        <translation>Saved default config for %1 module(s).</translation>
    </message>
</context>
<context>
    <name>ModuleEditPage</name>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="189" />
        <source>保存模块设置</source>
        <translation>Save Module Settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="222" />
        <source>所有模块</source>
        <translation>All Modules</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="230" />
        <source>模块信息</source>
        <translation>Module Info</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="279" />
        <source>已加载（执行顺序）</source>
        <translation>Loaded (execution order)</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="388" />
        <source>选中左侧的模块查看详情</source>
        <translation>Select a module on the left to view details</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="395" />
        <source>名称: %1</source>
        <translation>Name: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="396" />
        <source>显示名: %1</source>
        <translation>Display name: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="397" />
        <source>版本: v%1</source>
        <translation>Version: v%1</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="399" />
        <source>作者: %1</source>
        <translation>Author: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="405" />
        <source>★ 用户安装模块</source>
        <translation>★ User-installed module</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="407" />
        <source>安装时间: %1</source>
        <translation>Installed: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="478" />
        <source>保存模块设置需要身份验证。</source>
        <translation>Authentication required to save module settings.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="487" />
        <location filename="../../gui/content/modules_tab.py" line="676" />
        <location filename="../../gui/content/modules_tab.py" line="680" />
        <source>提示</source>
        <translation>Hint</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="487" />
        <source>模块设置未变更。</source>
        <translation>Module settings unchanged.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="500" />
        <source>无法保存</source>
        <translation>Cannot Save</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="501" />
        <source>存在正在运行或倒计时中的任务，请先停止所有任务后再保存模块设置。</source>
        <translation>There are running or countdown tasks. Please stop all tasks before saving module settings.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="511" />
        <source>确认移除模块</source>
        <translation>Confirm Remove Module</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="513" />
        <source>以下模块将被移除：
  %1

此操作将使得所有任务移除该模块的配置，重新加载也无法恢复。
是否继续？</source>
        <comment>
  </comment>
        <translation>The following modules will be removed:
  %1

This will remove the module config from all tasks and cannot be undone even by reloading.
Continue?</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="523" />
        <source>再次确认</source>
        <translation>Please Confirm Again</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="524" />
        <source>移除后该模块的配置将永久丢失。
确定要继续吗？</source>
        <translation>The module config will be permanently lost after removal.
Are you sure you want to continue?</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="535" />
        <location filename="../../gui/content/modules_tab.py" line="694" />
        <source>成功</source>
        <translation>Success</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="536" />
        <source>模块设置已保存，新的配置将在下次打开任务设置时生效。</source>
        <translation>Module settings saved. The new config will take effect the next time you open task settings.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="608" />
        <source>安装模块需要身份验证。</source>
        <translation>Authentication required to install module.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="614" />
        <source>选择模块安装包</source>
        <translation>Select Module Package</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="615" />
        <source>模块安装包 (*.ygtpkg);;所有文件 (*)</source>
        <translation>Module Install Package (*.ygtpkg);;All Files (*)</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="621" />
        <source>信任插件代码</source>
        <translation>Trust Plugin Code</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="623" />
        <source>该模块包包含可执行代码。安装验证时会在本进程中执行，之后运行模块时也会以当前用户权限运行，可访问本机文件、网络和应用数据。

请仅安装来自可信来源的模块。是否继续？</source>
        <translation>This module package contains executable code. It runs in this process during installation checks and later with your current-user permissions, with access to local files, the network, and app data.

Install modules only from sources you trust. Continue?</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="652" />
        <source>安装成功</source>
        <translation>Installation successful</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="659" />
        <source>安装失败</source>
        <translation>Installation failed</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="651" />
        <source>安装成功。</source>
        <translation>Installation successful.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="199" />
        <source>安装模块</source>
        <translation>Install Module</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="203" />
        <source>卸载模块</source>
        <translation>Uninstall Module</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="666" />
        <source>卸载模块需要身份验证。</source>
        <translation>Authentication required to uninstall module.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="676" />
        <source>内置模块无法卸载。</source>
        <translation>Built-in modules cannot be uninstalled.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="681" />
        <source>该模块当前已加载，请先移除以卸载。</source>
        <translation>This module is currently loaded. Please remove it from the loaded list first.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="686" />
        <source>确认卸载</source>
        <translation>Confirm Uninstall</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="687" />
        <source>确定要卸载模块「%1」吗？此操作不可恢复。</source>
        <translation>Uninstall module "%1"? This action cannot be undone.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="694" />
        <source>模块已卸载。</source>
        <translation>Module uninstalled.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="701" />
        <source>失败</source>
        <translation>Failed</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="701" />
        <source>卸载失败。</source>
        <translation>Uninstall failed.</translation>
    </message>
    <message>
        <source>模块包包含可执行代码；安装前请确认其来源可信。</source>
        <translation>This package contains executable code. Confirm that its source is trustworthy before installing.</translation>
    </message>
    <message>
        <source>安装文件不存在。</source>
        <translation>Installation file does not exist.</translation>
    </message>
    <message>
        <source>仅支持 .ygtpkg 格式的安装包。</source>
        <translation>Only .ygtpkg packages are supported.</translation>
    </message>
    <message>
        <source>模块安装目录无效。</source>
        <translation>Invalid module installation directory.</translation>
    </message>
    <message>
        <source>模块注册表路径无效。</source>
        <translation>Invalid module registry path.</translation>
    </message>
    <message>
        <source>临时安装路径无效。</source>
        <translation>Invalid temporary installation path.</translation>
    </message>
    <message>
        <source>安装包文件已损坏或无效。</source>
        <translation>The package file is corrupted or invalid.</translation>
    </message>
    <message>
        <source>安装包中的 manifest 路径无效。</source>
        <translation>Invalid manifest path in package.</translation>
    </message>
    <message>
        <source>安装包缺少 manifest.json。</source>
        <translation>The package is missing manifest.json.</translation>
    </message>
    <message>
        <source>manifest.json 无效。</source>
        <translation>manifest.json is invalid.</translation>
    </message>
    <message>
        <source>manifest.json 必须包含有效的 module 对象。</source>
        <translation>manifest.json must contain a valid module object.</translation>
    </message>
    <message>
        <source>manifest.json 中的 module.name 无效。</source>
        <translation>manifest.json contains an invalid module.name.</translation>
    </message>
    <message>
        <source>manifest.json 中的 entry_dir 无效。</source>
        <translation>manifest.json contains an invalid entry_dir.</translation>
    </message>
    <message>
        <source>manifest.json 中的 entry_dir 必须与 module.name 一致。</source>
        <translation>manifest.json entry_dir must match module.name.</translation>
    </message>
    <message>
        <source>安装包中未找到有效的模块源码。</source>
        <translation>The package does not contain valid module source.</translation>
    </message>
    <message>
        <source>模块缺少 __init__.py 或 main.py。</source>
        <translation>The module is missing __init__.py or main.py.</translation>
    </message>
    <message>
        <source>模块安装目标路径无效。</source>
        <translation>Invalid module installation target path.</translation>
    </message>
    <message>
        <source>模块备份路径无效。</source>
        <translation>Invalid module backup path.</translation>
    </message>
    <message>
        <source>无法加载模块入口。</source>
        <translation>Unable to load module entry point.</translation>
    </message>
    <message>
        <source>模块必须定义有效的 MODULE，且其名称必须与 manifest.module.name 一致。</source>
        <translation>The module must define a valid MODULE whose name matches manifest.module.name.</translation>
    </message>
    <message>
        <source>安装失败: %1</source>
        <translation>Installation failed: %1</translation>
    </message>
    <message>
        <source>不安全的压缩包路径: %1</source>
        <translation>Unsafe archive path: %1</translation>
    </message>
    <message>
        <source>压缩包包含符号链接: %1</source>
        <translation>Archive contains a symbolic link: %1</translation>
    </message>
    <message>
        <source>压缩包路径超出目标目录: %1</source>
        <translation>Archive path escapes the destination: %1</translation>
    </message>
    <message>
        <source>依赖安装目录无效: %1</source>
        <translation>Invalid dependency installation directory: %1</translation>
    </message>
    <message>
        <source>wheel 路径无效: %1</source>
        <translation>Invalid wheel path: %1</translation>
    </message>
    <message>
        <source>wheel 安装路径无效: %1</source>
        <translation>Invalid wheel installation path: %1</translation>
    </message>
    <message>
        <source>模块导入失败: %1</source>
        <translation>Module import failed: %1</translation>
    </message>
    <message>
        <source>模块 %1 安装成功。</source>
        <translation>Module %1 installed successfully.</translation>
    </message>
    <message>
        <source>模块 %1 安装成功。已安装依赖：%2 个，跳过：%3 个。</source>
        <translation>Module %1 installed successfully. Dependencies installed: %2; skipped: %3.</translation>
    </message>
</context>
<context>
    <name>ModuleHomePage</name>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="59" />
        <source>已加载模块</source>
        <translation>Loaded Modules</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="60" />
        <source>以下显示当前已启用的模块，编辑/管理请切换到「编辑模块」页。</source>
        <translation>Enabled modules are shown below. Switch to the "Edit Modules" page to manage them.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="107" />
        <source>暂无可显示的模块，请在「编辑模块」页添加。</source>
        <translation>No modules to display. Please add modules on the "Edit Modules" page.</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="147" />
        <source>作者: %1</source>
        <translation>Author: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/modules_tab.py" line="150" />
        <source>设置: %1</source>
        <translation>Settings: %1</translation>
    </message>
</context>
<context>
    <name>NavColumn</name>
    <message>
        <location filename="../../gui/navigation/nav_column.py" line="44" />
        <location filename="../../gui/navigation/nav_column.py" line="132" />
        <source>主页</source>
        <translation>Home</translation>
    </message>
    <message>
        <location filename="../../gui/navigation/nav_column.py" line="49" />
        <location filename="../../gui/navigation/nav_column.py" line="133" />
        <source>任务</source>
        <translation>Tasks</translation>
    </message>
    <message>
        <location filename="../../gui/navigation/nav_column.py" line="53" />
        <location filename="../../gui/navigation/nav_column.py" line="134" />
        <source>模块</source>
        <translation>Modules</translation>
    </message>
    <message>
        <location filename="../../gui/navigation/nav_column.py" line="57" />
        <location filename="../../gui/navigation/nav_column.py" line="136" />
        <source>信息</source>
        <translation>Info</translation>
    </message>
    <message>
        <location filename="../../gui/navigation/nav_column.py" line="63" />
        <location filename="../../gui/navigation/nav_column.py" line="135" />
        <source>设置</source>
        <translation>Settings</translation>
    </message>
</context>
<context>
    <name>OverviewTab</name>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="534" />
        <location filename="../../gui/content/overview_tab.py" line="810" />
        <source>任务总览</source>
        <translation>Task Overview</translation>
    </message>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="541" />
        <source>总任务数</source>
        <translation>Total Tasks</translation>
    </message>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="545" />
        <source>运行中</source>
        <translation>Running</translation>
    </message>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="549" />
        <source>倒计时中</source>
        <translation>Countdown</translation>
    </message>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="553" />
        <source>就绪 / 空闲</source>
        <translation>Ready / Idle</translation>
    </message>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="565" />
        <source>活跃任务</source>
        <translation>Active Tasks</translation>
    </message>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="596" />
        <location filename="../../gui/content/overview_tab.py" line="811" />
        <source>暂无任务，请点击左侧「任务」按钮创建</source>
        <translation>No tasks yet. Click the "Tasks" button on the left to create one.</translation>
    </message>
    <message>
        <location filename="../../gui/content/overview_tab.py" line="729" />
        <source>所有任务均处于空闲状态</source>
        <translation>All tasks are idle</translation>
    </message>
</context>
<context>
    <name>PasswordDialog</name>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="20" />
        <source>身份验证</source>
        <translation>Authentication</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="32" />
        <source>🔒 密码管控已启用</source>
        <translation>🔒 Password protection enabled</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="36" />
        <source>启用密码管控，密码请询问管理员。</source>
        <translation>Password protection is enabled. Ask your administrator for the password.</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="48" />
        <source>请输入密码</source>
        <translation>Enter password</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="56" />
        <source>取消</source>
        <translation>Cancel</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="61" />
        <source>确认</source>
        <translation>OK</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="77" />
        <source>密码错误</source>
        <translation>Wrong password</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/password_dialog.py" line="77" />
        <source>密码不正确，请重新输入。</source>
        <translation>Incorrect password, please try again.</translation>
    </message>
</context>
<context>
    <name>SettingsTab</name>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="92" />
        <location filename="../../gui/content/settings_tab.py" line="164" />
        <location filename="../../gui/content/settings_tab.py" line="864" />
        <source>将鼠标悬停在设置项上方以获取提示</source>
        <translation>Hover over settings for hints</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="181" />
        <location filename="../../gui/content/settings_tab.py" line="865" />
        <source>保存设置</source>
        <translation>Save Settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="201" />
        <location filename="../../gui/content/settings_tab.py" line="868" />
        <source>主题设置</source>
        <translation>Theme Settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="208" />
        <location filename="../../gui/content/settings_tab.py" line="869" />
        <source>主题模式:</source>
        <translation>Theme mode:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="212" />
        <location filename="../../gui/content/settings_tab.py" line="220" />
        <source>选择界面主题样式。跟随系统会自动读取 Windows 当前的浅色/深色设置。</source>
        <translation>Select the interface theme. Follow System reads the current Windows light/dark setting automatically.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="222" />
        <location filename="../../gui/content/settings_tab.py" line="870" />
        <source>主题颜色:</source>
        <translation>Theme color:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="225" />
        <location filename="../../gui/content/settings_tab.py" line="233" />
        <source>选择强调色；选择“无”时使用标准浅色或深色配色。</source>
        <translation>Choose an accent color, or use the standard light/dark palette with None.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="236" />
        <location filename="../../gui/content/settings_tab.py" line="875" />
        <source>侧边栏显示 GIF Logo</source>
        <translation>Show GIF logo in sidebar</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="241" />
        <source>勾选后主窗口侧边栏右下角将显示 Yingest 品牌 GIF Logo。悬浮窗口的 Logo 始终显示。</source>
        <translation>When enabled, the Yingest brand GIF logo will appear at the bottom-right of the main window sidebar. The floating window logo is always shown.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="247" />
        <source>跟随系统</source>
        <translation>Follow System</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="248" />
        <source>浅色 (Light)</source>
        <translation>Light</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="249" />
        <source>深色 (Dark)</source>
        <translation>Dark</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="254" />
        <source>无</source>
        <translation>None</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="255" />
        <source>绛红</source>
        <translation>Garnet</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="256" />
        <source>珊瑚</source>
        <translation>Coral</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="257" />
        <source>琥珀</source>
        <translation>Amber</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="258" />
        <source>苔绿</source>
        <translation>Moss</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="259" />
        <source>青岚</source>
        <translation>Ying</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="281" />
        <location filename="../../gui/content/settings_tab.py" line="877" />
        <location filename="../../gui/content/settings_tab.py" line="911" />
        <source>启动设置</source>
        <translation>Startup Settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="288" />
        <location filename="../../gui/content/settings_tab.py" line="878" />
        <source>打开软件时进入:</source>
        <translation>Open at startup:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="292" />
        <location filename="../../gui/content/settings_tab.py" line="308" />
        <source>决定软件启动时默认打开哪个页面。选择「上次打开的页面」会自动记住并恢复上一次关闭前停留的页面。</source>
        <translation>Decides which page opens by default at startup. "Last opened page" automatically remembers and restores the page you were on before closing.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="296" />
        <location filename="../../gui/content/settings_tab.py" line="879" />
        <source>上次打开的页面</source>
        <translation>Last opened page</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="297" />
        <location filename="../../gui/content/settings_tab.py" line="880" />
        <source>主页 - 总览</source>
        <translation>Home - Overview</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="298" />
        <location filename="../../gui/content/settings_tab.py" line="881" />
        <source>主页 - 统计</source>
        <translation>Home - Statistics</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="299" />
        <location filename="../../gui/content/settings_tab.py" line="882" />
        <source>信息 - 关于</source>
        <translation>Info - About</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="300" />
        <location filename="../../gui/content/settings_tab.py" line="883" />
        <source>信息 - 帮助</source>
        <translation>Info - Help</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="301" />
        <location filename="../../gui/content/settings_tab.py" line="884" />
        <source>任务界面</source>
        <translation>Tasks page</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="302" />
        <location filename="../../gui/content/settings_tab.py" line="885" />
        <source>模组界面</source>
        <translation>Modules page</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="303" />
        <location filename="../../gui/content/settings_tab.py" line="886" />
        <source>设置界面</source>
        <translation>Settings page</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="310" />
        <location filename="../../gui/content/settings_tab.py" line="887" />
        <location filename="../../gui/content/settings_tab.py" line="912" />
        <source>关闭按钮最小化到系统托盘</source>
        <translation>Minimize to system tray on close</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="314" />
        <source>勾选后点击窗口关闭按钮只会隐藏界面，软件继续在托盘后台运行。托盘右键菜单可随时打开主窗口或完全退出。</source>
        <translation>When enabled, clicking the window close button only hides the window; the app continues running in the tray. Right-click the tray icon to open the main window or fully exit.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="317" />
        <location filename="../../gui/content/settings_tab.py" line="913" />
        <source>打开软件后最小化到系统托盘</source>
        <translation>Minimize to system tray on startup</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="321" />
        <source>勾选后启动软件时主窗口不会显示，直接最小化到系统托盘后台运行。托盘右键菜单或双击托盘图标可随时打开主窗口。</source>
        <translation>When enabled, the main window will not appear on startup; the app minimizes directly to the system tray. Right-click or double-click the tray icon to open the main window.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="324" />
        <location filename="../../gui/content/settings_tab.py" line="914" />
        <source>打开软件后自动打开悬浮窗口</source>
        <translation>Open floating window automatically on startup</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="328" />
        <source>勾选后启动软件时自动显示悬浮窗口（系统仪表盘），无需手动点击标题栏的悬浮窗按钮。</source>
        <translation>When enabled, the floating window (system dashboard) opens automatically on startup without needing to click the floating window button on the title bar.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="330" />
        <location filename="../../gui/content/settings_tab.py" line="915" />
        <source>开机自动启动软件</source>
        <translation>Auto-start software on boot</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="335" />
        <source>勾选后 Windows 开机时将自动启动本软件（最小化到后台）。保存设置后生效，不需要管理员权限。</source>
        <translation>When enabled, this software will auto-start at Windows boot (minimized to background). Takes effect after saving. No admin privileges needed.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="340" />
        <location filename="../../gui/content/settings_tab.py" line="889" />
        <source>语言设置</source>
        <translation>Language Settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="347" />
        <location filename="../../gui/content/settings_tab.py" line="890" />
        <source>界面语言:</source>
        <translation>Interface language:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="350" />
        <location filename="../../gui/content/settings_tab.py" line="359" />
        <source>选择界面语言后，点击保存设置以应用。</source>
        <translation>Choose an interface language, then click Save Settings to apply it.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="354" />
        <location filename="../../gui/content/settings_tab.py" line="891" />
        <source>中文 (zh_cn)</source>
        <translation>中文 (zh_cn)</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="355" />
        <location filename="../../gui/content/settings_tab.py" line="892" />
        <source>English (en_us)</source>
        <translation>English (en_us)</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="364" />
        <location filename="../../gui/content/settings_tab.py" line="894" />
        <source>全局定时设置</source>
        <translation>Global Schedule Settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="394" />
        <location filename="../../gui/content/settings_tab.py" line="899" />
        <source>同时运行的任务数量:</source>
        <translation>Max concurrent tasks:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="398" />
        <location filename="../../gui/content/settings_tab.py" line="405" />
        <source>允许同时并行执行的任务数。超过此数量时新启动的任务将进入队列等待前序任务完成后自动执行。默认 1（单任务串行）。</source>
        <translation>Number of tasks allowed to run in parallel. New tasks beyond this limit will enter a queue and run automatically after previous ones finish. Default: 1 (serial execution).</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="425" />
        <location filename="../../gui/content/settings_tab.py" line="433" />
        <source>运行日志超过最大行数时自动删除最早的内容，防止日志文件无限增长。范围 50 ~ 50000 行。</source>
        <translation>Automatically deletes the oldest entries when the log exceeds max lines to prevent unbounded growth. Range: 50 ~ 50000 lines.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="476" />
        <source>总览任务排序:</source>
        <translation>Overview task sorting:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="479" />
        <location filename="../../gui/content/settings_tab.py" line="490" />
        <source>总览界面中任务条目的排序方式。固定排序，并随任务状态自动更新。</source>
        <translation>How task entries are sorted in the overview. The order is fixed and updates automatically as task status changes.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="723" />
        <source>设置文件格式无效。</source>
        <translation>The settings file format is invalid.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="501" />
        <location filename="../../gui/content/settings_tab.py" line="904" />
        <source>高级设置</source>
        <translation>Advanced</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="371" />
        <location filename="../../gui/content/settings_tab.py" line="895" />
        <source>全局定时时间 (秒):</source>
        <translation>Global schedule (seconds):</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="375" />
        <location filename="../../gui/content/settings_tab.py" line="382" />
        <source>此时间作为全局默认值，每个任务可在自身设置中勾选"使用全局设置"来引用此处的时间。范围 60 ~ 86400 秒。</source>
        <translation>This is the global default. Each task can check "Use global settings" in its own settings to reference this value. Range: 60 ~ 86400 seconds.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="387" />
        <location filename="../../gui/content/settings_tab.py" line="898" />
        <location filename="../../gui/content/settings_tab.py" line="917" />
        <source>任务管理</source>
        <translation>Task Management</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="407" />
        <location filename="../../gui/content/settings_tab.py" line="900" />
        <source>文件列表留存上限:</source>
        <translation>File list retention limit:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="411" />
        <location filename="../../gui/content/settings_tab.py" line="419" />
        <source>超过此上限时自动清理最早的已完成任务；单个任务的文件夹列表也会在每次运行开始时裁剪到此上限。0 表示不限制。</source>
        <translation>Auto-clean oldest completed tasks beyond this limit; each task's folder list is also trimmed to this limit at each run start. 0 means unlimited.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="415" />
        <location filename="../../gui/content/settings_tab.py" line="901" />
        <source>0 = 不限制</source>
        <translation>0 = unlimited</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="421" />
        <location filename="../../gui/content/settings_tab.py" line="902" />
        <source>运行日志最大行数:</source>
        <translation>Max log lines:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="157" />
        <location filename="../../gui/content/settings_tab.py" line="866" />
        <source>提示</source>
        <translation>Hint</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="435" />
        <location filename="../../gui/content/settings_tab.py" line="918" />
        <source>日志保存目录:</source>
        <translation>Log save directory:</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="439" />
        <location filename="../../gui/content/settings_tab.py" line="473" />
        <source>指定软件所有运行日志的保存位置（包括全局日志和各任务日志）。
留空则使用软件同目录下的 Logs/ 文件夹。修改后立即生效。</source>
        <translation>Specifies where all runtime logs are saved (global + per-task). Leave empty to use the Logs/ folder next to the app. Takes effect immediately.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="444" />
        <location filename="../../gui/content/settings_tab.py" line="919" />
        <source>默认（软件同目录 Logs/）</source>
        <translation>Default (Logs/ next to app)</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="495" />
        <source>选择日志保存目录</source>
        <translation>Select Log Save Directory</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="508" />
        <location filename="../../gui/content/settings_tab.py" line="905" />
        <source>启用 Debug 模式 (记录用户操作到日志)</source>
        <translation>Enable Debug mode (log user operations to file)</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="513" />
        <source>开启后，程序将自动记录你的关键操作到日志文件，例如：主题/语言切换、任务创建/删除/编辑、手动触发任务、定时自动触发、设置变更等。

用于排查问题时追踪软件行为。保存设置后立即生效，无需重启。</source>
        <translation>When enabled, the app will automatically log your key operations to file, e.g.: theme/language switch, task create/delete/edit, manual trigger, scheduled auto-trigger, setting changes, etc.

Used to track app behavior for troubleshooting. Takes effect immediately after saving, no restart needed.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="516" />
        <location filename="../../gui/content/settings_tab.py" line="906" />
        <source>启用密码管控 (所有保存操作需输入密码)</source>
        <translation>Enable password protection (password required for all save operations)</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="521" />
        <source>启用密码管控后，所有涉及数据写入的操作（全局设置保存、任务保存、模块保存/安装/卸载等）都需要输入管理员密码。

密码请询问管理员。保存设置后立即生效。</source>
        <translation>When enabled, an admin password is required for all write operations (global settings save, task save, module install/uninstall, etc.).

Ask your administrator for the password. Takes effect immediately after saving.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="526" />
        <location filename="../../gui/content/settings_tab.py" line="909" />
        <source>💡 开启后立即生效，关闭后也立即停止记录。日志保存到程序 Logs 目录下的主日志文件中，标记为 [OP] 前缀。</source>
        <translation>💡 Takes effect immediately on enable, stops recording immediately on disable. Logs are saved to the main log file in the app's Logs directory, marked with [OP] prefix.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="652" />
        <source>保存全局设置需要身份验证。</source>
        <translation>Authentication required to save global settings.</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="752" />
        <source>应用主题</source>
        <translation>Apply Theme</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="753" />
        <source>主题切换可能耗时较长，是否立即生效？

• 立即使用 — 应用新主题（可能卡顿几秒）
• 下次开启生效 — 下次启动时自动应用</source>
        <translation>Theme switching may take a while. Apply now?

• Apply Now — Apply the new theme (may freeze for a few seconds)
• Apply on Next Launch — Auto-apply on next startup</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="780" />
        <location filename="../../gui/content/settings_tab.py" line="784" />
        <source>成功</source>
        <translation>Success</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="781" />
        <source>设置已保存
主题将在下次启动时生效</source>
        <translation>Settings saved
Theme will apply on next startup</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="784" />
        <source>设置已保存</source>
        <translation>Settings saved</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="787" />
        <source>错误</source>
        <translation>Error</translation>
    </message>
    <message>
        <location filename="../../gui/content/settings_tab.py" line="788" />
        <source>保存失败: %1</source>
        <translation>Failed to save: %1</translation>
    </message>
</context>
<context>
    <name>SharingView</name>
    <message>
        <location filename="../../gui/sticky/sharing_view.py" line="77" />
        <location filename="../../gui/sticky/sharing_view.py" line="108" />
        <source>无共享数据</source>
        <translation>No shared data</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sharing_view.py" line="91" />
        <location filename="../../gui/sticky/sharing_view.py" line="98" />
        <location filename="../../gui/sticky/sharing_view.py" line="109" />
        <source>CPU</source>
        <translation>CPU</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sharing_view.py" line="92" />
        <location filename="../../gui/sticky/sharing_view.py" line="110" />
        <source>内存</source>
        <translation>Memory</translation>
    </message>
</context>
<context>
    <name>SidebarWidget</name>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="329" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1166" />
        <source>总览</source>
        <translation>Overview</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="399" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1185" />
        <source>帮助</source>
        <translation>Help</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="347" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1173" />
        <source>主题</source>
        <translation>Theme</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="352" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1175" />
        <source>语言</source>
        <translation>Language</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="355" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1176" />
        <source>定时</source>
        <translation>Schedule</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="829" />
        <source>立即运行</source>
        <translation>Run Now</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="835" />
        <source>立即停止</source>
        <translation>Stop Now</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="841" />
        <source>上移一行</source>
        <translation>Move Up</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="844" />
        <source>下移一行</source>
        <translation>Move Down</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="861" />
        <source>重命名</source>
        <translation>Rename</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="863" />
        <source>删除任务</source>
        <translation>Delete Task</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1191" />
        <source>模块总览</source>
        <translation>Module Overview</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="620" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="851" />
        <source>默认组</source>
        <translation>Default Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="332" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1167" />
        <source>统计</source>
        <translation>Statistics</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="349" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1174" />
        <source>启动页</source>
        <translation>Startup Page</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="357" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1177" />
        <source>任务管理</source>
        <translation>Task Management</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="360" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1178" />
        <source>高级设置</source>
        <translation>Advanced</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="375" />
        <source>已加载模块</source>
        <translation>Loaded Modules</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="378" />
        <source>编辑模块</source>
        <translation>Edit Modules</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="381" />
        <source>默认设置</source>
        <translation>Default Settings</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="397" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1184" />
        <source>关于</source>
        <translation>About</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="670" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="672" />
        <source>新建任务%1</source>
        <translation>New Task %1</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="682" />
        <source>新建任务</source>
        <translation>New Task</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="690" />
        <source>任务名称已存在</source>
        <translation>Task name already exists</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="692" />
        <source>新建名称重复：%1</source>
        <translation>Duplicate name: %1</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="728" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="935" />
        <source>无法删除</source>
        <translation>Cannot Delete</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="729" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="936" />
        <source>任务 '%1' 正在运行，请先停止任务后再删除。</source>
        <translation>Task '%1' is running. Stop it first before deleting.</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="733" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="939" />
        <source>确认删除</source>
        <translation>Confirm Delete</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="734" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="940" />
        <source>确定要删除任务 '%1' 吗？</source>
        <translation>Are you sure you want to delete task '%1'?</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="773" />
        <source>以下任务正在运行，确定要强制停止吗？

%1</source>
        <translation>The following tasks are running. Force stop them?

%1</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="775" />
        <source>确认停止</source>
        <translation>Confirm Stop</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="832" />
        <source>开始循环</source>
        <translation>Start Loop</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="847" />
        <source>移动到组</source>
        <translation>Move to Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="862" />
        <source>创建副本</source>
        <translation>Duplicate</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="894" />
        <source>重命名任务</source>
        <translation>Rename Task</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="895" />
        <source>任务名称:</source>
        <translation>Task name:</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="907" />
        <source>重命名失败</source>
        <translation>Rename failed</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="908" />
        <source>任务名称 '%1' 已存在</source>
        <translation>Task name '%1' already exists</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="950" />
        <source>重命名组</source>
        <translation>Rename Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="951" />
        <location filename="../../gui/sidebar/sidebar_widget.py" line="959" />
        <source>组名:</source>
        <translation>Group name:</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="958" />
        <source>新建组</source>
        <translation>New Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="960" />
        <source>新组</source>
        <translation>New Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="970" />
        <source>删除组</source>
        <translation>Delete Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="971" />
        <source>确定要删除组 '%1' 吗？组内任务将移至默认组。</source>
        <translation>Delete group '%1'? Tasks inside will be moved to the default group.</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1086" />
        <source>循环运行中</source>
        <translation>Running in loop</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/sidebar_widget.py" line="1087" />
        <source>循环运行</source>
        <translation>Loop</translation>
    </message>
</context>
<context>
    <name>SplashScreen</name>
    <message>
        <location filename="../../gui/splash_screen.py" line="164" />
        <source>Log Compression &amp; Cleanup Utility</source>
        <translation>Log Compression &amp; Cleanup Utility</translation>
    </message>
</context>
<context>
    <name>StatisticsTab</name>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="145" />
        <location filename="../../gui/content/statistics_tab.py" line="364" />
        <source>模块统计</source>
        <translation>Module Statistics</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="150" />
        <location filename="../../gui/content/statistics_tab.py" line="369" />
        <source>重置</source>
        <translation>Reset</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="156" />
        <location filename="../../gui/content/statistics_tab.py" line="370" />
        <source>删除记录</source>
        <translation>Delete Records</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="164" />
        <location filename="../../gui/content/statistics_tab.py" line="366" />
        <source>统计模块每次运行的成功/失败/跳过等数量。卸载模块后记录不会消失，可删除历史记录。已安装模块仅允许重置，未安装模块可删除记录。</source>
        <translation>Tracks per-run success/fail/skip counts for each module. Records persist after uninstall and can be deleted. Installed modules can only be reset; uninstalled modules can be deleted.</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="199" />
        <location filename="../../gui/content/statistics_tab.py" line="371" />
        <source>暂无统计数据</source>
        <translation>No statistics yet</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="307" />
        <source>将 %1 的统计数据清零</source>
        <translation>Reset all statistics for %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="308" />
        <source>模块未安装，无法重置。请使用「删除记录」移除。</source>
        <translation>Module not installed, cannot reset. Use "Delete Records" to remove.</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="312" />
        <source>删除 %1 的统计记录</source>
        <translation>Delete all statistics for %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/statistics_tab.py" line="313" />
        <source>模块正在使用中，无法删除记录。请先卸载模块。</source>
        <translation>Module is in use, cannot delete records. Please uninstall the module first.</translation>
    </message>
</context>
<context>
    <name>StatusBar</name>
    <message>
        <location filename="../../gui/status_bar.py" line="36" />
        <location filename="../../gui/status_bar.py" line="108" />
        <source>就绪</source>
        <translation>Ready</translation>
    </message>
    <message>
        <location filename="../../gui/status_bar.py" line="49" />
        <location filename="../../gui/status_bar.py" line="115" />
        <location filename="../../gui/status_bar.py" line="120" />
        <source>任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4</source>
        <translation>Tasks: %1 | Active: %2 -- Pending: %3 | Running: %4</translation>
    </message>
</context>
<context>
    <name>StickyNav</name>
    <message>
        <location filename="../../gui/sticky/sticky_nav.py" line="48" />
        <location filename="../../gui/sticky/sticky_nav.py" line="135" />
        <source>任务</source>
        <translation>Tasks</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_nav.py" line="53" />
        <location filename="../../gui/sticky/sticky_nav.py" line="134" />
        <source>性能</source>
        <translation>Performance</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_nav.py" line="57" />
        <location filename="../../gui/sticky/sticky_nav.py" line="136" />
        <source>硬盘</source>
        <translation>Disks</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_nav.py" line="62" />
        <location filename="../../gui/sticky/sticky_nav.py" line="137" />
        <source>信息共享</source>
        <translation>Information Sharing</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_nav.py" line="69" />
        <location filename="../../gui/sticky/sticky_nav.py" line="138" />
        <source>设置</source>
        <translation>Settings</translation>
    </message>
</context>
<context>
    <name>StickySettingsView</name>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="166" />
        <source>性能监控</source>
        <translation>Performance Monitor</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="168" />
        <source>硬盘(多选)</source>
        <translation>Disks (multi-select)</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="215" />
        <source>网卡(多选)</source>
        <translation>Network adapters (multi-select)</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="232" />
        <source>显示哪些硬盘</source>
        <translation>Which disks to show</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="152" />
        <source>任务面板</source>
        <translation>Task Panel</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="155" />
        <source>完成/终止任务保留时间</source>
        <translation>Retention time for completed/terminated tasks</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="158" />
        <source> 秒</source>
        <translation> sec</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="180" />
        <source>选择性能面板中硬盘指标的显示方式</source>
        <translation>Choose how disk metrics are displayed in the performance panel</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="191" />
        <source>容量</source>
        <translation>Capacity</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="192" />
        <source>读写速度</source>
        <translation>Read/write speed</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="193" />
        <source>运行占用</source>
        <translation>Disk busy time</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="206" />
        <source>容量=存储空间占用率, 速度=读写MB/s, 占用=磁盘忙碌时间%</source>
        <translation>Capacity = storage usage, speed = read/write MB/s, busy = disk active time (%)</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="230" />
        <source>硬盘容量</source>
        <translation>Disk capacity</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="242" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="729" />
        <source>数据共享</source>
        <translation>Data Sharing</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="247" />
        <source>迷你模式</source>
        <translation>Mini Mode</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="250" />
        <source>离开时透明度</source>
        <translation>Opacity when inactive</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="257" />
        <source>20% = 最低可见, 100% = 完全可见 (默认)</source>
        <translation>20% = barely visible, 100% = fully visible (default)</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="278" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="731" />
        <source>启用数据共享（发送本机数据）</source>
        <translation>Enable sharing (send this computer's data)</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="286" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="732" />
        <source>共享端口:</source>
        <translation>Sharing port:</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="300" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="733" />
        <source>本机名称:</source>
        <translation>Device name:</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="305" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="735" />
        <source>留空使用电脑名称</source>
        <translation>Leave blank to use the computer name</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="312" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="736" />
        <source>任务状态分享:</source>
        <translation>Share task status:</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="322" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="738" />
        <source>共享的硬盘:</source>
        <translation>Shared disk:</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="326" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="740" />
        <source>同𐓏硬盘容量</source>
        <translation>Same as 𐓏 Disk Capacity</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="343" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="741" />
        <source>共享口令:</source>
        <translation>Shared password:</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="350" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="743" />
        <source>所有电脑必须设置相同口令（至少 12 个字符）</source>
        <translation>Use the same password on all computers (at least 12 characters)</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="358" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="746" />
        <source>端口和口令必须与其他电脑一致；数据加密传输。口令明文保存在本机设置文件中，请勿分享该文件。设置保存后立即生效；关闭发送后仍保持接收。</source>
        <translation>Use the same port and password on all computers. Data is encrypted in transit. The password is stored in plaintext in this computer's settings file; do not share that file. Changes apply immediately; receiving continues when sending is disabled.</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="383" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="737" />
        <source>不共享</source>
        <translation>Do not share</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="410" />
        <location filename="../../gui/sticky/sticky_settings_view.py" line="428" />
        <source>共享口令至少需要 12 个字符。</source>
        <translation>The shared password must contain at least 12 characters.</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="492" />
        <source>无 IP</source>
        <translation>No IP</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="590" />
        <source>默认：系统盘</source>
        <translation>Default: system drive</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="596" />
        <source>✓ %d 个路径有效</source>
        <translation>✓ %d path(s) valid</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="599" />
        <source>✗ 所有路径不存在</source>
        <translation>✗ All paths do not exist</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_settings_view.py" line="603" />
        <source>⚠ %d/%d 路径有效</source>
        <translation>⚠ %d/%d path(s) valid</translation>
    </message>
</context>
<context>
    <name>StickyWindow</name>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="203" />
        <location filename="../../gui/sticky/sticky_window.py" line="345" />
        <source>任务状态总览</source>
        <translation>Task Status Overview</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="216" />
        <location filename="../../gui/sticky/sticky_window.py" line="556" />
        <source>迷你模式</source>
        <translation>Mini Mode</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="225" />
        <location filename="../../gui/sticky/sticky_window.py" line="528" />
        <source>打开主窗口</source>
        <translation>Open Main Window</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="235" />
        <location filename="../../gui/sticky/sticky_window.py" line="543" />
        <source>置顶</source>
        <translation>Always on Top</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="244" />
        <source>关闭</source>
        <translation>Close</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="346" />
        <source>系统实时性能</source>
        <translation>System Real-time Performance</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="347" />
        <source>硬盘容量监测</source>
        <translation>Disk Capacity Monitor</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="348" />
        <source>局域数据共享</source>
        <translation>LAN Data Sharing</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="349" />
        <source>悬浮窗设置</source>
        <translation>Floating Window Settings</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="524" />
        <source>主窗口已打开</source>
        <translation>Main window opened</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="538" />
        <source>取消置顶</source>
        <translation>Cancel Always on Top</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="539" />
        <source>迷你模式: 锁定置顶</source>
        <translation>Mini Mode: Always on Top locked</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="552" />
        <source>退出迷你模式</source>
        <translation>Exit Mini Mode</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="653" />
        <source>请先退出迷你模式</source>
        <translation>Please exit Mini Mode first</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/sticky_window.py" line="708" />
        <source>请先完成当前任务设置</source>
        <translation>Please finish the current task setup first</translation>
    </message>
</context>
<context>
    <name>SystemTrayIcon</name>
    <message>
        <location filename="../../gui/system_tray.py" line="73" />
        <location filename="../../gui/system_tray.py" line="172" />
        <source>打开 %1</source>
        <translation>Open %1</translation>
    </message>
    <message>
        <location filename="../../gui/system_tray.py" line="79" />
        <source>打开悬浮窗</source>
        <translation>Open Floating Window</translation>
    </message>
    <message>
        <location filename="../../gui/system_tray.py" line="85" />
        <location filename="../../gui/system_tray.py" line="173" />
        <source>退出程序</source>
        <translation>Exit Program</translation>
    </message>
    <message>
        <location filename="../../gui/system_tray.py" line="115" />
        <source>确认退出</source>
        <translation>Confirm Exit</translation>
    </message>
    <message>
        <location filename="../../gui/system_tray.py" line="117" />
        <source>还有 %1 个任务正在运行。

确定要退出 %2 吗？
退出后所有运行中的任务都将停止。</source>
        <translation>%1 task(s) are still running.

Exit %2?
All running tasks will be stopped.</translation>
    </message>
    <message>
        <location filename="../../gui/system_tray.py" line="160" />
        <location filename="../../gui/system_tray.py" line="163" />
        <source>共 %1 个任务</source>
        <translation>%1 task(s) total</translation>
    </message>
    <message>
        <location filename="../../gui/system_tray.py" line="164" />
        <source>无任务</source>
        <translation>No tasks</translation>
    </message>
</context>
<context>
    <name>TaskActionBar</name>
    <message>
        <location filename="../../gui/sidebar/task_action_bar.py" line="178" />
        <location filename="../../gui/sidebar/task_action_bar.py" line="307" />
        <source>新建</source>
        <translation>New</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_action_bar.py" line="183" />
        <location filename="../../gui/sidebar/task_action_bar.py" line="308" />
        <source>创建副本</source>
        <translation>Duplicate</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_action_bar.py" line="189" />
        <location filename="../../gui/sidebar/task_action_bar.py" line="309" />
        <source>删除</source>
        <translation>Delete</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_action_bar.py" line="303" />
        <source>组批量运行</source>
        <translation>Run Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_action_bar.py" line="157" />
        <location filename="../../gui/sidebar/task_action_bar.py" line="299" />
        <source>单次运行</source>
        <translation>Once</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_action_bar.py" line="163" />
        <location filename="../../gui/sidebar/task_action_bar.py" line="301" />
        <location filename="../../gui/sidebar/task_action_bar.py" line="305" />
        <source>循环运行</source>
        <translation>Loop</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_action_bar.py" line="171" />
        <location filename="../../gui/sidebar/task_action_bar.py" line="306" />
        <source>停止</source>
        <translation>Stop</translation>
    </message>
</context>
<context>
    <name>TaskFilesTab</name>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="262" />
        <location filename="../../gui/content/task_files_tab.py" line="757" />
        <source>清空文件列表</source>
        <translation>Clear File List</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="268" />
        <location filename="../../gui/content/task_files_tab.py" line="723" />
        <location filename="../../gui/content/task_files_tab.py" line="761" />
        <source>全部</source>
        <translation>All</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="269" />
        <location filename="../../gui/content/task_files_tab.py" line="395" />
        <location filename="../../gui/content/task_files_tab.py" line="734" />
        <location filename="../../gui/content/task_files_tab.py" line="762" />
        <source>等待中</source>
        <translation>Pending</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="270" />
        <location filename="../../gui/content/task_files_tab.py" line="736" />
        <location filename="../../gui/content/task_files_tab.py" line="763" />
        <source>进行中</source>
        <translation>In progress</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="271" />
        <location filename="../../gui/content/task_files_tab.py" line="738" />
        <location filename="../../gui/content/task_files_tab.py" line="764" />
        <source>已完成</source>
        <translation>Completed</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="272" />
        <location filename="../../gui/content/task_files_tab.py" line="740" />
        <location filename="../../gui/content/task_files_tab.py" line="765" />
        <source>错误</source>
        <translation>Error</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="275" />
        <source>筛选:</source>
        <translation>Filter:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="280" />
        <source>总计: 0 | 已完成: 0 | 失败: 0 | 跳过: 0</source>
        <translation>Total: 0 | Done: 0 | Failed: 0 | Skipped: 0</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="290" />
        <location filename="../../gui/content/task_files_tab.py" line="344" />
        <source>序号</source>
        <translation>#</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="291" />
        <location filename="../../gui/content/task_files_tab.py" line="344" />
        <source>文件夹名</source>
        <translation>Folder Name</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="292" />
        <location filename="../../gui/content/task_files_tab.py" line="344" />
        <source>修改时间</source>
        <translation>Modified</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="348" />
        <source> (+)</source>
        <translation> (+)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="350" />
        <source> (-)</source>
        <translation> (-)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="390" />
        <location filename="../../gui/content/task_files_tab.py" line="488" />
        <source>被跳过</source>
        <translation>Skipped</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="396" />
        <location filename="../../gui/content/task_files_tab.py" line="485" />
        <source>本次不执行</source>
        <translation>Skip this run</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="596" />
        <source>总计: %1 | 已完成: %2 | 失败: %3 | 跳过: %4</source>
        <translation>Total: %1 | Done: %2 | Failed: %3 | Skipped: %4</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="637" />
        <source>打开文件夹所在目录</source>
        <translation>Open Containing Folder</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="644" />
        <source>优先处理</source>
        <translation>Prioritize</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="648" />
        <source>处理前暂停</source>
        <translation>Pause Before Processing</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="655" />
        <source>恢复处理</source>
        <translation>Resume Processing</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="659" />
        <source>此次跳过</source>
        <translation>Skip This Time</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_files_tab.py" line="709" />
        <source>此次跳过，本次运行不处理该文件夹</source>
        <translation>Skipped this time; this folder will not be processed in this run.</translation>
    </message>
</context>
<context>
    <name>TaskGroupItem</name>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="511" />
        <source>重命名组</source>
        <translation>Rename Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="483" />
        <source>上移一组</source>
        <translation>Move Group Up</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="470" />
        <source>开始循环组</source>
        <translation>Start Group Loop</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="475" />
        <source>停止循环组</source>
        <translation>Stop Group Loop</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="489" />
        <source>下移一组</source>
        <translation>Move Group Down</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="495" />
        <source>组内排序</source>
        <translation>Sort Within Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="497" />
        <source>按任务名</source>
        <translation>By Task Name</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="498" />
        <source>按创建时间</source>
        <translation>By Creation Time</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="499" />
        <source>按状态</source>
        <translation>By Status</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="516" />
        <source>组内创建任务</source>
        <translation>New Task in Group</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="521" />
        <source>在下方创建新组</source>
        <translation>Create New Group Below</translation>
    </message>
    <message>
        <location filename="../../gui/sidebar/task_group_item.py" line="527" />
        <source>删除组</source>
        <translation>Delete Group</translation>
    </message>
</context>
<context>
    <name>TaskInfoPanel</name>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="226" />
        <source>状态: 就绪</source>
        <translation>Status: Ready</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="233" />
        <source>耗时: 00:00:00</source>
        <translation>Duration: 00:00:00</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="267" />
        <location filename="../../gui/content/task_info_panel.py" line="359" />
        <location filename="../../gui/content/task_info_panel.py" line="446" />
        <location filename="../../gui/content/task_info_panel.py" line="453" />
        <source>开始</source>
        <translation>Start</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="273" />
        <location filename="../../gui/content/task_info_panel.py" line="506" />
        <source>停止</source>
        <translation>Stop</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="366" />
        <source>立即执行</source>
        <translation>Run Now</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="373" />
        <source>队列中等待...</source>
        <translation>Waiting in queue...</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="379" />
        <source>启动中...</source>
        <translation>Starting...</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="385" />
        <source>暂停</source>
        <translation>Pause</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="401" />
        <source>取消暂停</source>
        <translation>Cancel Pause</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="418" />
        <source>继续</source>
        <translation>Resume</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="425" />
        <source>停止中...</source>
        <translation>Stopping...</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="432" />
        <source>再次运行</source>
        <translation>Run Again</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="439" />
        <source>重试</source>
        <translation>Retry</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="303" />
        <source>状态: %1</source>
        <translation>Status: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="493" />
        <source>耗时: --:--:--</source>
        <translation>Duration: --:--:--</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="500" />
        <source>倒计时: %1</source>
        <translation>Countdown: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_info_panel.py" line="503" />
        <source>耗时: %1</source>
        <translation>Duration: %1</translation>
    </message>
</context>
<context>
    <name>TaskLogsTab</name>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="74" />
        <source>清空</source>
        <translation>Clear</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="78" />
        <location filename="../../gui/content/task_logs_tab.py" line="168" />
        <source>保存日志</source>
        <translation>Save Log</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="84" />
        <location filename="../../gui/content/task_logs_tab.py" line="158" />
        <location filename="../../gui/content/task_logs_tab.py" line="182" />
        <source>行数: %1</source>
        <translation>Lines: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="169" />
        <source>文本文件 (*.txt);;所有文件 (*.*)</source>
        <translation>Text Files (*.txt);;All Files (*.*)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="174" />
        <source>成功</source>
        <translation>Success</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="175" />
        <source>日志已保存到: %1</source>
        <translation>Log saved to: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="177" />
        <source>错误</source>
        <translation>Error</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_logs_tab.py" line="178" />
        <source>保存失败: %1</source>
        <translation>Failed to save: %1</translation>
    </message>
</context>
<context>
    <name>TaskRunner</name>
    <message>
        <location filename="../../controllers/task_runner.py" line="111" />
        <source>已请求暂停, 当前模块完成后生效</source>
        <translation>Pause requested, effective after current module finishes</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="123" />
        <source>已取消暂停, 继续运行</source>
        <translation>Pause cancelled, continuing</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="131" />
        <source>任务继续执行</source>
        <translation>Task resumed</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="192" />
        <source>任务启动中...</source>
        <translation>Task starting...</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="196" />
        <source>任务 [%1] 开始执行</source>
        <translation>Task [%1] started</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="345" />
        <source>已暂停, 等待继续</source>
        <translation>Paused, waiting to resume</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="382" />
        <source>当前模块完成, 任务暂停</source>
        <translation>Current module done, task paused</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="462" />
        <source>任务被强制中止</source>
        <translation>Task forcefully aborted</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="464" />
        <source>任务被用户强制中止</source>
        <translation>Task forcefully aborted by user</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="282" />
        <source>任务完成</source>
        <translation>Task completed</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="89" />
        <source>警告: 合作式停止超时 (%1s), 线程仍未退出. 状态已强制标记, 线程将在后台被清理.</source>
        <translation>Warning: Cooperative stop timed out (%1s). Thread still alive. Status forcefully marked; thread will be cleaned up in background.</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="286" />
        <source>任务 [%1] 执行完成</source>
        <translation>Task [%1] completed</translation>
    </message>
    <message>
        <location filename="../../controllers/task_runner.py" line="294" />
        <source>任务执行失败: %1</source>
        <translation>Task failed: %1</translation>
    </message>
</context>
<context>
    <name>TaskSettingsTab</name>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="115" />
        <location filename="../../gui/content/task_settings_tab.py" line="1744" />
        <source>机器模板:</source>
        <translation>Machine template:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1738" />
        <source>已跳转到: %1</source>
        <translation>Jumped to: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="140" />
        <location filename="../../gui/content/task_settings_tab.py" line="1746" />
        <source>保存模板</source>
        <translation>Save Template</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="99" />
        <location filename="../../gui/content/task_settings_tab.py" line="235" />
        <location filename="../../gui/content/task_settings_tab.py" line="1755" />
        <source>将鼠标悬停在设置项或按钮上方以获取提示</source>
        <translation>Hover over settings or buttons for hints</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="117" />
        <location filename="../../gui/content/task_settings_tab.py" line="128" />
        <source>选择要载入的机器模板。模板包含源路径、索引深度、模块配置等预设值，一键套用。</source>
        <translation>Select a machine template to load. Templates contain presets for source path, index depth, module configs, etc.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="132" />
        <location filename="../../gui/content/task_settings_tab.py" line="1745" />
        <source>载入</source>
        <translation>Load</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="136" />
        <source>从机器模板中载入所有设置（源路径、索引深度、模块配置等）到当前任务。</source>
        <translation>Load all settings (source path, index depth, module configs, etc.) from the machine template into the current task.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="144" />
        <source>将当前任务的所有设置保存为机器模板，方便下次一键复用。</source>
        <translation>Save all current task settings as a machine template for one-click reuse next time.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="228" />
        <location filename="../../gui/content/task_settings_tab.py" line="1754" />
        <source>提示</source>
        <translation>Hint</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="251" />
        <location filename="../../gui/content/task_settings_tab.py" line="1747" />
        <source>保存</source>
        <translation>Save</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="259" />
        <source>保存当前任务的所有设置。保存成功后任务将按照新配置运行。</source>
        <translation>Save all current task settings. The task will run with the new config after saving.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="379" />
        <location filename="../../gui/content/task_settings_tab.py" line="387" />
        <source>当前机器的名称。该名称会显示在 info 界面和日志中，便于在多机器部署时区分来源。</source>
        <translation>Name of the current machine. Shown on the info page and in logs to distinguish sources in multi-machine deployments.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="375" />
        <location filename="../../gui/content/task_settings_tab.py" line="1758" />
        <source>名称:</source>
        <translation>Name:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="404" />
        <location filename="../../gui/content/task_settings_tab.py" line="1761" />
        <source>循环时间:</source>
        <translation>Loop interval:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="418" />
        <location filename="../../gui/content/task_settings_tab.py" line="1762" />
        <source>使用全局设置</source>
        <translation>Use global settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="426" />
        <location filename="../../gui/content/task_settings_tab.py" line="1763" />
        <source>(秒)</source>
        <translation>(sec)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="429" />
        <location filename="../../gui/content/task_settings_tab.py" line="1764" />
        <source>高级设置:</source>
        <translation>Advanced:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="435" />
        <location filename="../../gui/content/task_settings_tab.py" line="1765" />
        <source>调试模式</source>
        <translation>Debug mode</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="436" />
        <location filename="../../gui/content/task_settings_tab.py" line="1766" />
        <source>启用详细的调试日志</source>
        <translation>Enable detailed debug logging</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="397" />
        <location filename="../../gui/content/task_settings_tab.py" line="1768" />
        <source>不限制</source>
        <translation>Unlimited</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="408" />
        <location filename="../../gui/content/task_settings_tab.py" line="416" />
        <source>两次循环运行之间的间隔时间（单位: 秒）。范围 60 ~ 86400 秒。勾选「使用全局设置」可引用全局设置页的值。</source>
        <translation>Interval between loop runs (in seconds). Range: 60 ~ 86400 seconds. Check "Use global settings" to reference the global settings page value.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="424" />
        <source>勾选后将使用全局设置页中配置的循环时间，本任务自己的循环时间设置将被忽略。</source>
        <translation>When enabled, the loop interval configured on the global settings page will be used, ignoring this task's own loop interval setting.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="432" />
        <source>调试模式可输出更详细的运行日志，方便排查问题。</source>
        <translation>Debug mode outputs more detailed run logs for troubleshooting.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="439" />
        <source>启用后会输出更详细的运行日志，包含每个步骤的耗时、判断条件等信息。</source>
        <translation>When enabled, more detailed logs will be output, including timing info and condition checks for each step.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="456" />
        <location filename="../../gui/content/task_settings_tab.py" line="1771" />
        <source>源文件夹路径 *:</source>
        <translation>Source folder path *:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="460" />
        <location filename="../../gui/content/task_settings_tab.py" line="467" />
        <source>任务需要处理的根文件夹路径。程序会从该路径开始递归扫描子目录，所有发现的文件和子文件夹将作为模块的输入。</source>
        <translation>Root folder path for the task to process. The program recursively scans subdirectories from this path. All found files and subfolders are used as module input.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="463" />
        <location filename="../../gui/content/task_settings_tab.py" line="1772" />
        <source>选择需要处理的源文件夹</source>
        <translation>Select the source folder to process</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="469" />
        <location filename="../../gui/content/task_settings_tab.py" line="1125" />
        <location filename="../../gui/content/task_settings_tab.py" line="1773" />
        <location filename="../../gui/content/task_settings_tab.py" line="1808" />
        <source>浏览...</source>
        <translation>Browse...</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="475" />
        <source>打开文件夹选择对话框，快速定位源文件夹路径。</source>
        <translation>Opens a folder selection dialog to quickly locate the source folder path.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="477" />
        <location filename="../../gui/content/task_settings_tab.py" line="1774" />
        <source>文件索引深度:</source>
        <translation>File index depth:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="481" />
        <location filename="../../gui/content/task_settings_tab.py" line="489" />
        <source>递归扫描子目录的最大层数。1 表示只扫描源文件夹本身，2 表示包括一级子文件夹，以此类推。范围 1 ~ 10。</source>
        <translation>Maximum depth for recursive subdirectory scanning. 1 = scan only the source folder itself, 2 = include first-level subfolders, and so on. Range: 1 ~ 10.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="491" />
        <location filename="../../gui/content/task_settings_tab.py" line="1775" />
        <source>(递归扫描子目录的最大层数)</source>
        <translation>(Max depth for recursive subdirectory scan)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="494" />
        <location filename="../../gui/content/task_settings_tab.py" line="1776" />
        <source>扫描文件夹数量上限:</source>
        <translation>Maximum folders to scan:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="500" />
        <location filename="../../gui/content/task_settings_tab.py" line="1777" />
        <source>(超过上限时提前结束扫描)</source>
        <translation>(Stop scanning when the limit is exceeded)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="512" />
        <location filename="../../gui/content/task_settings_tab.py" line="1780" />
        <source>以下为当前已注册的处理模块，每个模块可独立启用并配置。</source>
        <translation>Registered process modules below. Each can be enabled and configured independently.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="579" />
        <source>📦 %1</source>
        <translation>📦 %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="590" />
        <location filename="../../gui/content/task_settings_tab.py" line="1792" />
        <source>启用模块</source>
        <translation>Enable module</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="593" />
        <source>勾选后该模块将在任务运行时执行。取消勾选则跳过此模块。</source>
        <translation>When checked, this module will execute during task runs. Uncheck to skip this module.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="598" />
        <source>如果失败则：</source>
        <translation>On failure:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="603" />
        <source>继续下一个模块</source>
        <translation>Continue to next module</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="176" />
        <source>点击列表项可快速跳转到对应的设置分组。</source>
        <translation>Click a list item to jump to the corresponding settings group.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="604" />
        <source>跳过该文件剩余模块</source>
        <translation>Skip remaining modules for this file</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="606" />
        <source>当前模块执行失败时的处理策略。</source>
        <translation>Strategy to use when the current module fails.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="623" />
        <source>模块执行前置条件是以下模块 -&gt;</source>
        <translation>Module prerequisites:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="624" />
        <source>全部匹配文件已处理</source>
        <translation>All matching files processed</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="625" />
        <source>前置模块无错误</source>
        <translation>No errors in prerequisite module</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="626" />
        <source>处理后无文件变动</source>
        <translation>No folder changes afterward</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="658" />
        <source>若 %1 执行报错或中止则跳过本模块；因文件未达到时间阈值而正常跳过不视为失败</source>
        <translation>Skip this module if %1 errors or is aborted; files skipped because they have not met the time threshold do not count as a failure</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="667" />
        <source>要求 %1 中所有符合匹配条件且达到时间阈值的文件均已尝试处理；处理结果不影响此条件</source>
        <translation>Require every matching file in %1 that meets the time threshold to be attempted; the result does not affect this condition</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="676" />
        <source>若 %1 执行结束后文件夹有新增或变更则跳过本模块</source>
        <translation>Skip this module if the folder has new or changed files after %1 finishes</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1052" />
        <location filename="../../gui/content/task_settings_tab.py" line="1795" />
        <source>清理空文件夹</source>
        <translation>Clean up empty folders</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1053" />
        <location filename="../../gui/content/task_settings_tab.py" line="1796" />
        <source>完成所有任务后清理空的文件夹</source>
        <translation>Clean empty folders after all tasks complete</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1057" />
        <source>所有模块执行完毕后，自动清理扫描过程中产生的空文件夹。常用于文件归档后清理遗留空目录。</source>
        <translation>After all modules finish, automatically clean empty folders produced during scanning. Often used to clean up empty directories left after archiving.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1060" />
        <location filename="../../gui/content/task_settings_tab.py" line="1797" />
        <source>清理空文件夹设置</source>
        <translation>Empty folder cleanup settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1066" />
        <location filename="../../gui/content/task_settings_tab.py" line="1798" />
        <source>清理深度:</source>
        <translation>Cleanup depth:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1070" />
        <location filename="../../gui/content/task_settings_tab.py" line="1078" />
        <source>清理空文件夹时向上递归的最大层数。必须小于或等于文件索引深度。范围 1 ~ 10。</source>
        <translation>Maximum upward recursion depth for empty folder cleanup. Must be less than or equal to the file index depth. Range: 1 ~ 10.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1080" />
        <location filename="../../gui/content/task_settings_tab.py" line="1799" />
        <source>文件夹黑名单 (跳过):</source>
        <translation>Folder blacklist (skip):</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1084" />
        <location filename="../../gui/content/task_settings_tab.py" line="1092" />
        <source>包含在黑名单中的文件夹将跳过清理。多个名称用英文逗号分隔，如 .git, cache, temp。</source>
        <translation>Folders in the blacklist will be skipped during cleanup. Multiple names separated by commas, e.g. .git, cache, temp.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1088" />
        <location filename="../../gui/content/task_settings_tab.py" line="1801" />
        <source>多个名称用逗号分隔, 如 .git, cache, temp</source>
        <translation>Comma-separated, e.g. .git, cache, temp</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1096" />
        <location filename="../../gui/content/task_settings_tab.py" line="1802" />
        <source>保存日志到文件</source>
        <translation>Save logs to file</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1097" />
        <location filename="../../gui/content/task_settings_tab.py" line="1803" />
        <source>勾选后任务日志将保存到指定路径</source>
        <translation>Task logs will be saved to the specified path</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1101" />
        <source>勾选后每次运行的完整日志将保存到文件，方便事后排查问题。日志文件名会自动带时间戳。</source>
        <translation>When checked, the full run log will be saved to a file for later troubleshooting. The log filename automatically includes a timestamp.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1104" />
        <location filename="../../gui/content/task_settings_tab.py" line="1804" />
        <source>日志保存设置</source>
        <translation>Log save settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1110" />
        <location filename="../../gui/content/task_settings_tab.py" line="1805" />
        <source>保存路径:</source>
        <translation>Save path:</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1114" />
        <location filename="../../gui/content/task_settings_tab.py" line="1123" />
        <source>日志文件的保存目录。留空则自动使用全局日志路径下的「任务名」子目录。</source>
        <translation>Directory where log files are saved. Leave empty to automatically use the "task name" subfolder under the global log path.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1118" />
        <location filename="../../gui/content/task_settings_tab.py" line="1807" />
        <source>留空使用默认路径 (全局log路径\任务名\)</source>
        <translation>Leave empty for default path (global log dir\task name\)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1132" />
        <source>打开文件夹选择对话框，自定义日志保存位置。</source>
        <translation>Opens a folder selection dialog to customize the log save location.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1255" />
        <source>✅ 设置已保存</source>
        <translation>✅ Settings saved</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1271" />
        <source>源文件夹路径不能为空</source>
        <translation>Source folder path cannot be empty</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1273" />
        <source>源文件夹路径无效: %1</source>
        <translation>Invalid source folder path: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1279" />
        <source>清理深度必须小于或等于文件索引深度</source>
        <translation>Cleanup depth must be &lt;= file index depth</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1284" />
        <source>日志保存路径无效: %1</source>
        <translation>Invalid log save path: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1470" />
        <source>发现以下问题:

</source>
        <translation>The following issues were found:

</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1469" />
        <source>验证失败</source>
        <translation>Validation failed</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="172" />
        <location filename="../../gui/content/task_settings_tab.py" line="369" />
        <location filename="../../gui/content/task_settings_tab.py" line="1749" />
        <location filename="../../gui/content/task_settings_tab.py" line="1757" />
        <source>通用</source>
        <translation>General</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="173" />
        <location filename="../../gui/content/task_settings_tab.py" line="450" />
        <location filename="../../gui/content/task_settings_tab.py" line="1750" />
        <location filename="../../gui/content/task_settings_tab.py" line="1770" />
        <source>开始</source>
        <translation>Start</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="174" />
        <location filename="../../gui/content/task_settings_tab.py" line="509" />
        <location filename="../../gui/content/task_settings_tab.py" line="1751" />
        <location filename="../../gui/content/task_settings_tab.py" line="1779" />
        <source>处理</source>
        <translation>Process</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="383" />
        <location filename="../../gui/content/task_settings_tab.py" line="1760" />
        <source>当前机器名称 (将显示在 info 界面)</source>
        <translation>Current machine name (shown on info page)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="389" />
        <location filename="../../gui/content/task_settings_tab.py" line="1767" />
        <source>单次运行时间上限(秒):</source>
        <translation>Max runtime per run (seconds):</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="393" />
        <location filename="../../gui/content/task_settings_tab.py" line="402" />
        <source>限制每次运行的最长时间（秒），到达上限后安全退出。0 表示不限制。</source>
        <translation>Max duration per run in seconds. Safe exit when limit reached. 0 = unlimited.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1208" />
        <source>保存任务设置需要身份验证。</source>
        <translation>Authentication required to save task settings.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1275" />
        <source>源文件夹不能是程序所在目录</source>
        <translation>The source folder cannot be the program directory</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1480" />
        <source>源文件夹</source>
        <translation>Source folder</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1483" />
        <source>清理深度</source>
        <translation>Cleanup depth</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1486" />
        <source>日志保存路径</source>
        <translation>Log save path</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1517" />
        <source>选择目录</source>
        <translation>Select Directory</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1525" />
        <source>模板不存在</source>
        <translation>Template not found</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1526" />
        <source>未找到机器模板：%1</source>
        <translation>Machine template not found: %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1528" />
        <source>确认载入</source>
        <translation>Confirm Load</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1529" />
        <source>载入模板「%1」将覆盖当前设置，是否继续？</source>
        <translation>Loading template '%1' will overwrite current settings. Continue?</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1558" />
        <source>📦 %1 / %2: 版本不匹配（模板 v%3，当前 v%4）</source>
        <translation>📦 %1 / %2: version mismatch (template v%3, current v%4)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1573" />
        <source>📦 %1 / %2: enabled 应为 bool，实际 %3</source>
        <translation>📦 %1 / %2: enabled should be bool, got %3</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1582" />
        <source>📦 %1 / %2.%3: 应为 %4，实际 %5</source>
        <translation>📦 %1 / %2.%3: expected %4, got %5</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1593" />
        <source>📦 %1: 模板中存在但当前系统未注册该模块，已跳过</source>
        <translation>📦 %1: in template but not registered, skipped</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1628" />
        <source>模板载入完成，以下模块已被跳过：

</source>
        <translation>Template loaded. The following modules were skipped:

</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1630" />
        <source>

建议配置完成后覆盖保存该模板，使其与当前模块版本同步。</source>
        <translation>

Consider overwriting the template after configuration to keep it in sync with current module versions.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1631" />
        <source>模板部分跳过</source>
        <translation>Template Partially Skipped</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1634" />
        <source>✅ 已载入机器模板%1</source>
        <translation>✅ Machine template loaded%1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1635" />
        <source>（部分跳过）</source>
        <translation> (partially skipped)</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1664" />
        <source>保存机器模板需要身份验证。</source>
        <translation>Authentication required to save machine template.</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1672" />
        <source>请填写机器名称后再保存模板</source>
        <translation>Please fill in machine name before saving template</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1673" />
        <source>无法保存</source>
        <translation>Cannot Save</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1673" />
        <source>机器名称不能为空</source>
        <translation>Machine name cannot be empty</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1682" />
        <source>模板已存在</source>
        <translation>Template Exists</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1683" />
        <source>模板「%1」已存在，是否覆盖？</source>
        <translation>Template '%1' already exists. Overwrite?</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1690" />
        <source>✅ 机器模板已保存</source>
        <translation>✅ Machine template saved</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1692" />
        <source>保存机器模板失败</source>
        <translation>Failed to save machine template</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1725" />
        <source>通用: 配置名称、模式、循环时间及高级设置</source>
        <translation>General: name, mode, schedule, advanced settings</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1726" />
        <source>开始: 配置源文件夹及索引深度</source>
        <translation>Start: source folder and index depth</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1727" />
        <source>处理: 配置各个处理模块的详细参数</source>
        <translation>Process: detailed params for each module</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1730" />
        <source>%1: 配置模块参数</source>
        <translation>%1: configure module params</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1731" />
        <source>结束: 配置清理空文件夹及日志保存</source>
        <translation>End: empty folder cleanup and log saving</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="1734" />
        <source>💡 %1</source>
        <translation>💡 %1</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_settings_tab.py" line="926" />
        <location filename="../../gui/content/task_settings_tab.py" line="1048" />
        <location filename="../../gui/content/task_settings_tab.py" line="1752" />
        <location filename="../../gui/content/task_settings_tab.py" line="1794" />
        <location filename="../../gui/content/task_settings_tab.py" line="1821" />
        <source>结束</source>
        <translation>End</translation>
    </message>
</context>
<context>
    <name>TaskView</name>
    <message>
        <location filename="../../gui/content/task_view.py" line="70" />
        <location filename="../../gui/content/task_view.py" line="318" />
        <source>文件列表</source>
        <translation>File List</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_view.py" line="74" />
        <location filename="../../gui/content/task_view.py" line="319" />
        <source>运行日志</source>
        <translation>Run Log</translation>
    </message>
    <message>
        <location filename="../../gui/content/task_view.py" line="78" />
        <location filename="../../gui/content/task_view.py" line="320" />
        <source>任务设置</source>
        <translation>Task Settings</translation>
    </message>
</context>
<context>
    <name>TaskWidget</name>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="605" />
        <source>队列等待中</source>
        <translation>Queued</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="607" />
        <source>待执行</source>
        <translation>Pending</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="623" />
        <source>运行中</source>
        <translation>Running</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="625" />
        <source>已完成</source>
        <translation>Completed</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="627" />
        <source>已结束</source>
        <translation>Ended</translation>
    </message>
</context>
<context>
    <name>TasksView</name>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="182" />
        <source>暂无激活中的任务</source>
        <translation>No active tasks</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="189" />
        <location filename="../../gui/sticky/tasks_view.py" line="208" />
        <source>全部</source>
        <translation>All</translation>
    </message>
    <message>
        <location filename="../../gui/sticky/tasks_view.py" line="202" />
        <source>默认组</source>
        <translation>Default Group</translation>
    </message>
</context>
<context>
    <name>TitleBar</name>
    <message>
        <location filename="../../gui/title_bar.py" line="61" />
        <location filename="../../gui/title_bar.py" line="189" />
        <source>置顶窗口</source>
        <translation>Always on Top Window</translation>
    </message>
    <message>
        <location filename="../../gui/title_bar.py" line="70" />
        <location filename="../../gui/title_bar.py" line="190" />
        <source>最小化</source>
        <translation>Minimize</translation>
    </message>
    <message>
        <location filename="../../gui/title_bar.py" line="78" />
        <location filename="../../gui/title_bar.py" line="151" />
        <location filename="../../gui/title_bar.py" line="192" />
        <source>最大化</source>
        <translation>Maximize</translation>
    </message>
    <message>
        <location filename="../../gui/title_bar.py" line="86" />
        <location filename="../../gui/title_bar.py" line="193" />
        <source>关闭</source>
        <translation>Close</translation>
    </message>
    <message>
        <location filename="../../gui/title_bar.py" line="151" />
        <location filename="../../gui/title_bar.py" line="192" />
        <source>还原</source>
        <translation>Restore</translation>
    </message>
    <message>
        <location filename="../../gui/title_bar.py" line="162" />
        <source>关闭悬浮窗</source>
        <translation>Close Floating Window</translation>
    </message>
    <message>
        <location filename="../../gui/title_bar.py" line="162" />
        <source>打开悬浮窗</source>
        <translation>Open Floating Window</translation>
    </message>
</context>
<context>
    <name>WelcomeTab</name>
    <message>
        <location filename="../../gui/content/welcome_tab.py" line="43" />
        <location filename="../../gui/content/welcome_tab.py" line="193" />
        <source>版本 %1  |  作者: %2</source>
        <translation>Version %1  |  Author: %2</translation>
    </message>
    <message>
        <source>主题模式与强调色可独立选择，支持五种强调色。</source>
        <translation>Choose a theme mode and accent color independently, with five accent colors available.</translation>
    </message>
</context>
<context>
    <name>ctx</name>
    <message>
        <location filename="../../core/core_Modules/file_archiver.py" line="226" />
        <location filename="../../core/core_Modules/file_handler.py" line="306" />
        <source>Tasks_Start</source>
        <translation>Tasks_Start</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_archiver.py" line="247" />
        <location filename="../../core/core_Modules/file_archiver.py" line="250" />
        <source>Zip_TimeCheck</source>
        <translation>Zip_TimeCheck</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_archiver.py" line="290" />
        <source>ArchiveManager.LogA_ConflictErr</source>
        <translation>ArchiveManager.LogA_ConflictErr</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_archiver.py" line="297" />
        <source>Stop</source>
        <translation>Stop</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="229" />
        <source>Task_Interrupt</source>
        <translation>Task_Interrupt</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="255" />
        <source>Task_Disabled</source>
        <translation>Task_Disabled</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="302" />
        <source>No_Tasks_Configured</source>
        <translation>No_Tasks_Configured</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="328" />
        <source>Done</source>
        <translation>Done</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="331" />
        <source>Skip</source>
        <translation>Skip</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="333" />
        <source>NotAllDone</source>
        <translation>NotAllDone</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="335" />
        <source>AllDone</source>
        <translation>AllDone</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="335" />
        <source>Zero</source>
        <translation>Zero</translation>
    </message>
</context>
<context>
    <name>self.ctx</name>
    <message>
        <location filename="../../core/core_Modules/file_archiver.py" line="1146" />
        <source>ContinueDel</source>
        <translation>ContinueDel</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_archiver.py" line="1223" />
        <source>TarExist</source>
        <translation>TarExist</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="460" />
        <source>Action_Error</source>
        <translation>Action_Error</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="523" />
        <source>InvidPath</source>
        <translation>InvidPath</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="383" />
        <source>OSError</source>
        <translation>OSError</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="201" />
        <source>error_detail</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="207" />
        <source>time_detail</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="235" />
        <source>Symlink_Skip</source>
        <translation>Symlink_Skip</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="456" />
        <source>No_Error_Detail</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="457" />
        <source>Retry_X_Times_Still_Failed</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="483" />
        <source>Failure_Notification_Title</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="484" />
        <source>Failure_Notification_Message</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="485" />
        <source>Failure_Subject</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="488" />
        <source>Notification_Unavailable</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="495" />
        <source>Force_Mark_Success</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="565" />
        <source>Lookup_Error</source>
        <translation>Lookup_Error</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="584" />
        <source>Update_Process_Mark_Failed</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="585" />
        <source>Update_Mark_File_Failed</source>
        <translation>Update_Mark_File_Failed</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="588" />
        <source>Write_Mark_File_Failed</source>
        <translation>Write_Mark_File_Failed</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="645" />
        <source>Start</source>
        <translation>Start</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="652" />
        <source>Keyboard_Interrupt</source>
        <translation>Keyboard_Interrupt</translation>
    </message>
    <message>
        <location filename="../../core/core_Modules/file_processing_base.py" line="653" />
        <source>Interrupted</source>
        <translation type="unfinished" />
    </message>
    <message>
        <location filename="../../core/core_Modules/file_handler.py" line="597" />
        <source>Hash_Check_Failed</source>
        <translation type="unfinished" />
    </message>
</context>
</TS>