######################################
# File Auto zip Main- By Yingest     #
#                                    #
# The Main py for zip,  and locker   #
#                                    #
######################################

#! python3.13

from LogFileAutoCleanZip.Core import LFD, locker
from LogFileAutoCleanZip.simple_localization import LocalizationManager

local_dir = r'.\LogFileAutoCleanZip\Simple_Localization\localization'


class AutoCleanZip:

    def __init__(self,
                 root_dir: str,
                 clean_zip_zipQTY: list[int],
                 list_saveDepth: list[int],
                 lang: str = 'en_us'):
        """AutoCleanZip Init

        Args:
            root_dir (str): Root Folder of logs
            clean_zip_zipQTY (int list): Clean remain time, Zip Remain time, Zip qty in one run
            list_saveDepth(int list): Depth of List and save of the folder
            lang(str):Choose language for operation
        """

        self.clean_remain = clean_zip_zipQTY[0]
        self.zip_remain = clean_zip_zipQTY[1]
        self.zip_QTY = clean_zip_zipQTY[2]
        self.local = LocalizationManager(local_dir, lang)
        print(self.local['Des'])
        self.lock = locker(root_dir)
        if not self.lock.check:
            self.lockExist = True
            print(self.local['BiProcessWarning'])
        else:
            self.lockExist = False
            # Get the list folder
            self.folder_lists = LFD(root_dir, list_saveDepth[0],
                                    list_saveDepth[1])

    def clean(self, cleanType='', match=[], mark_depth=1):
        if self.clean_remain <= 0 or cleanType == '':
            print(self.local['CleanDisable'])
            return
        print(self.local['StartClean'] % cleanType)
        match_Depth = len(match)
        if match_Depth <= 0 or match_Depth < mark_depth:
            print(self.local['CleanInputError'])
            return
        (cleaned, skipped,
         allc) = self.folder_lists.clean_folders(self.clean_remain, match,
                                                 mark_depth)
        if cleaned > 0:
            print(self.local['CleanSuccess'] % (cleaned,
                                                (self.clean_remain / 60)))
        else:
            print(self.local['NoCleaned'])
        if skipped > 0:
            print(self.local['CleanSkipped'] % skipped)

    def zip(self):
        if self.zip_QTY <= 0 or self.zip_remain <= 0:
            print(self.local['ZipDisable'])
            return
        print(self.local['StartZip'])
        archived = self.folder_lists.sevenzips(self.zip_remain, self.zip_QTY)
        if archived == -1:
            print(self.local['ZipStopederror'])
        elif archived == -2:
            print(self.local['BiProcessWarning'])
        elif archived == 0:
            print(self.local['NoZipped'])
        else:
            print(self.local['ZipSuccess'] % archived)

    def lockrelease(self):
        self.lock.release()


def CleanZipMain(root_dir: str,
                 clean_zip_zipQTY: list[int],
                 machineType: int = 0,
                 lang: str = 'en_us'):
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

    Process = AutoCleanZip(root_dir, clean_zip_zipQTY, list_saveDepth, lang)
    if Process.lockExist:
        return
    # Clean Sweep folder, Better to run it before Zip
    Process.clean(cleanFile, cleanmatch, mark_depth)
    # Strat Zip
    Process.zip()
    Process.lockrelease()  #should be run after all the work done.


if __name__ == "__main__":
    root_dir = r'C:\Users\tding1\Downloads\_Data - Copy'
    CleanZipMain(root_dir, 10, 11, 5, 3)
