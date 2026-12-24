Attribute VB_Name = "EjecucionesGAMS"
Sub ejecutarGAMS()
Attribute ejecutarGAMS.VB_ProcData.VB_Invoke_Func = " \n14"
'
' ejecutarGAMS Macro
'
' Specifying 1 as the second argument opens the application in
' normal size and gives it the focus.
Dim RetVal

'v1.0
ReatVal = Shell("C:\modelo cemento\ejecutarmodelo.bat", 1)


'
End Sub

Sub ejecutarCalibracionGAMS()
'
' ejecutarCalibracionGAMS Macro
'
Dim RetVal

'v1.0 - nuevo directorio
ReatVal = Shell("C:\modelo cemento\calibrarmodelo.bat", 1)

'
End Sub
