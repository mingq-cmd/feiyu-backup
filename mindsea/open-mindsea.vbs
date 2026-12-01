Set sh = CreateObject("WScript.Shell")
py = "C:\Users\17604\AppData\Local\Programs\DeepSeek Harness\resources\runtime\primary-runtime\dependencies\python\python.exe"
folder = "C:\Users\17604\qqbot\mindsea"
logPath = folder & "\open-log.txt"

On Error Resume Next
code = sh.Run("""" & py & """ """ & folder & "\visualize.py""", 0, True)
If Err.Number <> 0 Then
  fso = CreateObject("Scripting.FileSystemObject")
  fso.CreateTextFile(logPath, True).WriteLine "Run error: " & Err.Description
Else
  fso = CreateObject("Scripting.FileSystemObject")
  fso.CreateTextFile(logPath, True).WriteLine "exit code: " & code
End If
On Error GoTo 0

sh.Run """" & folder & "\mindsea.html""", 1, False
