Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "pythonw.exe collector_gui_optimized.py", 0, False
Set WshShell = Nothing

