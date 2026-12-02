Set objShell = CreateObject("WScript.Shell")
objShell.CurrentDirectory = "c:\Agentes\Beer_promo"
objShell.Run """C:\Users\Antigravity\AppData\Local\Programs\Python\Python312\pythonw.exe"" ""c:\Agentes\Beer_promo\watchdog.py""", 0, False
