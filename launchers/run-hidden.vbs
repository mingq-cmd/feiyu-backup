' 无窗口启动：参数 1 = 要跑的命令
Set sh = CreateObject("WScript.Shell")
sh.Run WScript.Arguments(0), 0, False