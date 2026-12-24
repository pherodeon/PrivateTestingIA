Attribute VB_Name = "M_Files"
Option Explicit

'Public Function FileList(s_folder As String, Optional s_filter As String = "*.*") As Variant
'    Dim sTemp As String, sHldr As String
'    If Right$(s_folder, 1) <> "\" Then s_folder = s_folder & "\"
'    sTemp = Dir(s_folder & s_filter)
'    If sTemp = "" Then
'        FileList = False
'        Exit Function
'    End If
'    Do
'        sHldr = Dir
'        If sHldr = "" Then Exit Do
'        sTemp = sTemp & "|" & sHldr
'    Loop
'    FileList = Split(sTemp, "|")
'End Function
'
'Public Function FolderList(s_folder As String) As Variant
'    Dim fso As Object
'    Dim myBaseFolder As Object
'    Dim myFolder As Object
'    Dim sTemp As String
'    Set fso = CreateObject("scripting.filesystemobject")
'
'    Set myBaseFolder = fso.GetFolder(s_folder)
'    For Each myFolder In myBaseFolder.SubFolders
'        sTemp = sTemp & "|" & myFolder.Path
'    Next myFolder
'
'    FolderList = Split(sTemp, "|")
'End Function
'
'Public Sub MoveFile(s_archivo As String, s_directorio As String)
'    Dim obj_FSO As Object
''    ChDir "C:\"
''    If Right$(s_folder, 1) <> "\" Then fldr = s_folder & "\"
'    Set obj_FSO = CreateObject("Scripting.FileSystemObject")
'    On Error Resume Next
'    obj_FSO.MoveFile Source:=s_archivo, Destination:=s_directorio
'    Set obj_FSO = Nothing
'    If Err.Number = 53 Then MsgBox "El archivo no existe", vbCritical
'End Sub

Public Sub DeleteFile(ByVal target_file As String)
    If Dir(target_file, vbNormal) <> vbNullString Then Kill (target_file)
End Sub

Public Function IsFile(ByVal target_file As String) As Boolean
    If Dir(target_file, vbHidden) = "" Then
        IsFile = False
    Else
        IsFile = True
    End If
End Function

'Public Sub ChangePath(ByVal target_path As String)
'    If Dir(target_path, vbDirectory) = "" Then
'        Call MsgBox(target_path & Chr(13) & Chr(13) & "Specified directory does not exist.", vbExclamation)
'        End
'    End If
'    ChDrive Left(target_path, 1)
'    ChDir target_path
'End Sub
'
'Public Sub CheckDir(strPath As String)
'    Dim elm As Variant
'    Dim strCheckPath As String
'    Dim fso As New FileSystemObject
'
'    If Len(Dir(strPath, vbDirectory)) = 0 Then
'        strCheckPath = ""
'        For Each elm In Split(strPath, "\")
'            strCheckPath = strCheckPath & elm & "\"
'
'            ' Using MkDir does not close connection until excel is closed
'            ' If Len(Dir(strCheckPath, vbDirectory)) = 0 Then MkDir strCheckPath
'            ' Same using fso
'            If Not fso.FolderExists(strCheckPath) Then fso.CreateFolder strCheckPath
'        Next
'        Debug.Print "Created dir: " & strPath
'    End If
'End Sub

'Private Sub TestCheckDir()
'    Call CheckDir(ThisWorkbook.Path & "\test_dir\test_dir\")
'End Sub

' NOT RECOMMENDED
'Public Function getWbkPath() As String
'    Application.Volatile 'This command is very time consuming. The funcion is executed for EVERY change in wbk
'    getWbkPath = ThisWorkbook.Path & "\"
'End Function

