Attribute VB_Name = "EscribirOutput"
Sub CargarCalibracion()
Attribute CargarCalibracion.VB_ProcData.VB_Invoke_Func = " \n14"
'
' CargarCalibracion Macro
'

Dim nFileNum As Integer
Dim lLineCount As Integer
Dim sTexT As String
Dim Codigo As Integer
Dim Ano As Integer
Dim NumAnos As Integer
Dim NumZonas As Integer

Sheets("MENU").Select
NumAnos = Cells(26, 3).Value
NumZonas = Cells(25, 3).Value


nFileNum = FreeFile

'Comentado en v2.0

'''Sheets("o_SalidasCalibración").Select
'''
'''Open "./salidas/o_zonas.txt" For Input As nFileNum
'''
'''lLineCount = 2
'''
'''Cells(1, 1).Value = "Zonas/Resultados Calibración"
'''Do While Not EOF(nFileNum)
'''    Line Input #nFileNum, sTexT
'''    Cells(lLineCount, 1).Value = sTexT
'''    lLineCount = lLineCount + 1
'''Loop
'''
'''Close nFileNum
'''
'''Open "./salidas/o_agentes.txt" For Input As nFileNum
'''
'''lLineCount = 2
'''
'''Cells(1, 2).Value = "Número Agentes"
'''Do While Not EOF(nFileNum)
'''    Line Input #nFileNum, sTexT
'''    Cells(lLineCount, 2).Value = sTexT
'''    lLineCount = lLineCount + 1
'''Loop
'''
'''Close nFileNum

Sheets("o_NúmeroAgentes").Select

Open "./salidas/o_zonas.txt" For Input As nFileNum

lLineCount = 2

Cells(1, 1).Value = "Zonas/Años"
Do While Not EOF(nFileNum)
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 1).Value = sTexT
    lLineCount = lLineCount + 1
Loop

Close nFileNum

Open "./salidas/o_agentes.txt" For Input As nFileNum

For Ano = 1 To NumAnos
    Cells(1, 1 + Ano).Value = Sheets("i_Años").Cells(Ano, 1).Value
    For Zona = 1 To NumZonas
            Line Input #nFileNum, sTexT
            Cells(1 + Zona, 1 + Ano).Value = sTexT
    Next Zona
Next Ano

Close nFileNum

End Sub

Sub LeerSalidaGAMS()
'
' LeerSalidaGAMS Macro
'
'(general declaration)

Dim nFileNum As Integer
Dim sTexT As String
Dim lLineCount As Integer
Dim Ano As Integer
Dim Ruta As Integer
Dim NumAnos As Integer
Dim NumZonas As Integer
Dim NumRutas As Integer

'v1.0
ChDir "C:/modelo cemento/gams"

'==================================

' Get a free file number
nFileNum = FreeFile


Sheets("MENU").Select
NumAnos = Cells(26, 3).Value
NumZonas = Cells(25, 3).Value

Sheets("i_RestoDatosTráfico").Select
NumRutas = Cells(2, 3).Value

'--- Escribir los resultados de Precios
Sheets("o_SalidasPrecios").Select

Open "./salidas/o_zonas.txt" For Input As nFileNum

lLineCount = 2

Cells(1, 1).Value = "Zonas \ Años [€/t]"
Do While Not EOF(nFileNum)
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 1).Value = sTexT
    lLineCount = lLineCount + 1
Loop

Close nFileNum

Open "./salidas/o_precios.txt" For Input As nFileNum

For Ano = 1 To NumAnos
    Cells(1, 1 + Ano).Value = Sheets("i_Años").Cells(Ano, 1).Value
    For Zona = 1 To NumZonas
            Line Input #nFileNum, sTexT
            Cells(1 + Zona, 1 + Ano).Value = sTexT
    Next Zona
Next Ano

Close nFileNum

'--- FIN Escribir los resultados de Precios


'--- Escribir los resultados de Demanda
Sheets("o_SalidasDemanda").Select

Open "./salidas/o_zonas.txt" For Input As nFileNum

lLineCount = 2

Cells(1, 1).Value = "Zonas \ Años [Mt]"
Do While Not EOF(nFileNum)
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 1).Value = sTexT
    lLineCount = lLineCount + 1
Loop

Close nFileNum

Open "./salidas/o_demanda.txt" For Input As nFileNum

For Ano = 1 To NumAnos
    Cells(1, 1 + Ano).Value = Sheets("i_Años").Cells(Ano, 1).Value
    For Zona = 1 To NumZonas
            Line Input #nFileNum, sTexT
            Cells(1 + Zona, 1 + Ano).Value = sTexT
    Next Zona
Next Ano
Close nFileNum

'--- FIN Escribir los resultados de Demanda

'--- Escribir los resultados de Producciones
Sheets("o_SalidasProducción").Select

Open "./salidas/o_zonas.txt" For Input As nFileNum

lLineCount = 2

Cells(1, 1).Value = "Zonas \ Años [Mt]"
Do While Not EOF(nFileNum)
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 1).Value = sTexT
    lLineCount = lLineCount + 1
Loop

Close nFileNum

Open "./salidas/o_produc.txt" For Input As nFileNum

For Ano = 1 To NumAnos
    Cells(1, 1 + Ano).Value = Sheets("i_Años").Cells(Ano, 1).Value
    For Zona = 1 To NumZonas
            Line Input #nFileNum, sTexT
            Cells(1 + Zona, 1 + Ano).Value = sTexT
    Next Zona
Next Ano
Close nFileNum

'--- FIN Escribir los resultados de Producciones


' Abrir nuevo fichero de salidas
' Get a free file number
nFileNum = FreeFile

'--- Escribir los resultados de las rutas inbound
Sheets("o_SalidasRutasInb").Select

Open "./salidas/o_rutasn.txt" For Input As nFileNum

lLineCount = 2

Cells(1, 1).Value = "Rutas \ Años [Mt]"
For Ruta = 1 To NumRutas
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 1).Value = sTexT
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 2).Value = sTexT
    lLineCount = lLineCount + 1
Next Ruta

Close nFileNum


Open "./salidas/o_rutasp.txt" For Input As nFileNum

lLineCount = 2

For Ano = 1 To NumAnos
    Cells(1, 2 + Ano).Value = Sheets("i_Años").Cells(Ano, 1).Value
    For Ruta = 1 To NumRutas
            Line Input #nFileNum, sTexT
            Cells(1 + Ruta, 2 + Ano).Value = sTexT
    Next Ruta
Next Ano


Close nFileNum

'--- FIN Escribir los resultados de las rutas inbound

'--- Escribir los resultados de las rutas outbound
Sheets("o_SalidasRutasOutb").Select

Open "./salidas/o_rutasn.txt" For Input As nFileNum

lLineCount = 2

Cells(1, 1).Value = "Rutas \ Años [Mt]"
For Ruta = 1 To NumRutas
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 1).Value = sTexT
    Line Input #nFileNum, sTexT
    Cells(lLineCount, 2).Value = sTexT
    lLineCount = lLineCount + 1
Next Ruta

Close nFileNum


Open "./salidas/o_rutasm.txt" For Input As nFileNum

lLineCount = 2

For Ano = 1 To NumAnos
    Cells(1, 2 + Ano).Value = Sheets("i_Años").Cells(Ano, 1).Value
    For Ruta = 1 To NumRutas
            Line Input #nFileNum, sTexT
            Cells(1 + Ruta, 2 + Ano).Value = sTexT
    Next Ruta
Next Ano


Close nFileNum

'--- FIN Escribir los resultados de las rutas outbound
'


End Sub

Sub EscribirSalidas()
'Escribir las salidas en un libro de excel
Dim iFil As Integer
Dim iCol As Integer
Dim iAno As Integer 'Contador de los años
Dim iEsc As Integer 'Contador de escenarios
Dim iHor As Integer 'Contador de horas
Dim iPrimeraFil As Long
Dim iPrimeraCol As Long
Dim iPrimeraColEsc As Long
Dim sEscenario As String
Dim Path As String

'Cambio en v2.2
''iPrimeraFil = 6
''iPrimeraCol = 3

iPrimeraFil = 6
iPrimeraCol = 3 + ciAnoInicio - ciAnoInicioTablas
iPrimeraColEsc = 3

Application.ScreenUpdating = False

Path = ThisWorkbook.Worksheets("MENU").TBArchivoSalidas.Text

'v1.7: comentado. ESte workbook todavía está abierto de la última función
''''opening workbook
''''Workbooks.Open Filename:="c:\Xpande-Datos_Escenarios.xls"
'''Workbooks.Open Filename:=path



