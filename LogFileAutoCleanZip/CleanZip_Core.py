######################################
# File Auto zip Core- By Yingest     #
#                                    #
# The core class for zip and clean   #
#                                    #
######################################

#! python3.13
# importing required modules
import os, time, shutil, subprocess, re
from tkinter import messagebox as mb
from .simple_localization import local

#The Global setup for the file
# the Path of 7za
path_7za = r'.\LogFileAutoCleanZip\7z2201-extra\7za.exe'


class log_folder_dirs:

    class log_folder_dir:
        'Class: Daily Log Folder'

        def __init__(self, root: str, relative_path: list[str],
                     save_depth: int):
            # C:\Log Root=root \ Project=Depth 1 \ year=Depth 2...
            # C:\Log Root\Project\year\month\day
            dash = '_'  #for connect the folder name:2024_12_24...
            self.new_name = dash.join(relative_path)
            self.path = '/'.join([root, *relative_path])
            self.target_path = '/'.join([root, *relative_path[:save_depth]])
            self.m_time = os.stat(self.path).st_mtime

        def clean_folder(
                self,
                time_limit: int,
                match_str: list[str],
                mark_level: int,
                re_ph: list[str] = []) -> (int, int, bool):  # type: ignore
            """Clean the folder with specify condition

            Args:
                time_limit (int): Time limit Second.
                match_str (list[str]): Match string
                mark_level (int): the mark in which level
                re_ph (list[str], optional): leave it empty.

            Returns:
                int: File QTY cleaned
                int: File QTY skipped clean
                bool: all cleaned?
            """
            mark = '-cleaned'
            cleaned, skipped, all_cleaned = 0, 0, True
            current_time = int(time.time())
            match_level = len(match_str)
            if match_level <= 0 or match_level < mark_level:
                return (-1, 0, False)  # Input Error
            ab_ph = '/'.join([self.path, *re_ph])
            if mark_level == 0 and ab_ph[-len(mark):] == mark:
                return (0, 0, True)  # Skip for this was cleaned before
            for file_name in os.listdir(ab_ph):
                file_abph = "/".join([ab_ph, file_name])
                if re.search(match_str[0], file_name) != None:
                    if match_level == 1:
                        file_time = int(os.stat(file_abph).st_mtime)
                        if current_time - file_time < time_limit:
                            all_cleaned = False
                            continue
                        try:
                            if os.path.isfile(file_abph): os.remove(file_abph)
                            else: shutil.rmtree(file_abph)
                        except:
                            all_cleaned = False
                            skipped += 1
                            continue
                        cleaned += 1
                    else:
                        if os.path.isdir(file_abph):
                            ac = True
                            (cld, skd,
                             ac) = self.clean_folder(time_limit, match_str[1:],
                                                     mark_level - 1,
                                                     [*re_ph, file_name])
                            if cld >= 0:
                                cleaned += cld
                                skipped += skd
                                all_cleaned = all_cleaned and ac
            if mark_level == 0 and all_cleaned:
                try:
                    os.rename(ab_ph, ab_ph + mark)
                except:
                    all_cleaned = False
                if len(re_ph) == 0: self.path = ab_ph + mark
            return (cleaned, skipped, all_cleaned)

        def sevenzip(self, remian_time: int, zip_Opts, flush_locker) -> int:
            """Archive file with 7za.exe

            Args:
                remian_time (int): Time to Archive

            Returns:
                int: 0 -- File Archived Skipped 
                int: 1 -- Archived successfuly
                int:-1 -- Archived with some error
                int:-2 -- Another archiving process is working!
            """
            now = time.time()
            if (now - self.m_time) > remian_time:
                list_txt = "%s/%s.txt" % (self.path, local['Core_Zip_TXT'])
                if os.path.exists(list_txt):
                    try:
                        os.remove(list_txt)
                    except:
                        return -2  # Error during create archiving list file.
                ntime = time.localtime(now)
                newPathName = self.target_path + "/" + self.new_name + time.strftime(
                    "-%y%m%d%H%M%S", ntime)  #TimeStamp
                ziptxt = '%s%s ==>%s' % (time.strftime(
                    "%Y-%m-%d %H:%M:%S ", ntime), self.path, newPathName)
                flush_locker('\n%s %s' % (ziptxt, local['Core_Lock_Ongo']))
                with open(list_txt, 'a+', encoding='utf-8') as fs:
                    fs.write(local['Core_Zip_List'] %
                             (ziptxt, '\n'.join(os.listdir(self.path))))
                alt = open(list_txt)
                #7za cmd= exepath + switch + newzipname + oldPath
                #Please refer to https://documentation.help/7-Zip-18.0/index6.html for support.
                cmd = "\"%s\" a -bso2 -bsp2 %s \"%s\" \"%s\"" % (
                    path_7za, ' '.join(zip_Opts), newPathName, self.path)
                ret = subprocess.Popen(cmd, stdout=subprocess.PIPE, shell=True)
                for line in iter(ret.stdout.readline, 'b'):
                    line = line.rstrip().decode('utf8')
                    if (subprocess.Popen.poll(ret) is not None) and line == "":
                        break
                ret.stdout.close()
                alt.close()
                if ret.returncode == 0:
                    print(local['Core_Zip_Done'] % newPathName)
                    # delete zipped file
                    while True:
                        try:
                            if os.path.isfile(self.path): os.remove(self.path)
                            else: shutil.rmtree(self.path)
                        except:
                            mb.showwarning(local['Core_WarnT'],
                                           local['Core_DelErr1'] % self.path)
                            continue
                        break
                    flush_locker(local['Core_Lock_Done'])
                    return 1
                else:
                    flush_locker(local['Core_Lock_Erro'])
                    return -1  # zip error occured
            else:
                return 0

    def __init__(self, root_dir: str, flush_locker,
                 list_clean_saveDepth: list[int]):
        """for Init all the parameter

        Args:
            root_dir (str): _description_
            list_clean_saveDepth(int list): Depth of List clean & save of the folder, list>=clean>=save
                # C:/_Data/AA1/Engineering/SCR_070/2024/11/19/Logs By Part
                # C:/Root 0->Files in _Data /depth 1 -> Files inAA1/2->Engineering/3->SCR_070/4->2024/5->11/6->19/7->Logs By Part
                # [6,3,3] '6' Means that files in folder'19'(depth 6) will be zipped with name of 'AA3_Engineering_SCR_070_2024_11_19-241220154726'
                    # First 3 means that the ziped file will be save in C:/_Data/AA1/Engineering/SCR_070/
                    # Second 3 means that the folder high than 3 but less or equil to 6 
                        # like 'C:/_Data/AA1/Engineering/SCR_070/2024'or'C:/_Data/AA1/Engineering/SCR_070/2024/11'or 'C:/_Data/AA1/Engineering/SCR_070/2024/11/19'
                        # if it is empty, it will be deleted.
        """
        self.flush_locker = flush_locker
        self.list_depth, self.clean_depth, self.save_depth = list_clean_saveDepth
        self.root_dir = root_dir
        self.folder_list = self.__get_all_folder()

    def __get_all_folder(self,
                         working_dir="",
                         rel_path: list[str] = [],
                         i=1) -> list[log_folder_dir]:
        """Traverse all folder in the path, --Private methord--

        Args:
            working_dir (str, optional): root folder input. Should be "".
            rel_path (list[str], optional): Should be [].
            i (int, optional): Should be 1.

        Returns:
            list[log_folder_dir]: _description_
        """
        empty_lis: list[str] = []
        if i > self.list_depth:
            return empty_lis
        folder_lis: list[self.log_folder_dir] = []
        if i == 1:
            folders = sorted(os.listdir(self.root_dir))
            working_dir = self.root_dir
        else:
            folders = sorted(os.listdir(working_dir))
        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(working_dir, folder)
            if os.path.isfile(root_add_folder):
                continue
            if i < self.list_depth:
                folder_lis = folder_lis + self.__get_all_folder(
                    root_add_folder, re_path_add, i + 1)
            else:
                folder_lis.append(
                    self.log_folder_dir(self.root_dir, re_path_add,
                                        self.save_depth))
        return folder_lis

    def clean_files(self, remain_time: int, match: list[str], mark_level: int):
        """Clean folder with specify condition

        Args:
            remain_time (int): Clean the file last for how long time
            match (list[str]): Match string
            mark_level (int): Mark '-cld'in which folder

        Returns:
            _type_: how many folders or files that cleaned
        """
        cleaned, skipped, ac = 0, 0, True
        for folder in self.folder_list:
            (cld, skd, ac) = folder.clean_folder(remain_time, match,
                                                 mark_level)
            if cld > 0:
                cleaned += cld
                skipped += skd
        return (cleaned, skipped, ac)

    def sevenzips(self, remain_time, zips_in_one_time, zip_Opts) -> int:
        """Archive Logs with 7za.exe

        Args:
            remain_time (_type_): _description_
            zips_in_one_time (int, optional): how many logs should be archived in this time. Defaults to 5.

        Returns:
            int: Archived QTY Out
                if count = -1 Zipped with Error
                if Count = -2 Zipped Terminated Because Other process is Running
        """
        count = 0
        for folder in self.folder_list:
            if count >= zips_in_one_time:
                break
            match (folder.sevenzip(remain_time, zip_Opts, self.flush_locker)):
                case 1:
                    count += 1
                case 0:  #0-> Nothing was zipped
                    pass
                case error:  # error -1 or -2
                    return error
        return count

    def delete_empty_folders(self,
                             working_dir="",
                             rel_path: list[str] = [],
                             i=1) -> list[log_folder_dir]:
        """Traverse all folder in the path, --Private methord--

        Args:
            working_dir (str, optional): root folder input. Defaults to "".
            rel_path (list[str], optional): Should be [].
            i (int, optional): Should be 1.

        Returns:
            list[log_folder_dir]: _description_
        """
        empty_lis: list[str] = []
        if i > self.list_depth:
            return empty_lis
        folder_lis: list[str] = []
        if i == 1:
            folders = sorted(os.listdir(self.root_dir))
            working_dir = self.root_dir
        else:
            folders = sorted(os.listdir(working_dir))
        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = '/'.join([working_dir, folder])
            if os.path.isfile(root_add_folder): continue
            if i <= self.list_depth:
                folder_lis = folder_lis + self.delete_empty_folders(
                    root_add_folder, re_path_add, i + 1)
                full_path = '/'.join([self.root_dir, *re_path_add])
                if i > self.clean_depth and len(os.listdir(full_path)) == 0:
                    while True:
                        try:
                            shutil.rmtree(full_path)
                        except:
                            mb.showwarning(local['Core_WarnT'],
                                           local['Core_DelErr2'] % full_path)
                            continue
                        print(local['Core_Dele_Done'] % full_path)
                        break

        return folder_lis


