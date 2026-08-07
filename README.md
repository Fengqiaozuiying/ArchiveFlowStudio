# # LogArchiveManager

By Yingest

## 介绍

对于多层级的有文件夹规律的日志文件，清理其中指定位置指定名称格式的文件并且压缩指定深度的文件夹以达到易存储及易查找的目的 . --By Yingest

## 软件架构

该软件基于 7z2409-extra zip 工具，使用 python 遍历所有文件，清理指定文件，并将在特定层级压缩为 7z 文件。

文件目录架构如下：

```text
AutoArchiveManager/
├── main.py                          # 根目录入口
├── requirements.txt
│
├── src/
│   ├── __init__.py
│   ├── main.py                      # 主入口
│   │
│   ├── core/                        # 核心模块 (保持不变)
│   │   ├── __init__.py
│   │   ├── archive_manager.py
│   │   ├── archive_task.py
│   │   ├── cc_tasks.py
│   │   ├── config_loader.py
│   │   └── image_converter.py
│   │
│   ├── models/                      # 数据模型
│   │   ├── __init__.py
│   │   ├── task.py                  # 任务数据模型 (扩展)
│   │   ├── folder.py
│   │   ├── enums.py
│   │   └── settings.py              # 全局设置模型 (新增)
│   │
│   ├── controllers/                 # 控制器
│   │   ├── __init__.py
│   │   ├── task_controller.py       # 任务控制器 (重构)
│   │   ├── task_runner.py
│   │   └── settings_controller.py   # 设置控制器 (新增)
│   │
│   ├── gui/                         # GUI界面 (完全重构)
│   │   ├── __init__.py
│   │   ├── main_window.py           # 主窗口
│   │   ├── title_bar.py             # 标题栏 (新增)
│   │   ├── status_bar.py            # 状态栏 (新增)
│   │   ├── theme.py                 # 主题 (新增)
│   │   │
│   │   ├── sidebar/                 # 侧边栏
│   │   │   ├── __init__.py
│   │   │   ├── sidebar_widget.py    # 侧边栏主组件
│   │   │   ├── task_list_item.py    # 任务列表项
│   │   │   └── add_task_item.py     # 添加任务项
│   │   │
│   │   ├── content/                 # 内容区域
│   │   │   ├── __init__.py
│   │   │   ├── content_widget.py    # 内容主组件
│   │   │   ├── welcome_tab.py       # 欢迎页
│   │   │   ├── settings_tab.py      # 全局设置页
│   │   │   └── task_view.py         # 任务详情视图
│   │   │
│   │   ├── task_view/               # 任务详情子组件
│   │   │   ├── __init__.py
│   │   │   ├── task_info_panel.py   # 任务信息面板
│   │   │   ├── task_files_tab.py    # 文件列表Tab
│   │   │   ├── task_logs_tab.py     # 日志Tab
│   │   │   └── task_settings_tab.py # 任务设置Tab
│   │   │
│   │   ├── dialogs/                 # 对话框
│   │   │   ├── __init__.py
│   │   │   └── message_dialog.py
│   │   │
│   │   ├── widgets/                 # 通用组件
│   │   │   ├── __init__.py
│   │   │   ├── icon_button.py
│   │   │   ├── collapsible_panel.py
│   │   │   └── settings_group.py
│   │   │
│   │   ├── styles/                  # 样式
│   │   │   ├── __init__.py
│   │   │   ├── light_theme.qss      # 浅色主题
│   │   │   └── dark_theme.qss       # 深色主题
│   │   │
│   │   └── theme.py                 # 主题管理 (新增)
│   │
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── constants.py
│   │   ├── logger.py
│   │   ├── localization.py
│   │   ├── animate.py
│   │   ├── helpers.py
│   │   ├── path_utils.py
│   │   └── validators.py
│   │
│   └── resources/              # 资源目录
│       ├── configs/            # 配置文件
│       │   ├── machines.yaml
│       │   └── tasks.yaml
│       ├── icons/              # 图标
│       └── locales/            # 语言文件
│
├── tests/
└── .venv/
```

