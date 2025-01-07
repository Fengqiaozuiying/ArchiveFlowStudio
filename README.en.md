# Log Files Auto Clean and Zip

By Yingest

## Description

For multi-level log files with regular folders, clean up the files with specified name format at specified locations and compress the folders at specified depths to achieve easy storage and searching. --By Yingest

## Software Architecture

the software base on the 7z2201-extra zip tools, use python to go through all the files, clean specify files an zip the log to 7z file.

## Installation and Instructions

1. Clone the File.
2. Switch the language at LogFileAutoCleanZip/simple_localization/_init_py
3. Modified the CleanZip_launcher.py, Add Case for your machine to suit your machine logs structure
4. Modify the lanuch file for defalut parameters
5. Run it as you want, mannauly with imput window or Run CMD with argument imput, format is python.exe "CleanZip_Launcher.py"  machinetype root_dir,clean-t,zip-t,zip-qty,auto:wait=0/mannual:wait>0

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
V3.2
    1.Remove Auto and Mannual launch, Replace it with one launcher, all the para can be input from cmd argument, we can also run it with shout cut with argument, the argument prder is:,0-current py file,1-machine,2-root dir,3-clean-t,4,zip-t,5-zip-qty,6-auto:wait=0/mannual:wait>0;
    2. add function of run file directly with machine  input and folder selection, all the para is describe in the main file with comments.
    3.add case for Gen6.5EOL and AA handling.
V3.3
    1. With"With Open" to run the 7za.exe file. and to control the output of the 7za.exe file. shows the output with out too much \n;
    2. Add some animation when zipping with Timer.
    3. Use Mars tools to Optimize the struacture of the code. Add some error handling code for a better understanding of the code.

## Gitee Feature

1. You can use Readme\_XXX.md to support different languages, such as Readme\_en.md, Readme\_zh.md
2. Gitee blog [blog.gitee.com](https://blog.gitee.com)
3. Explore open source project [https://gitee.com/explore](https://gitee.com/explore)
4. The most valuable open source project [GVP](https://gitee.com/gvp)
5. The manual of Gitee [https://gitee.com/help](https://gitee.com/help)
6. The most popular members  [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)
