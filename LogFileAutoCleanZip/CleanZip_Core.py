######################################
# File Auto zip Core - By Yingest    #
#                                    #
# The core class for zip and clean   #
#                                    #
######################################

#! python3.13
import os
import time
import shutil
import re
import logging
from subprocess import Popen, PIPE
from tkinter import messagebox as mb
from .simple_localization import local

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s')

# Global setup for the file
# Path of 7za
PATH_7ZA = r'.\LogFileAutoCleanZip\7z2201-extra\7za.exe'


class LogFolderDir:
    """Class representing a log folder directory."""

    def __init__(self, root: str, relative_path: list[str], save_depth: int):
        """
        Initialize a LogFolderDir instance.

            Args:
                root (str): The root directory path.
                    C:\\Log Root=root \\ Project=Depth 1 \\ year=Depth 2...
                    C:\\Log Root\\Project\\year\\month\\day
                relative_path (list[str]): The relative path of the log folder as a list of strings.
                save_depth (int): The depth at which the log folder should be saved.
            """
        self.new_name = '_'.join(
            relative_path)  # Folder name format: 2024_12_24...
        self.path = os.path.join(root, *relative_path)
        self.target_path = os.path.join(root, *relative_path[:save_depth])
        self.m_time = os.stat(self.path).st_mtime

    def clean_folder(self,
                     time_limit: int,
                     match_str: list[str],
                     mark_level: int,
                     re_ph: list[str] = None) -> tuple[int, int, bool]:
        """
        Clean the folder based on specified conditions.

        Args:
            time_limit (int): Time limit in seconds.
            match_str (list[str]): List of strings to match.
            mark_level (int): The level at which to mark the folder.
            re_ph (list[str], optional): Relative path components.

        Returns:
            tuple[int, int, bool]: Number of files cleaned, skipped, and whether all files were cleaned.
        """
        if re_ph is None:
            re_ph = []
        mark = '-cleaned'
        cleaned, skipped, all_cleaned = 0, 0, True
        current_time = int(time.time())
        match_level = len(match_str)

        if match_level <= 0 or match_level < mark_level:
            return -1, 0, False

        ab_ph = os.path.join(self.path, *re_ph)
        if mark_level == 0 and ab_ph.endswith(mark):
            return 0, 0, True

        for file_name in os.listdir(ab_ph):
            file_abph = os.path.join(ab_ph, file_name)
            if re.search(match_str[0], file_name):
                if match_level == 1:
                    file_time = int(os.stat(file_abph).st_mtime)
                    if current_time - file_time < time_limit:
                        all_cleaned = False
                        continue
                    if self._delete_file_or_folder(file_abph):
                        cleaned += 1
                    else:
                        skipped += 1
                        all_cleaned = False
                else:
                    if os.path.isdir(file_abph):
                        cld, skd, ac = self.clean_folder(
                            time_limit, match_str[1:], mark_level - 1,
                            [*re_ph, file_name])
                        if cld >= 0:
                            cleaned += cld
                            skipped += skd
                            all_cleaned = all_cleaned and ac

        if mark_level == 0 and all_cleaned:
            try:
                os.rename(ab_ph, ab_ph + mark)
            except Exception as e:
                logging.error(f"Error renaming folder: {e}")
                all_cleaned = False
            if not re_ph: self.path = ab_ph + mark

        return cleaned, skipped, all_cleaned

    def sevenzip(self, remain_time: int, zip_opts: str, flush_locker) -> int:
        """
        Archive files using 7za.exe.

        Args:
            remain_time (int): Time to archive.
            zip_opts (str): Options for 7za.
            flush_locker: Function to update progress.

        Returns:
            int: Status code (0: skipped, 1: success, -1: error, -2: process conflict).
        """
        if (time.time() - self.m_time) <= remain_time:
            return 0  # File is not old enough

        list_txt = os.path.join(self.path, "Files List_by Yingest.txt")
        if os.path.exists(list_txt):
            try:
                os.remove(list_txt)
            except Exception as e:
                logging.error(f"Error removing file: {e}")
                return -2

        new_path_name = os.path.join(
            self.target_path,
            f"{self.new_name}-{time.strftime('%y%m%d%H%M%S', time.localtime())}"
        )
        zip_type = "7z" if "-t" not in zip_opts else re.search(
            r'-t(\S+)', zip_opts).group(1)
        zip_txt = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} {self.path} ==> {new_path_name}.{zip_type}"
        flush_locker(f"\n{zip_txt}  ⋙")

        with open(list_txt, 'w', encoding='utf-8') as fs:
            fs.write(
                f"Files List  _  by Yingest\n{zip_txt}\r\nZipped Items:\n" +
                '\n'.join(os.listdir(self.path)))
        alt = open(list_txt)
        # 7za cmd= exepath + switch + newzipname + oldPath
        # Please refer to https://documentation.help/7-Zip-18.0/index6.html for support.
        cmd = f'"{PATH_7ZA}" a -bso1 -bsp1 -bse1 {zip_opts} "{new_path_name}" "{self.path}"'
        global percent
        percent = 0

        def working_sign():
            loca, i, size, dire, a = 0, 0, 30, 1, ""
            global percent
            b = [
                "| ><   |", "| <>   |", "|<  >  |", "|>   > |", "| >   >|",
                "|  >  <|", "|   >< |", "|   <> |", "|  <  >|", "| <   <|",
                "|<   < |", "|>  <  |"
            ]
            while True:
                a = '█' * int(percent / 100 *
                              size) + " " * (size - int(percent / 100 * size))
                a = a[0:loca] + (">" if dire == 1 else "<") + a[loca + 1:]
                yield "|" + a + b[i % 12]
                i += 1
                if loca + dire >= size or loca + dire < int(
                        percent / 100 * size):
                    dire *= -1
                else:
                    loca += dire

        # 7za cmd= exepath + switch + newzipname + oldPath
        print("\n--ZipStart...")
        zipstartT = time.perf_counter()
        with Popen(cmd, stdout=PIPE, bufsize=1,
                   universal_newlines=True) as ret:
            flash, disp, total, done = "", "", "", 0
            sign = working_sign()
            for line in ret.stdout:
                li = line.rstrip()
                timing = time.perf_counter() - zipstartT
                timetake = f"<{int(timing//3600):02d}:{int(timing% 3600//60):02d}:{int(timing % 60):02d}>"
                if li.startswith("7-Zip") or not li.replace(" ", ""):
                    # r"7-Zip (a) 22.01 (x86) : Copyright (c) 1999-2022 Igor Pavlov : 2022-07-15"
                    continue
                elif li.startswith("Everything is Ok"):
                    li = f"'{self.path}' zipped without issue in {timetake}."
                matches = re.search(r"M?%?\s+\d*\s*(Scan|\+)\s+", li)
                out = [s for s in li.split(" ") if s.strip()]
                if li == "  0%":
                    percent = 0
                    disp = f"{next(sign)}{0:0{len(total)}d}/{total}[00%]{timetake}"
                    print(flash + disp, end='')
                    flash = "\r" + len(disp) * " " + "\r"
                elif matches:
                    match matches.group(1):
                        case "+":
                            # r"  0% + 05\7607531C30005131_20250105_T_ . _20250105T150138931_15139080.bmp"
                            # r"  3% 1 + 31\C0D4012436317105_C159101CE0 . _144921-cleaned\0001465626.avi"
                            # r" 97% 29 + 31\C0D4012436317111_C159101CE013 . C159101CE0130100_1_0001465644.bmp"
                            percent = int(out[0][:-1])
                            mat = re.search(r"%\s+(\d+)\s*+\+", li)
                            done = (int(mat.group(1)) if mat else 0)
                            status = f" {done:0{len(total)}d}/{total}[{percent:02d}%] "
                            disp = f"{next(sign)}{status}{timetake} + ..{(out[-1])[-25:]}"
                        case "Scan":
                            # r"  0M Scan  C:\Users\tding1\Downloads\_Data . GHT\Engineering\SCR_070\2025\01\"
                            # r"10566M 3361 Scan  E:\data\EOL2\FLATFIELD_2\Pro . 05491_20240924_T_105208\DSNU\"
                            # r"  0M Removing C:\Users\tding1\Downloads\AA . 31\31_12_2024_ResultsLog.csv"
                            mat = re.search(r"M\s+(\d+)\s*Scan", li)
                            done = (int(mat.group(1)) if mat else 0)
                            disp = f"|Scanning...| {out[0]}/{done}  S ..{(out[-1])[-25:]} in {timing} S"
                    print(flash + disp, end='')
                    flash = "\r" + len(disp) * " " + "\r"
                else:
                    print(flash + li)
                    flash = ""
                if li.startswith("Add new data to archive:"):
                    # r"Add new data to archive: 161 folders, 513 files, 3332519101 bytes (3179 MiB)"
                    mat = re.search(r'(\d+)\s+files', li)
                    # r'Archive size: 351714273 bytes (336 MiB)'
                    if mat: total = str(mat.group(1))
                if li.startswith("Archive size:"): alt.close()
                # r"Archive size: 351714273 bytes (336 MiB)"
        if ret.returncode == 0:
            while True:
                try:
                    if os.path.isfile(self.path):
                        os.remove(self.path)
                    else:
                        shutil.rmtree(self.path)
                except:
                    mb.showwarning("⚠︎", local['Core_DelErr1'] % self.path)
                    continue
                break
            print("...ZipEnd---\n")
            flush_locker("  ✅")
            return 1
        else:
            logging.error(f"Zip Error Occurred: {ret.returncode}")
            flush_locker(f"⚠︎{ret.returncode}")
            print("...ZipEndwithError---")
            return -1

    def _delete_file_or_folder(self, path: str) -> bool:
        """Delete a file or folder."""
        try:
            if os.path.isfile(path):
                os.remove(path)
            else:
                shutil.rmtree(path)
            return True
        except Exception as e:
            logging.error(f"Error deleting {path}: {e}")
            return False

    def _execute_7zip_command(self, cmd: str) -> int:
        """Execute a 7zip command."""
        with Popen(cmd, stdout=PIPE, bufsize=1,
                   universal_newlines=True) as ret:
            for line in ret.stdout:
                logging.info(line.rstrip())
        return ret.returncode