## 安装使用说明

1. 克隆文件。
2. 根据需要更换语言，增加或删除 在LogFileAutoCleanZip/simple_localization/localization
3. 在machine.yaml文件内修改时间等默认参数
4. 手动运行程序并手动输入参数， 或者用 CMD 命令行使用 argv 直接调用。
    格式为：`LAM_Launcher.py -n<name> -m<machine> -d <directory> -tc<clean_t> -z<zip_t> -w<wait_t> -q<zipQTY> -z<zipSwitch> -l<language> -c -h`

### 需求模块

```text
numpy           2.2.4
opencv-python   4.11.0.86
pathspec        0.12.1
pillow          11.1.0
PyYAML          6.0.2
```

## 参与贡献

1. Fork 本仓库
2. 新建 Feat_xxx 分支
3. 提交代码
4. 新建 Pull Request

## 更新日志

V1. 为 AA 机器数据压缩指定数据的提供简单解决方案。
V2. 将文件检索整合为一个CLASS, 可以通过输入参数来适配不同的文件层级
V3. 重构整个 python 文件树并应用简单本地化功能（<https://pypi.org/project/simple-localization/> by myselfleo）。 感谢 Myselfleo 的贡献。
V3.1 优化语言设置位置，增加加锁txt提示当前进度，为后台运行提供提示
V3.2
    1.用一个主启动文件代替手动/自动运行的方式，可以用快捷方式加参数后缀的方式调用，或者使用参数加CMD命令行进行调用，python.exe "CleanZip_Launcher.py"  machinetype root_dir,clean-t,zip-t,zip-qty,auto:wait=0/mannual:wait>0
    2.增加手动运行时手动选择机器类型以及log文件夹
    3.增加机器分支，Gen6.5 EOL 及 AA handling
V3.3
    1. 使用“With Open”来运行7za.exe文件，并控制7za.exe文件的输出。以不包含过多换行符的方式显示输出；
    2. 在压缩时添加一些带有定时器的动画效果；
    3. 使用Mars工具优化代码结构。添加一些错误处理代码，以便更好地理解代码。
V3.4
    1. 添加检查抄送任务是否已完成的功能，如果未完成，将跳过该文件夹的归档任务
    2. 更改 yaml 文件的设置结构，以适应多个CC任务的处理逻辑：在不同文件夹中完成不同的任务，而不是先完成所有文件夹的任务，这将导致同级别的标记问题。
    3. 更改日志显示
    4. 添加将日志保存到不同文件夹的选择，以便进行并行处理而不会导致日志错乱。
    5. 添加归档消息的计数信息方便知道当前的进度
V3.5
    1. 增加将.bin转换为 .Jepg 文件的模块 任务名称为 "cv".
    2. 更改标记方式以适应多任务要求，增加检查任务名称是否复杂的功能
    3. 更改 machine.yaml 格式，为每个任务添加定时；
        -如果设置 -tc>0，这意味着所有任务设置中的时间将改为 tc 设置。
        -如果 tc=0 则为默认设置，将保持CC任务原来的定时设置、
    4. 如果所有任务都已完成，任务名称将记录在文件夹内的标记文件中，历史记录也将记录在标记文件中。
    5. 将cc函数名称从 copyclean 改为 CCTasks。
    6. 将 7-zip 版本从 2201 升级到 2409。

## 特技

1. 使用 Readme\_XXX.md 来支持不同的语言，例如 Readme\_en.md, Readme\_zh.md
2. Gitee 官方博客 [blog.gitee.com](https://blog.gitee.com)
3. 你可以 [https://gitee.com/explore](https://gitee.com/explore) 这个地址来了解 Gitee 上的优秀开源项目
4. [GVP](https://gitee.com/gvp) 全称是 Gitee 最有价值开源项目，是综合评定出的优秀开源项目
5. Gitee 官方提供的使用手册 [https://gitee.com/help](https://gitee.com/help)
6. Gitee 封面人物是一档用来展示 Gitee 会员风采的栏目 [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)
