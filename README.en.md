# Log Files Auto Clean and Zip

By Yingest

## Description

For multi-level log files with regular folders, clean up the files with specified name format at specified locations and compress the folders at specified depths to achieve easy storage and searching. --By Yingest

## Software Architecture

the software base on the 7z2201-extra zip tools, use python to go through all the files, clean specify files an zip the log to 7z file.

## Installation and Instructions

1. Clone the File.
2. Switch the language at LogFileAutoCleanZip/simple_localization/_init_py
3. Modified the LogFileAutoCleanZip/CleanZip_Main.py, Add Case for your machine to suit your machine logs structure
4. Modify the lanuch file
5. Run it as you want

## Contribution

1. Fork the repository
2. Create Feat_xxx branch
3. Commit your code
4. Create Pull Request

## Change History

V1. Simple solution to zip specified data for out AA cell.
V2. Generize the zip solution to fit different machine.
V3. restructure the whold python file tree and apply the function of the simple localization(<https://pypi.org/project/simple-localization/> by myselfleo). Thanks for the contribution of Myselfleo
V3.1 Optimise the location of the language settings, add a lock txt to indicate the current progress, to provide tips for background operation

## Gitee Feature

1. You can use Readme\_XXX.md to support different languages, such as Readme\_en.md, Readme\_zh.md
2. Gitee blog [blog.gitee.com](https://blog.gitee.com)
3. Explore open source project [https://gitee.com/explore](https://gitee.com/explore)
4. The most valuable open source project [GVP](https://gitee.com/gvp)
5. The manual of Gitee [https://gitee.com/help](https://gitee.com/help)
6. The most popular members  [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)
