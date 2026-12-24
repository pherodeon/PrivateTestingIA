Attribute VB_Name = "FuncionesAuxiliares"
Sub BorrarFicherosSalidas()
  
  Close #1
  Open "./salidas/borrar.txt" For Output As #1
  Close #1
    
  Kill "./salidas/*.txt"

End Sub

Sub EsperaGAMS(ByVal s_fichero As String)

Dim i_time1 As Long
Dim i_time2 As Long

i_time1 = Timer

On Error Resume Next

Do
    i_time2 = Timer - i_time1
    Application.Wait Now + TimeSerial(0, 0, 1)
    Err.Clear
    Open s_fichero For Input As #1
    Close #1
Loop Until ((Err.Number = 0) Or (i_time2 > 20))

If i_time2 > 20 Then
    Call MsgBox("No se encuentra el fichero" + s_fichero, vbCritical, "ModeloCemento")
End If

End Sub