'Escribir en la hoja de resumen de parámetros "RES"
Sheets("RES").Select
Cells(5, 3).Value = cdNumeroVersion
Cells(6, 3).Value = clNumeroEscenarios
Cells(7, 3).Value = ciNumeroSeries
Cells(8, 3).Value = ciAnoInicio
Cells(9, 3).Value = ciAnoFin
'v1.3
Cells(10, 3).Value = clNumeroPeriodosPorAno
Cells(11, 3).Value = clNumeroEstadosPorPeriodo
If cbDuracionEstadosFija = True Then
  Cells(12, 3).Value = 1
Else
  Cells(12, 3).Value = 0
End If
'v1.6: Escribir valores capacidad renovable existente
Cells(13, 3).Value = cdCapExistenteEolica
Cells(14, 3).Value = cdCapExistenteEolica_POR
Cells(15, 3).Value = cdCapExistenteSolar
Cells(16, 3).Value = cdCapExistenteSolar_POR
'v1.8: Escribir valores producible hidráulico medio
Cells(17, 3).Value = o_dProducibleMedio
Cells(18, 3).Value = o_dProducibleMedio_POR
Cells(19, 3).Value = ciAnoInicioTablas 'v2.2
Cells(20, 3).Value = ciAnoFinTablas 'v2.2


