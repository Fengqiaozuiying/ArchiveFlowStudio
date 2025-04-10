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
        if lam.started:
            lam.ccTasks()  # Start Clean
            lam.archive()  # Strat Zip process
            lam.remove_empty()  # Clean the empty folders caused by zip action.


if __name__ == "__main__":
    ArchiveMain(sys.argv[1:])
