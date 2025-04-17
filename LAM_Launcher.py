######################################
# File Auto zip Main- By Yingest     #
#                                    #
#        The Main launcher           #
#                                    #
######################################

#! python3.13
import sys
import time
from Modules import LogArchiveManager


def ArchiveMain(argv):
    with LogArchiveManager("machines.yaml", argv) as lam:
        lam.run()


if __name__ == "__main__":
    ArchiveMain(sys.argv[1:])