'Escribir los resultados de API2
Sheets("API2").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

'v0.4
For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SerieAPI2(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'Call FormatoHoja

'Escribir los resultados de API4
Sheets("API4").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

'v0.4
For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SerieAPI4(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'Escribir los resultados de CAPESIZE
Sheets("CAPESIZE").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

'v0.4
For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SerieCAPESIZE(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'Escribir los resultados de TTF (antiguo NBP)
Sheets("TTF").Select 'V10.61
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

'v0.4
For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SerieNBP(iEsc, iAno) 'v4.1 ahora se imprime en €/MWh tal como viene el dato de entrada (anteriormente: * cdMWhAMMBtu 'v3.7: para imprimir los resultados del NBP en $/MMBtu PCS)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'Escribir los resultados de EURUSD
Sheets("EURUSD").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

'v0.4
For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SerieEURUSD(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'Escribir los resultados de EUA
Sheets("EUA").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

'v0.4
For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SerieEUA(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'v1.3: a partir de esta versión, la demanda que se genera ya es por estados y no anual
'y por tanto se ha comentado esta escritura
''''Escribir los resultados de DEMANDA v0.6
'''Sheets("DEMANDA").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
''''v0.4
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iAno = 1 To ciNumeroAnos
'''    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SerieDEMANDA(iEsc, iAno)
'''  Next iAno
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  sEscenario = "S" + CStr(iEsc)
'''  Cells(iPrimeraFil + iEsc - 1, iPrimeraCol - 1).Value = sEscenario
'''Next iEsc

'Escribir los resultados de HIDR v0.7
Sheets("HIDR_ESP").Select 'v0.8 se ha cambiado el nombre de la hoja
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + _
        (clNumeroEscenarios * clNumeroPeriodosPorAno) - 1, iPrimeraColEsc + ciNumeroAnos - 1) '1.9: añadido clNumeroPeriodosPorAno
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

'v0.4
For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iPer = 1 To clNumeroPeriodosPorAno 'v1.9 añadido el bucle de iPer
    For iAno = 1 To ciNumeroAnos
      Cells(iPrimeraFil + (iEsc - 1) * clNumeroPeriodosPorAno + iPer - 1, iPrimeraCol + iAno - 1).Value = s_SerieMesHIDR(iEsc, iAno, iPer)
      'v1.9 comentado s_SerieHIDR(iEsc, iAno)
    Next iAno
  Next iPer
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  'v1.9 añadido el bucle de meses
  For iPer = 1 To clNumeroPeriodosPorAno
    sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer)
    Cells(iPrimeraFil + (iEsc - 1) * clNumeroPeriodosPorAno + iPer - 1, iPrimeraColEsc - 1).Value = sEscenario
  Next iPer
Next iEsc

'Escribir los resultados de HIDR_POR v0.8
Sheets("HIDR_POR").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + _
        (clNumeroEscenarios * clNumeroPeriodosPorAno) - 1, iPrimeraColEsc + ciNumeroAnos - 1) '1.9: añadido clNumeroPeriodosPorAno
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iPer = 1 To clNumeroPeriodosPorAno 'v1.9 añadido el bucle de iPer
    For iAno = 1 To ciNumeroAnos
      Cells(iPrimeraFil + (iEsc - 1) * clNumeroPeriodosPorAno + iPer - 1, iPrimeraCol + iAno - 1).Value = s_SerieMesHIDR_POR(iEsc, iAno, iPer)
      'v1.9 comentado s_SerieHIDR_POR(iEsc, iAno)
    Next iAno
  Next iPer
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  'v1.9 añadido el bucle de meses
  For iPer = 1 To clNumeroPeriodosPorAno
    sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer)
    Cells(iPrimeraFil + (iEsc - 1) * clNumeroPeriodosPorAno + iPer - 1, iPrimeraColEsc - 1).Value = sEscenario
  Next iPer
Next iEsc

'v2.1: Se añaden los escenarios de la demanda punta en España, Portugal y MIBEL -------

'Escribir los resultados de demanda punta España
Sheets("PUN_ESP").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SeriePUN_ESP(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'Escribir los resultados de demanda punta Portugal
Sheets("PUN_POR").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SeriePUN_POR(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'Escribir los resultados de demanda punta Portugal
Sheets("PUN_MIB").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  For iAno = 1 To ciNumeroAnos
    Cells(iPrimeraFil + iEsc - 1, iPrimeraCol + iAno - 1).Value = s_SeriePUN_MIB(iEsc, iAno)
  Next iAno
Next iEsc

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'FIN v2.1: Se añaden los escenarios de la demanda punta en España, Portugal y MIBEL -------

'v4.0: inicio creación de la hoja PRE_FR con el formato requerido
'NOTA: Esta hoja se crea vacía para rellenar de forma manual por el usuario
Sheets("PRE_FR").Select
Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + clNumeroEscenarios - 1, iPrimeraColEsc + ciNumeroAnos - 1)
Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)

For iAno = 1 To ciNumeroAnos
  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
Next iAno

For iEsc = 1 To clNumeroEscenarios
  sEscenario = "S" + CStr(iEsc)
  Cells(iPrimeraFil + iEsc - 1, iPrimeraColEsc - 1).Value = sEscenario
Next iEsc

'v4.0 fin

''v1.0: Escribir los resultados del último escenario de Demanda para pruebas
'Sheets("DEM_HOR").Select
'Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + ciNumeroHorasAno - 1, iPrimeraCol + ciNumeroAnos - 1)
'Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'
'For iAno = 1 To ciNumeroAnos
'  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'Next iAno
'
'For iHor = 1 To ciNumeroHorasAno
'  sEscenario = "h" + CStr(iHor)
'  Cells(iPrimeraFil + iHor - 1, iPrimeraCol - 1).Value = sEscenario
'Next iHor
'
'For iHor = 1 To ciNumeroHorasAno
'  For iAno = 1 To ciNumeroAnos
'    Cells(iPrimeraFil + iHor - 1, iPrimeraCol + iAno - 1).Value = s_SerieHorDEMANDA(clNumeroEscenarios, iAno, iHor)
'  Next iAno
'Next iHor

'v1.7: comentado. Se ha transladado al cálculo de los escenarios.
''''v1.2: ----------------- Escribir Output Estados y Duraciones ---------------------------
'''Dim clNumeroEstadosPorAno As Integer 'Numero de periodos que caben en un año
'''clNumeroEstadosPorAno = clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo
'''
'''Sheets("DEM_ESP").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdEstadosDEMANDA(iEsc, iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
''''Demanda Portugal
'''Sheets("DEM_POR").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdEstadosDEMANDA_POR(iEsc, iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
'''
''''Eólica España
'''Sheets("EOL_ESP").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdEstadosEOLICA(iEsc, iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
''''Eólica Portugal
'''Sheets("EOL_POR").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdEstadosEOLICA_POR(iEsc, iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
'''
''''Solar España
'''Sheets("SOL_ESP").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdEstadosSOLAR(iEsc, iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
'''
''''Solar Portugal
'''Sheets("SOL_POR").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdEstadosSOLAR_POR(iEsc, iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
''''Duraciones Estados España
'''Sheets("DUR_ESP").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdDuracionEstados(iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
''''Duraciones Estados Portugal
'''Sheets("DUR_POR").Select
'''Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraCol, iPrimeraFil + (clNumeroEscenarios * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraCol + ciNumeroAnos - 1)
'''Call FormatoElementosTabla(iPrimeraFil, iPrimeraCol - 1)
'''
'''For iAno = 1 To ciNumeroAnos
'''  Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
'''Next iAno
'''
'''For iEsc = 1 To clNumeroEscenarios
'''  For iPer = 1 To clNumeroPeriodosPorAno
'''    For iEst = 1 To clNumeroEstadosPorPeriodo
'''      sEscenario = "S" + CStr(iEsc) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
'''      Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol - 1).Value = sEscenario
'''    Next iEst
'''  Next iPer
'''Next iEsc
'''
'''For iEsc = 1 To clNumeroEscenarios
'''    For iAno = 1 To ciNumeroAnos
'''      For iPer = 1 To clNumeroPeriodosPorAno
'''        For iEst = 1 To clNumeroEstadosPorPeriodo
'''          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEsc - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
'''                    cdDuracionEstados_POR(iAno, iPer, iEst)
'''        Next iEst
'''      Next iPer
'''    Next iAno
'''Next iEsc
'''
'''
''''v1.2: ----------------- FIN Escribir Output Estados y Duraciones -----------------------

'below code for saving and closing the workbook
'Workbooks(path).Activate
ThisWorkbook.Activate

'ActiveWorkbook.Save
'ActiveWorkbook.Close

'v1.7
'Definición de "EndTime"
EndTime = Timer
'Prints execution time in the debug window
'Debug.Print "Execution time in seconds: ", EndTime - StartTime

End Sub

'Función que establece el formato de las celdas que contienen las diferentes
'combinaciones de los elementos de los conjuntos dependientes
Public Sub FormatoElementosTabla(fila1 As Long, col1 As Long)


  'Dibujar celdas vacias para luego introducir ahi los datos
  Cells.Range(Cells(fila1, col1), Cells(fila1 + clNumeroEscenarios - 1, col1)).Select
  Selection.Font.Name = "Verdana"            'Tipo de Letra
  Selection.Font.Bold = False                'Quitar negrita si la tiene (cuando se insertan primeras filas o columnas)
  Selection.Font.ColorIndex = 1              'Color de la letra
  Selection.Interior.ColorIndex = 36         'Color de fondo de la celda
  Selection.HorizontalAlignment = xlCenter   'Centrar texto de la celda


  Selection.Font.ColorIndex = 2              'Color de la fuente
  Selection.Font.Name = "Verdana"            'Tipo de Letra
  Selection.Font.Bold = True                 'Negrita
  Selection.Interior.ColorIndex = 41         'Color de fondo de la celda
  Selection.HorizontalAlignment = xlCenter   'Centrar texto de la celda
  
''  'Bordes de la celda:
''  'Inferior
''  With Selection.Borders(xlEdgeBottom)
''        .LineStyle = xlContinuous             'Tipo de borde
''        .Weight = xlHairline                  'Anchura borde
''        .ColorIndex = 41                      'Color borde
''  End With
''  'Derecho
''  With Selection.Borders(xlEdgeRight)
''        .LineStyle = xlContinuous
''        .Weight = xlHairline
''        .ColorIndex = 41
''  End With
  
End Sub

'Función que da formato a las celdas de datos y protege el resto de
'la tabla donde no se deben hacer cambios
Public Sub FormatoCeldasDatosTabla(fila1 As Long, col1 As Long, fila2 As Long, col2 As Long)
   
  'Dibujar celdas vacias para luego introducir ahi los datos
  Cells.Range(Cells(fila1, col1), Cells(fila2 + FilaInicioTabla, col2 + ColumnaInicioTabla)).Select
  Selection.Font.Name = "Verdana"            'Tipo de Letra
  Selection.Font.Bold = False                'Quitar negrita si la tiene (cuando se insertan primeras filas o columnas)
  Selection.Font.ColorIndex = 1              'Color de la letra
  Selection.Interior.ColorIndex = 36         'Color de fondo de la celda
  Selection.HorizontalAlignment = xlCenter   'Centrar texto de la celda
  
  'Bordes de las celdas
  'Inferior
  With Selection.Borders(xlEdgeBottom)
        .LineStyle = xlContinuous             'Tipo de borde
        .Weight = xlHairline                  'Anchura borde
        .ColorIndex = 41                      'Color borde
  End With
  'Derecho
  With Selection.Borders(xlEdgeRight)
        .LineStyle = xlContinuous
        .Weight = xlHairline
        .ColorIndex = 41
  End With
  'Vertical
  
  'Si hay mas de una columna...
  If Selection.Columns.Count > 1 Then
   With Selection.Borders(xlInsideVertical)
        .LineStyle = xlContinuous
        .Weight = xlHairline
       .ColorIndex = 41
   End With
  End If
  
  'Si hay mas de una fila...
  'Horizontal
  If Selection.Rows.Count > 1 Then
   With Selection.Borders(xlInsideHorizontal)
        .LineStyle = xlContinuous
        .Weight = xlHairline
        .ColorIndex = 41
   End With
  End If
    
  'Desproteger solo el area de la tabla donde se introducen datos
  Selection.Locked = False      'Desbloquea esas celdas seleccionadas
  'Proteger la hoja
  'ActiveSheet.Protect
    
  'Dejar seleccionada la primera celda de la cada tabla
  ActiveSheet.Cells(FilaInicioTabla + 1, ColumnaInicioTabla + 1).Select
   
End Sub

Public Sub FormatoHoja()
  
  'No mostrar encabezados de filas(numeros) y columnas(letras)
  ActiveWindow.DisplayHeadings = False
      
  'Fijar las primeras filas de cada hoja (titulo,...) para que sean visibles
  'cuando uno se desplaza hacia abajo en la tabla de datos
  ActiveSheet.Rows(FilaInicioTabla + 1).Select
  ActiveWindow.FreezePanes = True
  
  
  'Determinar zoom de la hoja
  ActiveWindow.Zoom = 75
    
  'Ancho de la Columna "A" mas pequeño que el resto
  Columns("A:A").Select
  Selection.ColumnWidth = 1.75
  
  'Color de fondo de la hoja
  Cells.Select
  Range("AA1").Activate
  Selection.Interior.ColorIndex = 15
  
  '---->Propiedad ActiveSheet.EnableSelection = xlNoSelection
  'Hacer la hoja entera inaccesible para el usuario, de tal forma
  'que no pueda seleccionar ninguna casilla al pinchar con el ratón.
  'VENTAJA frente a Proteger Hoja sólamente: no se sombrea la celda y
  'no aparece la ventana de aviso de que la casilla esta protegida
  '---------------------------------------------------------------------------
  'NOTA: pero si uso xlUnlockedCells, ocurre lo anterior a excepción de
  'las celdas marcadas como Unlocked, las cuales puedo seleccionar y modificar.
  'Esto ocurre en cada una de las tablas de las variables del modelo.
  '---------------------------------------------------------------------------
  ActiveSheet.EnableSelection = xlUnlockedCells
    
End Sub
