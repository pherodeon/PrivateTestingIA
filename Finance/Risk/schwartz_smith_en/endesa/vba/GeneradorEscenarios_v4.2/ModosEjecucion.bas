Attribute VB_Name = "ModosEjecucion"
Sub CalibrarCaso()
'
' CalibrarCaso Macro
'

Call EscribirGAMSInput
Call BorrarFicherosSalidas
Call ejecutarCalibracionGAMS
Call EsperaGAMS("./salidas/o_zonas.txt")
Call CargarCalibracion

'
End Sub


Sub GenerarEscenarios()

Call LeerDatosSeries
Call CalcularSeries
Call EscribirSalidas

End Sub

Public Sub SeleccionarArchivoDatos()
'v2.4 (Diego 2015/09/10): Inicio cambio a 64bits
  Dim CDAbrirArchivo As FileDialog
  Set CDAbrirArchivo = Application.FileDialog(msoFileDialogOpen)
  Call CDAbrirArchivo.Filters.Add("*.xlsx", "*.xlsx", 1)
  CDAbrirArchivo.Show
  If CDAbrirArchivo.SelectedItems.Count = 0 Then
    Exit Sub
  End If
  fSeleccionarArchivos.TBArchivoSalidas.Text = _
  CDAbrirArchivo.SelectedItems(1)
'v2.4 (Diego 2015/09/10): Fin cambio a 64bits

End Sub