class AutoCleanZip:

    def __init__(self, root_dir: str, clean_zip_zipQTY: list[int],
                 list_clean_saveDepth: list[int], zip_Opts: int):
        """AutoCleanZip Init

        Args:
            root_dir (str): Root Folder of logs
            clean_zip_zipQTY (int list): Clean remain time, Zip Remain time, Zip qty in one run
            list_saveDepth(int list): Depth of List and save of the folder
            zip_Opts(List[str]):Zip args in list
        """

        self.started = False
        if not (list_clean_saveDepth[0] >= list_clean_saveDepth[1] >=
                list_clean_saveDepth[2]):
            mb.showwarning(local['Core_WarnT'], local['Core_InputErr'])
            return print(local['Core_InputErr'])
        self.clean_remain, self.zip_remain, self.zip_QTY = clean_zip_zipQTY
        self.zip_Opts = zip_Opts
        #Create Locker for avoiding Addtional work thread to work on same dir
        self.locker = root_dir + "/%s.txt" % local['Core_LockTXT']
        self.started = self.__start()

        if not self.started:
            mb.showwarning(local['Core_WarnT'], local['Core_ConflictErr'])
            print(local['Core_ConflictErr'])
        else:  # Get the list folder
            self.folder_lists = log_folder_dirs(root_dir, self.flush_locker,
                                                list_clean_saveDepth)

    def __start(self):
        # Check the lock and create the lock if it is not exist
        if os.path.exists(self.locker):
            try:
                os.remove(self.locker)
            except:
                return False
        with open(self.locker, 'a+', encoding='utf-8') as fs:
            fs.write(local['Core_LockC'])
        self.enable_locking = open(self.locker, 'a+')
        return True

    def flush_locker(self, updates: str):
        if not self.started: return
        self.enable_locking.write(updates)
        self.enable_locking.flush()
        return

    def stop(self):
        #Release the lock
        if not self.started: return
        if self.started:
            self.enable_locking.close()
            os.remove(self.locker)

    def clean(self, cleanTasks=[]):
        if not self.started: return
        if self.clean_remain <= 0: return print(local['Core_Clen_Disa1'])
        for clean_file, clean_match, mark_depth in cleanTasks:
            if mark_depth < 0:
                print(local['Core_Clen_Disa2'] % clean_file)
                continue
            if len(clean_match) <= 0 or len(clean_match) < mark_depth:
                print(local['Core_InputErr2'])
                continue
            print(local['Core_Clea_Start'] % clean_file)
            (cleaned, skipped, allCleaned) = self.folder_lists.clean_files(
                self.clean_remain, clean_match, mark_depth)
            print((local['Core_Clea_Succ'] %
                   (cleaned, self.clean_remain / 60)) if cleaned > 0 else (
                       local['Core_Clea_Zero']))
            if skipped > 0: print(local['Core_Clea_Skip'] % skipped)

    def zip(self):
        if not self.started: return
        if self.zip_QTY <= 0 or self.zip_remain <= 0:
            return print(local['Core_Zip_Disa'])
        print(local['Core_Zip_Start'])
        match self.folder_lists.sevenzips(self.zip_remain, self.zip_QTY,
                                          self.zip_Opts):
            case -1:
                print(local['Core_Zip_Stop'])
            case -2:
                mb.showwarning(local['Core_WarnT'], local['Core_ConflictErr'])
                print(local['Core_ConflictErr'])
            case 0:
                print(local['Core_Zip_Zero'])
            case archQTY:
                print(local['Core_Zip_Succ'] % archQTY)

    def remove_empty(self):
        if not self.started: return
        self.folder_lists.delete_empty_folders()