class LogFolderDirs:
    """Class to manage multiple log folders."""

    def __init__(self, root_dir: str, flush_locker,
                 list_clean_saveDepth: list[int]):
        """
        Initialize a LogFolderDirs instance.

        Args:
            root_dir (str): Root directory path.
            flush_locker: Function to update progress.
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
        self.folder_list = self._get_all_folders()

    def _get_all_folders(self,
                         working_dir="",
                         rel_path=None,
                         depth=1) -> list[LogFolderDir]:
        """Traverse all folders in the path."""
        if rel_path is None:
            rel_path = []
        if depth > self.list_depth:
            return []

        folders = sorted(
            os.listdir(working_dir if depth > 1 else self.root_dir))
        folder_list = []

        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(
                working_dir if depth > 1 else self.root_dir, folder)
            if os.path.isfile(root_add_folder):
                continue
            if depth < self.list_depth:
                folder_list.extend(
                    self._get_all_folders(root_add_folder, re_path_add,
                                          depth + 1))
            else:
                folder_list.append(
                    LogFolderDir(self.root_dir, re_path_add, self.save_depth))

        return folder_list

    def clean_files(self, remain_time: int, match: list[str],
                    mark_level: int) -> tuple[int, int, bool]:
        """Clean folder with specify condition

        Args:
            remain_time (int): Clean the file last for how long time
            match (list[str]): Match string
            mark_level (int): Mark '-cld'in which folder

        Returns:
            _type_: how many folders or files that cleaned
        """
        cleaned, skipped, all_cleaned = 0, 0, True
        for folder in self.folder_list:
            cld, skd, ac = folder.clean_folder(remain_time, match, mark_level)
            if cld > 0:
                cleaned += cld
                skipped += skd
                all_cleaned = all_cleaned and ac
        return cleaned, skipped, all_cleaned

    def sevenzips(self, remain_time: int, zips_in_one_time: int,
                  zip_opts: str) -> int:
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
            if count == 0:
                print(
                    "7-Zip (a) 22.01 (x86) : Copyright (c) 1999-2022 Igor Pavlov : 2022-07-15"
                )
            if count >= zips_in_one_time:
                break
            result = folder.sevenzip(remain_time, zip_opts, self.flush_locker)
            if result == 1: count += 1
            elif result in (-1, -2):
                return result
        return count

    def delete_empty_folders(self, working_dir="", rel_path=None, depth=1):
        """
        Delete empty folders.

        Args:
            working_dir (str, optional): root folder input. Defaults to "".
            rel_path (list[str], optional): Should be [].
            i (int, optional): Should be 1.

        Returns:
            list[log_folder_dir]: _description_
        """
        if rel_path is None:
            rel_path = []
        if depth > self.list_depth:
            return

        folders = sorted(
            os.listdir(working_dir if depth > 1 else self.root_dir))
        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(
                working_dir if depth > 1 else self.root_dir, folder)
            if os.path.isfile(root_add_folder):
                continue
            if depth <= self.list_depth:
                self.delete_empty_folders(root_add_folder, re_path_add,
                                          depth + 1)
                full_path = os.path.join(self.root_dir, *re_path_add)
                if depth > self.clean_depth and not os.listdir(full_path):
                    while True:
                        try:
                            shutil.rmtree(full_path)
                            print(f"[DEL]: {full_path}")
                            break
                        except Exception as e:
                            logging.error(f"Error deleting folder: {e}")

        return


class AutoCleanZip:

    def __init__(self, root_dir: str, clean_zip_zipQTY: list[int],
                 list_clean_saveDepth: list[int], zip_Opts: list[str]):
        """AutoCleanZip Init

        Args:
            root_dir (str): Root Folder of logs
            clean_zip_zipQTY (int list): Clean remain time, Zip Remain time, Zip qty in one run
            list_saveDepth(int list): Depth of List and save of the folder
            zip_Opts(List[str]):Zip args in list
        """
        self._validate_depth_parameters(list_clean_saveDepth)
        self.clean_remain, self.zip_remain, self.zip_QTY = clean_zip_zipQTY
        self.zip_Opts = " ".join(zip_Opts)
        self.lockTXT = os.path.join(root_dir, local['Core_LockTXT'] + ".txt")
        self.started = self._start()

        if self.started:  # Get the list folder
            self.folder_lists = LogFolderDirs(root_dir, self._flush_locker,
                                              list_clean_saveDepth)

    def _validate_depth_parameters(self, depth_list: list[int]) -> None:
        if not (depth_list[0] >= depth_list[1] >= depth_list[2]):
            raise ValueError("Error: Invalid parameter input;" +
                             "Require: list_depth>=clean_depth>=save_depth")

    def _start(self) -> bool:
        # Check the lock and create the lock if it is not exist
        if os.path.exists(self.lockTXT):
            try:
                os.remove(self.lockTXT)
            except OSError:
                return False
        with open(self.lockTXT, 'w', encoding='utf-8') as fs:
            fs.write(local['Core_LockC'])
        self.locker = open(self.lockTXT, 'a+', encoding='utf-8')
        return True

    def _flush_locker(self, updates: str) -> None:
        if not self.started:
            raise ValueError("Error: AutoCleanZip not started.")
        self.locker.write(updates)
        self.locker.flush()
        return

    def stop(self) -> None:
        if not self.started:
            raise ValueError("Error: AutoCleanZip not started.")
        # Release the lock(and Delete the TXT File)
        if self.started:
            self.locker.close()
            os.remove(self.lockTXT)

    def clean(self, cleanTasks: list[tuple[str, list[str], int]] = []) -> None:
        if not self.started:
            raise ValueError("Error: AutoCleanZip not started.")
        if self.clean_remain <= 0:
            return print(local['Core_Clen_Disa1'])
        for clean_file, clean_match, mark_depth in cleanTasks:
            if mark_depth < 0:
                print(local['Core_Clen_Disa2'] % clean_file)
                continue
            if not clean_match or len(clean_match) < mark_depth:
                print(local['Core_InputErr2'])
                continue
            print(local['Core_Clea_Start'] % clean_file)
            cleaned, skipped, _ = self.folder_lists.clean_files(
                self.clean_remain, clean_match, mark_depth)
            print((local['Core_Clea_Succ'] %
                   (cleaned, self.clean_remain / 60)) if cleaned > 0 else (
                       local['Core_Clea_Zero']))
            if skipped > 0:
                print(local['Core_Clea_Skip'] % skipped)

    def zip(self):
        if not self.started:
            raise ValueError("Error: AutoCleanZip not started.")
        if self.zip_QTY <= 0 or self.zip_remain <= 0:
            return print(local['Core_Zip_Disa'])
        print(local['Core_Zip_Start'])
        match self.folder_lists.sevenzips(self.zip_remain, self.zip_QTY,
                                          self.zip_Opts):
            case -1:
                print(local['Core_Zip_Stop'])
            case -2:
                mb.showwarning("⚠︎", local['Core_ConflictErr'])
                print(local['Core_ConflictErr'])
            case 0:
                print(local['Core_Zip_Zero'])
            case archQTY:
                print(local['Core_Zip_Succ'] % archQTY)

    def remove_empty(self):
        if not self.started:
            raise ValueError("Error: AutoCleanZip not started.")
        self.folder_lists.delete_empty_folders()
