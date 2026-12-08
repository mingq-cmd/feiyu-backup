Set sh = CreateObject("WScript.Shell")
sh.Run "cmd.exe /c " & Chr(34) & "powershell.exe -NoProfile -ExecutionPolicy Bypass -File ""C:\Users\17604\qqbot\sync-backup.ps1""" & Chr(34), 0, False
WScript.Quit 0