# LogFiles Auto Clean Zip

By Yingest

## 介绍

对于多层级的有文件夹规律的日志文件，清理其中指定位置指定名称格式的文件并且压缩指定深度的文件夹以达到易存储及易查找的目的 . --By Yingest

## 软件架构

该软件基于 7z2201-extra zip 工具，使用 python 遍历所有文件，清理指定文件，并将在特定层级压缩为 7z 文件。

## 安装使用说明

1. 克隆文件。
2. 根据需要更换语言，具体在 LogFileAutoCleanZip/simple_localization/_init_py
3. 修改 CleanZip_launcher.py，为您的机器添加 Case 以适应您的机器日志结构
4. 另外在该文件内修改时间等默认参数
5. 手动运行程序并手动输入参数， 或者用CMD命令行使用Argv直接调用，格式为python.exe "CleanZip_Launcher.py"  machinetype root_dir,clean-t,zip-t,zip-qty,auto:wait=0/mannual:wait>0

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

## 特技

1. 使用 Readme\_XXX.md 来支持不同的语言，例如 Readme\_en.md, Readme\_zh.md
2. Gitee 官方博客 [blog.gitee.com](https://blog.gitee.com)
3. 你可以 [https://gitee.com/explore](https://gitee.com/explore) 这个地址来了解 Gitee 上的优秀开源项目
4. [GVP](https://gitee.com/gvp) 全称是 Gitee 最有价值开源项目，是综合评定出的优秀开源项目
5. Gitee 官方提供的使用手册 [https://gitee.com/help](https://gitee.com/help)
6. Gitee 封面人物是一档用来展示 Gitee 会员风采的栏目 [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)
