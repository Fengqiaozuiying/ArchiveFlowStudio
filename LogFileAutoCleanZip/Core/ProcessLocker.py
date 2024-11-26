import os


class locker:

    def __init__(self, root_path: str):
        self.root_path = root_path
        self.working = self.root_path + "\\ArchivingOngoing_By_Yingest.txt"
        self.check = self.__check_or_create()

    def __check_or_create(self):
        if os.path.exists(self.working):
            try:
                os.remove(self.working)
            except:
                return False

        with open(self.working, 'a+', encoding='utf-8') as fs:
            fs.write(
                "The Existing of this file represents that the archiving activity is running!!!      --By Yingest"
            )
        self.open_working = open(self.working)
        return True

    def release(self):
        if self.check:
            self.open_working.close()
            os.remove(self.working)
