# LogArchiveManager

By Yingest

## Description

For multi-level log files with regular folders, clean up the files with specified name format at specified locations and compress the folders at specified depths to achieve easy storage and searching. --By Yingest

## Software Architecture

the software base on the 7z2409-extra zip tools, use python to go through all the files, clean specify files an zip the log to 7z file.

## Installation and Instructions

1. Clone the File.
2. Setup the language prfile at LogFileAutoCleanZip/simple_localization/localization
3. Modify the lanuch file for defalut parameters at machine.yaml
4. Run it as you want, mannauly with imput window or Run CMD with argument imput, format is python.exe "LAM_Launcher.py"
    The usages is  `LAM_Launcher.py -n<name> -m<machine> -d <directory> -tc<clean_t> -z<zip_t> -w<wait_t> -q<zipQTY> -z<zipSwitch> -l<language> -c -h`

### Reuirment module

    numpy           2.2.4
    opencv-python   4.11.0.86
    pathspec        0.12.1
    pillow          11.1.0
    PyYAML          6.0.2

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
V3.4
    1.Add function for check if the cc is done or not, if not . will skip the Archive task for this folder
    2. change the setting structure of the yaml file to suit the multiful cc task excusting logic: done different in foler , instead of done on task first for all folder, This will cause the mark issue in same level.
    3.Change the log display view
    4.Add choose for saving log to different folders for parrell processing.
    5.Add count info for archiving message
V3.5
    1. Add Module for Convert the Bin to Jepg File The task name is "cv"
    2. change the mark way for suitting multipul task requirement,add function to check if the task name is dumplicated or not
    3. change the machine.yaml format, add timing for every single Task;
        -if you set the -tc>0 which means the timing in task seting will be changed to tc setup.
        -if tc=0 this is default setup, which will keep the original timing setup,
    4. if all task done, the task name will be recorded in the mark file inside the folder, the history wil also be record in the mark file.
    5. change the function name from copyclean to cc Tasks
    6. UPgrade the 7-zip version from 2201 to 2409

## Gitee Feature

1. You can use Readme\_XXX.md to support different languages, such as Readme\_en.md, Readme\_zh.md
2. Gitee blog [blog.gitee.com](https://blog.gitee.com)
3. Explore open source project [https://gitee.com/explore](https://gitee.com/explore)
4. The most valuable open source project [GVP](https://gitee.com/gvp)
5. The manual of Gitee [https://gitee.com/help](https://gitee.com/help)
6. The most popular members  [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)
