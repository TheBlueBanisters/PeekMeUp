Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
venvPyw = dir & "\.venv\Scripts\pythonw.exe"
If fso.FileExists(venvPyw) Then
    pyw = venvPyw
Else
    pyw = "pythonw.exe"
End If
shell.CurrentDirectory = dir
shell.Run """" & pyw & """ """ & dir & "\main.py""", 0, False
