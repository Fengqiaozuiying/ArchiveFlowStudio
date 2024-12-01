######################################
# File Auto zip Main- By Yingest     #
#                                    #
# The Main py for zip,  and locker   #
#                                    #
######################################

#! python3.13
from .CleanZip_Core import AutoCleanZip


def CleanZipMain(root_dir: str,
                 clean_zip_zipQTY: list[int],
                 machineType: int = 0):
    """CleanZip Main
    For use of Gen6 EOL cell Data Archive
    Args:
        root_dir (str): Root Folder of logs
        clean_zip_zipQTY (Int list): Clean remain, Zip Remain, Zip qty in one run
        machineType (int, optional):to select the type of machine
        lang(str):Choose language for operation
    """
    cleanFile = ''
    cleanmatch = []  # The is a list match ecah level folders or files.
    mark_depth = 0
    # Edit the case down to use for your data cleanning and Zip
    match machineType:
        case 0:
            return
        case 1:  #Gen6AA
            list_saveDepth = [4, 2]
            cleanFile = 'Sweep Images'
            cleanmatch = ['', 'Sweep_[1-9]+', '([^\s]+\.bmp)$']
            mark_depth = 1
        case 2:  #Gen6EOL
            list_saveDepth = [5, 3]
            cleanFile = 'FE Dump Image'
            cleanmatch = ['([^\s]+___EN\.bmp)$']
            mark_depth = 0
        case 3:  # Gen6.5General
            list_saveDepth = [6, 4]
            #cleanFile = 'Channels Images'
            #cleanmatch = ['', 'HexaPod_Sweep_[1-9]+', 'ReadVPIChannels']
            #mark_depth = 1

    Process = AutoCleanZip(root_dir, clean_zip_zipQTY, list_saveDepth)
    if not Process.lock_check:
        return
    # Clean Sweep folder, Better to run it before Zip
    Process.clean(cleanFile, cleanmatch, mark_depth)
    # Strat Zip
    Process.zip()
    Process.lock_release()  #should be run after all the work done.


if __name__ == "__main__":
    root_dir = r'C:\Users\tding1\Downloads\_Data - Copy'
    CleanZipMain(root_dir, 10, 11, 5, 3)
