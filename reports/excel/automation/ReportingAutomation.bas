Attribute VB_Name = "ReportingAutomation"
Option Explicit

' Refresh source connections, wait for asynchronous queries and refresh pivots.
Public Sub RefreshOperationalReport()
    Dim ws As Worksheet
    Dim pt As PivotTable
    On Error GoTo Failed
    Application.ScreenUpdating = False
    ThisWorkbook.RefreshAll
    Application.CalculateUntilAsyncQueriesDone
    For Each ws In ThisWorkbook.Worksheets
        For Each pt In ws.PivotTables
            pt.RefreshTable
        Next pt
    Next ws
    Application.CalculateFull
    Application.ScreenUpdating = True
    If ThisWorkbook.Worksheets("Audit").Range("E18").Value2 <> "PASS" Then
        MsgBox "Refresh completed, but reconciliation failed. Inspect Audit.", vbExclamation
        Exit Sub
    End If
    MsgBox "Refresh and warehouse reconciliation passed.", vbInformation
    Exit Sub
Failed:
    Application.ScreenUpdating = True
    MsgBox "Refresh failed: " & Err.Description, vbCritical
End Sub

' Export only the dashboard, and only after refresh and reconciliation.
Public Sub ExportDashboardPDF()
    Dim output As String
    On Error GoTo Failed
    If Len(ThisWorkbook.Path) = 0 Then
        MsgBox "Save the workbook first.", vbExclamation
        Exit Sub
    End If
    Application.CalculateUntilAsyncQueriesDone
    Application.CalculateFull
    If ThisWorkbook.Worksheets("Audit").Range("E18").Value2 <> "PASS" Then
        MsgBox "Export blocked: reconciliation is not PASS.", vbExclamation
        Exit Sub
    End If
    output = ThisWorkbook.Path & Application.PathSeparator & _
             "IM_Operational_Dashboard_" & Format(Now, "yyyymmdd_hhnnss") & ".pdf"
    If Len(Dir(output)) > 0 Then
        MsgBox "Output already exists. Try again in one second.", vbExclamation
        Exit Sub
    End If
    ThisWorkbook.Worksheets("Dashboard").ExportAsFixedFormat _
        Type:=xlTypePDF, Filename:=output, Quality:=xlQualityStandard, _
        IncludeDocProperties:=True, IgnorePrintAreas:=False, OpenAfterPublish:=False
    MsgBox "Dashboard saved: " & output, vbInformation
    Exit Sub
Failed:
    MsgBox "Export failed: " & Err.Description, vbCritical
End Sub
