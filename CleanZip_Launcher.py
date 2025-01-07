######################################
# File Auto zip Main- By Yingest     #
#                                    #
#        The Main launcher           #
#                                    #
######################################

#! python3.13
from LogFileAutoCleanZip import AutoCleanZip, CleanTemp
from LogFileAutoCleanZip.simple_localization import local
from MachineList.MachineList import g_machines
from tkinter import filedialog, simpledialog, messagebox
import time, os, sys, getopt

# Zip default Argues; please refer to https://documentation.help/7-Zip-18.0/add1.html
g_zipArgvs = ['-t7z', '-mx5', '-mmt2']


def zip_Args_update(arg: str):  # To be edit if you modify default g_zipArgvs
    global g_zipArgvs
    if arg[0:2] == '-t':
        g_zipArgvs[0] = arg
    elif arg[0:3] == '-mx':
        g_zipArgvs[1] = arg
    elif arg[0:4] == '-mmt':
        g_zipArgvs[2] = arg
    else:
        g_zipArgvs.append(arg)


def wait_exit(wait_t, err):  # Print a message and exit with code
    errtxt = [
        'Laun_Help', 'Laun_InErr1', 'Laun_InErr2', 'Laun_InErr3',
        'Laun_InErr4', 'Laun_InErr5', 'Laun_SelErr'
    ]
    print(local[errtxt[err]] + "\n" + local['Laun_ExitWait'] % wait_t)
    time.sleep(wait_t)
    sys.exit(err)


def CleanZipMain(argv):
    print("""
    -<-<-<-<                                >->->->-  
  ->->->->      CleanZip Tool is RUNNING      <-<-<-<-
    -<-<-<-<                  -- by Yingest >->->->-
    """)
    # --*- Default settings for mannual mode -*--
    clean_t, zip_t, wait_t = 10, 20, 10  # Time setup for clean zip and wait in Second
    zip_qty = 5  # Max Quality of zip files will be created
    # --*- Analysis the Argures -*--
    try:
        err = 0  # Refer to the error type
        opts, _ = getopt.getopt(argv, "m:d:t:q:z:l:ch",
                                ["machine=", "directory="])
        for opt, arg in opts:
            match opt:
                case '-m' | '--machine':
                    err = 1
                    mType = int(arg)
                case '-d' | '--directory':
                    root_dir = arg
                case '-t':  #format is '-t-c10-z100-w5' or '-tc10 -tz100'
                    err = 2
                    ars = arg.split('-')
                    for ar in ars:
                        if ar.startswith('c'): clean_t = int(ar[1:])
                        elif ar.startswith('z'): zip_t = int(ar[1:])
                        elif ar.startswith('w'): wait_t = int(ar[1:])
                case '-q':
                    err = 3
                    zip_qty = int(arg)
                case '-z':  #format is '-z-mmt2-mx5' or '-zmmt2 -zmx5'
                    ars = arg.split('-')
                    for ar in ars:
                        if ar != "": zip_Args_update('-' + ar)
                case '-l':
                    err = 4
                    local.change_language(arg)
                case '-c':
                    CleanTemp()
                case '-h':
                    return print(local['Laun_Help'])
    except getopt.GetoptError as e:
        print(f"Error parsing arguments: {e}")
        wait_exit(wait_t, err)
    # If the machine is not in argues, we need to input mannually
    if 'mType' not in locals():
        mlists = local['Laun_SelC'] % (len(g_machines) - 1, " " * 60)
        for i, man in enumerate(g_machines):
            mlists += "    %d  ->   %s;\n" % (i, man['machine'])
        mType = simpledialog.askinteger(local['Laun_SelT'], mlists)
        if mType is None: return print(local['Laun_SelCan'])
    if not (0 <= mType < len(g_machines)):  # Check the machine input is valid
        messagebox.showwarning(local['Laun_WarT'], local['Laun_SelErr'])
        wait_exit(wait_t, 6)
    else:
        print(local['Laun_SeldM'] + str(g_machines[mType]['machine']))
    # If the directory is not in argues, we need to input mannually
    if 'root_dir' not in locals(): root_dir = filedialog.askdirectory()
    if not (os.path.exists(root_dir) and os.path.isdir(root_dir)):
        wait_exit(wait_t, 5)
    else:
        print(local['Laun_SeldD'] + root_dir)
    # --*- Process Start -*--
    lcs = g_machines[mType]['list_clean_saveDepth']
    if not (lcs[0] >= lcs[1] >= lcs[2]):
        messagebox.showwarning("⚠︎", local['Core_InputErr'])
        return print(local['Core_InputErr'])
    process = AutoCleanZip(root_dir, [clean_t, zip_t, zip_qty],
                           g_machines[mType]['list_clean_saveDepth'],
                           g_zipArgvs)
    if not process.started:  # Check if it is started
        messagebox.showwarning("⚠︎", local['Core_ConflictErr'])
        print(local['Core_ConflictErr'])
        sys.exit(0)
    process.clean(g_machines[mType]['cleanTasks'])  # Start Clean
    process.zip()  # Strat Zip process
    process.remove_empty()  # Clean the empty folders caused by zip action.
    process.stop()  # Should run after all the work done.
    print(local['Laun_DoneWait'] %
          wait_t if wait_t > 0 else (local['Laun_Done']))
    time.sleep(wait_t)


if __name__ == "__main__":
    CleanZipMain(sys.argv[1:])
