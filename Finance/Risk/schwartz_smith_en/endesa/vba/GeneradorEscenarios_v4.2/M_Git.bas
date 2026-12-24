Attribute VB_Name = "M_Git"
Option Explicit
' this module REQUIRES:
'   Microsoft visual basic for applications extensibility 5.3
'   Microsoft scripting runtime
'   M_Files.DeleteFile
'   M_Files.IsFile

' Module constants
Private Const S_GIT_WBK_REF_NAME As String = "CODEX-Master"
Private Const S_GIT_WBK_REF_EXT As String = ".xlsb"


Public Function check_full_workbook_backup()
    If curr_path_is_git() Then
        Call full_workbook_backup
    End If
End Function

Private Function curr_path_is_git() As Boolean
    Dim is_git As Boolean
    
    ' IMP:
    ' If "whos git is ok" Then
    '     shell('git rev-parse --git-dir') returns .git folder location
    
    is_git = IsFile(ThisWorkbook.Path & "\.gitignore") And _
        Dir(ThisWorkbook.Path & "\.git\", vbDirectory) <> vbNullString And _
        (ThisWorkbook.Name = S_GIT_WBK_REF_NAME & S_GIT_WBK_REF_EXT)
    
    curr_path_is_git = is_git
End Function
Private Function test_curr_path_is_git()
    Dim is_git As Boolean
    is_git = curr_path_is_git()
    Debug.Print is_git
End Function

Private Sub full_workbook_backup()
    Call CleanBackupDir
    Call Export_all_Modules_from_this_wbk
    Call ExportWbkNames
    Call ExportValidations
    Call ExportOleObjects
    ' TODO: Backup auxiliary io tables to git
    '  sth like export csv tables but writing formulas
End Sub

Private Function get_backup_dir() As String
    Dim s_dir_out As String
    
    s_dir_out = ThisWorkbook.Path & "\" & "endesa\"
    If Dir(s_dir_out, vbDirectory) = vbNullString Then MkDir s_dir_out
    
    s_dir_out = s_dir_out & "vba\"
    If Dir(s_dir_out, vbDirectory) = vbNullString Then MkDir s_dir_out
    
    s_dir_out = s_dir_out & Left(ThisWorkbook.Name, Len(ThisWorkbook.Name) - 5) & "\"
    If Dir(s_dir_out, vbDirectory) = vbNullString Then MkDir s_dir_out
    
    get_backup_dir = s_dir_out
End Function

' Deletes previous backup files before writing a new backup
'  to avoid keeping old files
Private Sub CleanBackupDir()
    Dim s_dir_out As String
    
    s_dir_out = get_backup_dir()
    
    Call DeleteFile(s_dir_out & "*.csv")
    Call DeleteFile(s_dir_out & "*.bas")
    Call DeleteFile(s_dir_out & "*.cls")
    Call DeleteFile(s_dir_out & "*.frm")
End Sub

' https://www.experts-exchange.com/articles/1457/Automate-Exporting-all-Components-in-an-Excel-Project.html
Private Sub Export_all_Modules_from_this_wbk()
     
    Dim VBComp As VBIDE.VBComponent
    Dim fName As String, ext As String
    
    Dim s_workbook As String
    Dim s_dir_out  As String
    
    s_workbook = ThisWorkbook.Name
    s_dir_out = get_backup_dir()

    'Export all non-blank components to the directory
    For Each VBComp In Workbooks(s_workbook).VBProject.VBComponents
        If VBComp.CodeModule.CountOfLines > 0 Then
            'Determine the standard extention of the exported file.
            'These can be anything, but for re-importing, should be the following:
            Select Case VBComp.Type
                Case vbext_ct_ClassModule: ext = ".cls" 'vbNullString '
                Case vbext_ct_Document: ext = ".cls" 'vbNullString '
                Case vbext_ct_StdModule: ext = ".bas"
                Case vbext_ct_MSForm: ext = vbNullString '".frm" '
                Case Else: ext = vbNullString
            End Select
            If ext <> vbNullString Then
                fName = s_dir_out & "\" & VBComp.Name & ext
                'Overwrite the existing file
                'Alternatively, you can prompt the user before killing the file.
                If Dir(fName, vbNormal) <> vbNullString Then Kill (fName)
                VBComp.Export (fName)
            End If
        End If
    Next VBComp
End Sub

'adapted from:
' code posted by J.E. McGimpsey 2005-02-03
' https://www.mcgimpsey.com/excel/index.html
' www.contextures.com
Private Sub ExportValidations()
    
    Dim sVal(0 To 3) As Variant
    Dim rValidation As Range
    Dim rCell As Range
    Dim curr_ws As Worksheet
    'Dim lRow, lCol As Long
    Dim sC As String
    Dim strDV As String
    
    Dim backup_dir As String
    Dim fso As Scripting.FileSystemObject
    Dim file_out As TextStream
    
    backup_dir = get_backup_dir()
    Set fso = New Scripting.FileSystemObject
    Set file_out = fso.CreateTextFile(backup_dir & "validations.csv", True)
    
    For Each curr_ws In ThisWorkbook.Sheets
        Set rValidation = Nothing
        On Error Resume Next
        Set rValidation = curr_ws.Cells.SpecialCells(xlCellTypeAllValidation)
        On Error GoTo 0
        If Not rValidation Is Nothing Then
            'lRow = Hoja_Misc.Range("Misc_Valid").row + 1
            'lCol = Hoja_Misc.Range("Misc_Valid").Column
            For Each rCell In rValidation
                With rCell.Validation
                    sVal(0) = Choose(.Type + 1, "Input Only", _
                        "Whole Number", "Decimal", "List", "Date", _
                        "Time", "Text Length", "Custom")
                    sVal(1) = .Formula1
                    sVal(2) = .Formula2
            
                    Select Case .Type
                    Case xlValidateWholeNumber, xlValidateDecimal, _
                        xlValidateDate, xlValidateTime, xlValidateCustom
                        Select Case .Operator
                        Case xlAnd
                            strDV = "Between" & sC & sVal(1) & sC & "And" & sC & sVal(2)
                        Case xlNotBetween
                            strDV = "Not Between" & sC & sVal(1) & sC & "And" & sC & sVal(2)
                        Case xlEqual
                            strDV = "Equal to" & sC & sVal(1)
                        Case xlNotEqual
                            strDV = "Not Equal to" & sC & sVal(1)
                        Case xlGreater
                            strDV = "Greater Than" & sC & sVal(1)
                        Case xlLess
                            strDV = "Less Than" & sC & sVal(1)
                        Case xlGreaterEqual
                            strDV = "Greater Than or Equal to" & sC & sVal(1)
                        Case xlLessEqual
                            strDV = "Less Than or Equal to" & sC & sVal(1)
                        Case Else
                            strDV = sVal(1)
                        End Select
                    Case Else
                        strDV = "'" & sVal(1)
                    End Select
                End With
                
                'Output results:
                'With Hoja_Misc
                '    .Range(.Cells(lRow, lCol), .Cells(lRow, lCol + 3)).Value = _
                '        Array(curr_ws.Name, rCell.Address(False, False), sVal(0), strDV)
                'End With
                
                file_out.WriteLine curr_ws.Name & ";" & rCell.Address(False, False) & ";" & sVal(0) & ";" & strDV
                
                Erase sVal
                'lRow = lRow + 1
            Next rCell
        End If
    Next
    
    file_out.Close
    Set file_out = Nothing
    Set fso = Nothing


End Sub

Private Sub ExportWbkNames()

    Dim named_range As Name
    Dim range_name, range_cells As String
    
    Dim backup_dir As String
    Dim fso As Scripting.FileSystemObject
    Dim file_out As TextStream
    
    backup_dir = get_backup_dir()
    Set fso = New Scripting.FileSystemObject
    Set file_out = fso.CreateTextFile(backup_dir & "namedRanges.csv", True)
    
    For Each named_range In ThisWorkbook.Names
        range_name = named_range.Name
        range_cells = named_range.RefersTo
        file_out.WriteLine range_name & ";" & range_cells
    Next
    
    file_out.Close
    Set file_out = Nothing
    Set fso = Nothing

End Sub

Private Sub ExportOleObjects()

    Dim b_pc As Boolean
    Dim OleObj As OLEObject
    Dim curr_ws As Worksheet
    Dim backup_dir As String
    
    Dim fso As Scripting.FileSystemObject
    Dim file_out As TextStream
    
    backup_dir = get_backup_dir()
    Set fso = New Scripting.FileSystemObject
    Set file_out = fso.CreateTextFile(backup_dir & "oleObjects.csv", True)
    
    For Each curr_ws In ThisWorkbook.Sheets

        b_pc = curr_ws.ProtectContents
        curr_ws.Unprotect
        
        For Each OleObj In curr_ws.OLEObjects
            
            file_out.WriteLine curr_ws.Name _
                & ";" & OleObj.Name _
                & ";" & OleObj.Width _
                & ";" & OleObj.Height _
                & ";" & OleObj.Left _
                & ";" & OleObj.Top
        Next
        
        If b_pc Then curr_ws.Protect
    Next
    
    file_out.Close
    Set file_out = Nothing
    Set fso = Nothing

End Sub

'This funcion should be modified to point to csv file instead of table
'Public Sub RestoreOleObjects()
'
'    Dim OleObj As OLEObject
'    Dim iOleObj, iRow, iCol, iSheet As Long
'    Dim sOleObj, sSheet As String
'    Dim bScrStatus As Boolean
'
'    bScrStatus = Application.ScreenUpdating
'    Application.ScreenUpdating = False
'
'    With Hoja_Git
'
'        iRow = .Range("git_OleObj_head").row + 1
'        iCol = .Range("git_OleObj_head").Column
'        iOleObj = 1
'
'        Do While .Cells(iRow + iOleObj, iCol).Value <> ""
'            sSheet = .Cells(iRow + iOleObj, iCol).Value
'            sOleObj = .Cells(iRow + iOleObj, iCol + 1).Value
'            if OleObj exists Then
'               Set OleObj = ThisWorkbook.Sheets(sSheet).OLEObjects(sOleObj)
'               OleObj.Width = .Cells(iRow + iOleObj, iCol + 2).Value
'               OleObj.Height = .Cells(iRow + iOleObj, iCol + 3).Value
'               OleObj.Left = .Cells(iRow + iOleObj, iCol + 4).Value
'               OleObj.Top = .Cells(iRow + iOleObj, iCol + 5).Value
'               iOleObj = iOleObj + 1
'            End If
'        Loop
'
'    End With
'
'    ' Force excel to refresh screen
'    ActiveWindow.SmallScroll down:=1
'    ActiveWindow.SmallScroll up:=1
'    Application.ScreenUpdating = bScrStatus
'
'End Sub




