######################################
# File Auto zip Main- By Yingest     #
#                                    #
#        The Main launcher           #
#                                    #
######################################

#! python3.13
from LogFileAutoCleanZip import AutoCleanZip, CleanTemp
from LogFileAutoCleanZip.simple_localization import local
from tkinter import filedialog as fd
from tkinter import simpledialog as sd
import time, sys


def CleanZipMain(root_dir: str,
                 clean_zip_zipQTY: list[int],
                 machineType: int = 0):
    """CleanZip Main
    For use of Gen6 EOL cell Data Archive
    Args:
        root_dir (str): Root Folder of logs
        clean_zip_zipQTY (Int list): Clean remain, Zip Remain, Zip qty in one run
        machineType (int, optional):to select the type of machine
    """
    cleanFile = ''  # empty means disable cleaning
    cleanmatchs = []  # The is a list match ecah level folders or files.
    mark_depth = 0
    # Edit the case down to use for your data cleanning and Zip
    match machineType:
        case 1:  #Gen6AA
            list_saveDepth = [4, 2]
            cleanFile = 'Sweep Images'
            cleanmatchs.append(['', 'Sweep_[1-9]+', r'([^\s]+\.bmp)$'])
            mark_depth = 1
        case 2:  #Gen6EOL
            list_saveDepth = [5, 3]
            cleanFile = 'FE Dump Image'
            cleanmatchs.append([r'([^\s]+___EN\.bmp)$'])
            mark_depth = 0
        case 3:  # Gen6.5 AA
            list_saveDepth = [6, 3]
            #cleanFile = 'Channels Images'
            #cleanmatch = ['', 'HexaPod_Sweep_[1-9]+', 'ReadVPIChannels']
            #mark_depth = 1
        case 4:  # Gen6.5 EOL
            list_saveDepth = [6, 3]
        case 5:  # Gen6.5 AA Handling
            list_saveDepth = [4, 3]
        case _:
            print(local['machineerr'])
            return
    Process = AutoCleanZip(root_dir, clean_zip_zipQTY, list_saveDepth)
    if not Process.lock_check:
        return
    # Clean Sweep folder, Better to run it before Zip
    for cleanmatch in cleanmatchs:
        Process.clean(cleanFile, cleanmatch, mark_depth)
    # Strat Zip
    Process.zip()
    Process.lock_release()  #should be run after all the work done.


if __name__ == "__main__":
    # Default settings for mannual mode
    wait = 10  # wait for people to review the window by seconds

    #Argv,0-current py file,1-machine,2-root dir,3-clean-t,4,zip-t,5-zip-qty,6-auto:wait=0/mannual:wait>0
    n = len(sys.argv)
    # Machine 1->Gen6AA; 2->Gen6EOL; 3->Gen6.5AA; 4->Gen6.5EOL; 5->Gen6.5AA Handling;
    machineType = sd.askinteger(
        local['asktitle'], local['askprompt']) if n < 2 else int(sys.argv[1])
    root_dir = fd.askdirectory() if n < 3 else sys.argv[2]
    # Clean the Logs that exist longer than 'clean_remain' Seconds, Default 3600
    clean_t = 3600 if n < 4 else int(sys.argv[3])
    # Zip the Logs that exist longer than 'Logs_remain' Seconds, Default 7200
    zip_t = 7200 if n < 5 else int(sys.argv[4])
    # how many folder will be zip when program excute one time, Default 5
    zip_qty = 5 if n < 6 else int(sys.argv[5])
    # wait for people to review the window by seconds
    wait = 10 if n < 7 else int(sys.argv[6])
    cleanFile = ''
    cleanmatchs = []  # The is a list match ecah level folders or files.
    mark_depth = 0
    # Edit the case down to use for your data cleanning and Zip

    # CleanZipMain(log 文件根路径，清理文件条件时间（>？秒），压缩文件条件时间（>？秒），单次压缩文件最大数量,机器类型）
    CleanZipMain(root_dir, [clean_t, zip_t, zip_qty], machineType)
    if wait > 0:
        CleanTemp()
        print(local['Finish'])
        print(local['Wait'] % wait)
        time.sleep(wait)
    else:
        print(local['Finish'])
