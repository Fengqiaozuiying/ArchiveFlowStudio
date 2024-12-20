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
from tkinter import messagebox as mb
import time, sys


def CleanZipMain(machineType: int, root_dir: str, clean_zip_zipQTY: list[int]):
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
            list_clean_saveDepth = [4, 2, 2]
            cleanFile = 'Sweep Images'
            cleanmatchs.append(['', 'Sweep_[1-9]+', r'([^\s]+\.bmp)$'])
            mark_depth = 1
        case 2:  #Gen6EOL
            list_clean_saveDepth = [5, 3, 3]
            cleanFile = 'FE Dump Image'
            cleanmatchs.append([r'([^\s]+___EN\.bmp)$'])
            mark_depth = 0
        case 3:  # Gen6.5 AA
            list_clean_saveDepth = [6, 3, 3]
            #cleanFile = 'Channels Images'
            #cleanmatch = ['', 'HexaPod_Sweep_[1-9]+', 'ReadVPIChannels']
            #mark_depth = 1
        case 4:  # Gen6.5 EOL
            list_clean_saveDepth = [6, 3, 3]
        case 5:  # Gen6.5 AA Handling
            list_clean_saveDepth = [4, 3, 3]
        case _:
            return
    Process = AutoCleanZip(root_dir, clean_zip_zipQTY, list_clean_saveDepth)
    if Process.error: return
    if not Process.lock_check:
        return
    # Clean Sweep folder, Better to run it before Zip
    for cleanmatch in cleanmatchs:
        Process.clean(cleanFile, cleanmatch, mark_depth)
    # Strat Zip
    Process.zip()
    Process.remove_empty()
    Process.lock_release()  #should be run after all the work done.


if __name__ == "__main__":
    # Default settings for mannual mode
    print(local['Laun_Start'])
    #Argv,0-current py file,1-machine,2-root dir,3-clean-t,4,zip-t,5-zip-qty,6-auto:wait=0/mannual:wait>0
    n = len(sys.argv)

    #Select the Machine Type you want as follow Type; 选择下表中的机器类型
    machine_Option = [
        'Gen6AA', 'Gen6EOL', 'Gen6.5AA', 'Gen6.5EOL', 'Gen6.5 AA Handling'
    ]
    i, manchinetxt = 0, "  "
    for man in machine_Option:
        i += 1
        manchinetxt = manchinetxt + str(i) + " -> " + man + ";  "
    machineType = sd.askinteger(
        local['Laun_SelT'], local['Laun_SelC'] %
        (1, len(machine_Option), manchinetxt)) if n < 2 else int(sys.argv[1])
    if machineType == None: exit(0)
    if not (1 <= machineType <= len(machine_Option)):
        mb.showwarning(local['Laun_WarT'], local['Laun_SelErr'])
        print(local['Laun_SelErr'])
        exit(1)

    #Select the log directory; 选择Log文件路径
    root_dir = fd.askdirectory() if n < 3 else sys.argv[2]
    if root_dir == '': exit(0)
    # Clean the Logs that exist longer than 'clean_remain' Seconds, Default 3600
    clean_t = 3600 if n < 4 else int(sys.argv[3])
    # Zip the Logs that exist longer than 'Logs_remain' Seconds, Default 7200
    zip_t = 7200 if n < 5 else int(sys.argv[4])
    # how many folder will be zip when program excute one time, Default 5
    zip_qty = 5 if n < 6 else int(sys.argv[5])
    # wait for people to review the window by seconds
    wait = 10 if n < 7 else int(sys.argv[6])

    CleanZipMain(machineType, root_dir, [clean_t, zip_t, zip_qty])
    if wait > 0:
        CleanTemp()
        print(local['Laun_FinishWait'] % wait)
        time.sleep(wait)
    else:
        print(local['Laun_Finish'])
