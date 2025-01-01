# The list for Machines
g_machines = [{
    "machine":
    "Gen6AA",
    "list_clean_saveDepth": [4, 2, 2],
    "cleanTasks": [("SweepImgs", ['', 'Sweep_[1-9]+', r'([^\s]+\.bmp)$'], 1)]
}, {
    "machine": "Gen6EOL",
    "list_clean_saveDepth": [5, 3, 3],
    "cleanTasks": [("FEDumpImgs", [r'([^\s]+___EN\.bmp)$'], 0)]
}, {
    "machine": "Gen6.5AA",
    "list_clean_saveDepth": [6, 3, 3],
    "cleanTasks": []
}, {
    "machine": "Gen6.5EOL",
    "list_clean_saveDepth": [6, 3, 3],
    "cleanTasks": []
}, {
    "machine": "Gen6.5 AA Handling",
    "list_clean_saveDepth": [4, 3, 3],
    "cleanTasks": []
}]
