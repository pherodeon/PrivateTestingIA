Attribute VB_Name = "LeerInput"



Sub EscribirGAMSInput()
    Attribute EscribirGAMSInput.VB_ProcData.VB_Invoke_Func = " \n14"
    '
    ' EscribirGAMSInput Macro
    '
    Dim intFicheroID As Integer
    Dim NumZonas As Integer
    Dim NumAnos As Integer
    Dim NumNodos As Integer
    Dim NumRutas As Integer
    Dim Nodos1 As Integer
    Dim Nodos2 As Integer
    Dim Zona As Integer
    Dim Ano As Integer
    Dim Codigo As Integer
    Dim Comillas As String
    
    Comillas = Chr(34)
    
    'v1.0 - nuevo directorio
    ChDir "C:/modelo cemento/gams"
    
    intFicheroID = FreeFile
    Open "./entradas/i_zonas.txt" For Output As #intFicheroID
    
    Sheets("MENU").Select
    NumZonas = Cells(25, 3).Value
    
    Sheets("i_Zonas").Select
    
    For Zona = 1 To NumZonas
      Print #intFicheroID, Cells(Zona, 1).Value
    Next Zona

    Close #intFicheroID
    
    
   
    Sheets("i_Años").Select
    Open "./entradas/i_años.txt" For Output As #intFicheroID
    
    Sheets("MENU").Select
    NumAnos = Cells(26, 3).Value
    
    Sheets("i_Años").Select
    For Ano = 1 To NumAnos
      Print #intFicheroID, Cells(Ano, 1).Value
    Next Ano

    Close #intFicheroID
      
    
    Sheets("i_RestoDatosTráfico").Select
    Open "./entradas/i_rutas.txt" For Output As #intFicheroID
    Print #intFicheroID, "1 *"; Cells(2, 3).Value
    NumRutas = Cells(2, 3).Value
    
    Close #intFicheroID
    
  
    Sheets("i_DatosCostes").Select
        
    intFicheroID = FreeFile
    Open "./entradas/p_costes.txt" For Output As #intFicheroID
    
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 2).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 2).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID
    
    intFicheroID = FreeFile
    Open "./entradas/p_costes_ref.txt" For Output As #intFicheroID
    
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 3).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 3).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID
    
    Sheets("i_DemandaRef").Select
    
    intFicheroID = FreeFile
    Open "./entradas/p_demanda_ref.txt" For Output As #intFicheroID
       
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 2).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 1 + Ano).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID
    
    Sheets("i_RestoDatosPrecios").Select
    
    intFicheroID = FreeFile
    Open "./entradas/p_precios_ref.txt" For Output As #intFicheroID
       
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 4).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 4).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID
    
    Sheets("i_OrdenadaOrigen").Select

    intFicheroID = FreeFile
    Open "./entradas/p_ordenada.txt" For Output As #intFicheroID
       
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 6).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 1 + Ano).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID
    
    Sheets("i_PendientePrecio").Select
    
    intFicheroID = FreeFile
    Open "./entradas/p_pendiente.txt" For Output As #intFicheroID
    
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 5).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 1 + Ano).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID
    

    '''    Sheets("o_SalidasCalibración").Select
    '''
    '''    intFicheroID = FreeFile
    '''    Open "./entradas/p_empresas.txt" For Output As #intFicheroID
    '''
    '''    For Ano = 1 To NumAnos
    '''        For Zona = 1 To NumZonas
    '''            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(Zona + 1, 2).Value
    '''            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(Zona + 1, 2).Value
    '''        Next Zona
    '''    Next Ano
    

    Sheets("o_NúmeroAgentes").Select

    intFicheroID = FreeFile
    Open "./entradas/p_empresas.txt" For Output As #intFicheroID

    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(Zona + 1, 1 + Ano).Value
        Next Zona
    Next Ano

    Close #intFicheroID
    
    Sheets("i_DatosZonas").Select
    
    intFicheroID = FreeFile
    Open "./entradas/p_zonasEU.txt" For Output As #intFicheroID
    
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 2).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 2).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID


    Sheets("i_CapacidadRef").Select
    
    intFicheroID = FreeFile
    Open "./entradas/p_capacidad.txt" For Output As #intFicheroID
        
    For Ano = 1 To NumAnos
        For Zona = 1 To NumZonas
            'Print #intFicheroID, Cells(Zona + 1, 1).Value; Cells(1 + Zona, 5).Value
            Print #intFicheroID, Cells(Zona + 1, 1).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value & " ", Cells(1 + Zona, 1 + Ano).Value
        Next Zona
    Next Ano
    
    Close #intFicheroID


    Sheets("i_RestoDatosTráfico").Select
    intFicheroID = FreeFile
    Open "./entradas/p_transport.txt" For Output As #intFicheroID
    
    For Ano = 1 To NumAnos
        For Rutas = 1 To NumRutas
            'Print #intFicheroID, Cells(1 + Rutas, 1).Value; "."; Cells(1 + Rutas, 2).Value; Tab; Cells(1 + Rutas, 4).Value
            Print #intFicheroID, Cells(1 + Rutas, 1).Value; "."; Cells(1 + Rutas, 2).Value & "." & Sheets("i_Años").Cells(Ano, 1).Value, Cells(1 + Rutas, 4).Value
        Next Rutas
    Next Ano
        
    Close #intFicheroID
    
    Sheets("i_TráficoRefSalida").Select

    intFicheroID = FreeFile
    Open "./entradas/p_transport_ref.txt" For Output As #intFicheroID
    
    For Ano = 1 To NumAnos
        For Rutas = 1 To NumRutas
            Print #intFicheroID, "trans_ref_m("; Comillas; Cells(1 + Rutas, 1).Value; Comillas; ","; Comillas; Cells(1 + Rutas, 2).Value; Comillas; ","; Comillas & Sheets("i_Años").Cells(Ano, 1).Value; Comillas; ") = "; Cells(1 + Rutas, 2 + Ano).Value; ";"
            Print #intFicheroID, "trans_ref_p("; Comillas; Cells(1 + Rutas, 1).Value; Comillas; ","; Comillas; Cells(1 + Rutas, 2).Value; Comillas; ","; Comillas & Sheets("i_Años").Cells(Ano, 1).Value; Comillas; ") = "; Sheets("i_RestoDatosTráfico").Cells(1 + Rutas, 5).Value; ";"
        Next Rutas
    Next Ano
        
    Close #intFicheroID
    
    Sheets("i_RestoDatosTráfico").Select
    intFicheroID = FreeFile
    Open "./entradas/p_rest_transport_ref.txt" For Output As #intFicheroID
    
    For Ano = 1 To NumAnos
        For Rutas = 1 To NumRutas
            Print #intFicheroID, "res_transp("; Comillas; Cells(1 + Rutas, 1).Value; Comillas; ","; Comillas; Cells(1 + Rutas, 2).Value; Comillas; ","; Comillas & Sheets("i_Años").Cells(Ano, 1).Value; Comillas; ") = "; Cells(1 + Rutas, 6).Value; ";"
        Next Rutas
    Next Ano
        
    Close #intFicheroID
    

End Sub

Sub LeerDatosSeries()
    'En esta función se leen los datos de las series para las que se quieren
    'calcular los escenarios.

    'Definición de variables locales
    Dim iAnos As Integer 'Contador de años
    Dim iSerie As Integer 'Contador de series
    Dim iParam As Integer 'Contador de parametros
    Dim iParam2 As Integer 'Contador de parametros
    Dim iBlq As Integer 'Contador de bloques para hidráulica
    Dim iHor As Integer 'Contador de horas al año v1.0
    Dim iCol As Integer 'Contador de los escenarios disponibles en la colección v1.0
    Dim iPer As Integer 'Contador de los periodos por año v1.2
    Dim iEst As Integer 'Contador de los estados por periodo v1.2
    Dim iForwardPrimeraFil As Integer 'fila en la que empiezan los datos de los precios forward
    Dim iForwardPrimeraCol As Integer 'columna en la que empiezan los datos de los precios forward
    Dim iCholPrimeraFil As Integer 'fila en la que empiezan los datos la matriz Cholesky
    Dim iCholPrimeraCol As Integer 'columna en la que empiezan los datos la matriz Cholesky
    Dim iDataPrimeraFil As Integer 'fila en la que empiezan los datos de las series
    Dim iDataPrimeraCol As Integer 'columna en la que empiezan los datos de las series
    Dim iHidrPrimeraFil As Integer 'fila en la que empiezan los datos de hidráulica v0.8
    Dim iHidrPrimeraCol As Integer 'columna en la que empiezan los datos de hidráulica v0.8
    'v1.0
    Dim iDemHorPrimeraFil As Integer 'fila en la que empiezan los datos de la demanda horaria
    Dim iDemHorPrimeraCol As Integer 'columna en la que empiezan los datos de la demanda horaria
    Dim iDemHorPrimeraFil_POR As Integer 'fila en la que empiezan los datos de la demanda horaria
    Dim iDemHorPrimeraCol_POR As Integer 'columna en la que empiezan los datos de la demanda horaria
    Dim iDatosHorariosPrimeraFil As Integer 'fila en la que empiezan los datos para las series horarias
    Dim iDatosHorariosPrimeraCol As Integer 'columna en la que empiezan los datos para las series horarias
    Dim iDatosHorariosPrimeraFil_POR As Integer 'fila en la que empiezan los datos para las series horarias
    Dim iDatosHorariosPrimeraCol_POR As Integer 'columna en la que empiezan los datos para las series horarias
    'v1.1
    Dim iEolHorPrimeraFil As Integer 'fila en la que empiezan los datos de la eólica horaria
    Dim iEolHorPrimeraCol As Integer 'columna en la que empiezan los datos de la eólica horaria
    Dim iEolHorPrimeraFil_POR As Integer 'fila en la que empiezan los datos de la eólica horaria
    Dim iEolHorPrimeraCol_POR As Integer 'columna en la que empiezan los datos de la eólica horaria
    Dim iSolHorPrimeraFil As Integer 'fila en la que empiezan los datos de la eólica horaria
    Dim iSolHorPrimeraCol As Integer 'columna en la que empiezan los datos de la eólica horaria
    Dim iSolHorPrimeraFil_POR As Integer 'fila en la que empiezan los datos de la eólica horaria
    Dim iSolHorPrimeraCol_POR As Integer 'columna en la que empiezan los datos de la eólica horaria
    'v1.9
    Dim iHidrMesPrimeraFil As Integer 'fila en la que empiezan los datos de la hidráulica mensual
    Dim iHidrMesPrimeraFil_POR As Integer 'fila en la que empiezan los datos de la hidráulica mensual
    Dim iHidrMesPrimeraCol As Integer 'fila en la que empiezan los datos de la hidráulica mensual
    Dim iHidrMesPrimeraCol_POR As Integer 'fila en la que empiezan los datos de la hidráulica mensual
    'v1.2
    Dim iDuracionEstadosPrimeraFil As Integer 'fila en la que empiezan los datos de duraciones
    Dim iDuracionEstadosPrimeraCol As Integer 'col en la que empiezan los datos de duraciones
    'v3.0b
    Dim iDatosParametrosEolicaPrimeraFil As Integer 'fila en la que empiezan datos de parámetros de la eólica
    Dim iDatosParametrosEolicaPrimeraCol As Integer 'col en la que empiezan datos de parámetros de la eólica
    Dim iDatosParametrosEolicaPrimeraFil_POR As Integer 'fila en la que empiezan datos de parámetros de la eólica de Portugal
    Dim iDatosParametrosEolicaPrimeraCol_POR As Integer 'col en la que empiezan datos de parámetros de la eólica de Portugal
    Dim iDatosParametrosSolarPrimeraFil As Integer 'fila en la que empiezan datos de parámetros de la Solar
    Dim iDatosParametrosSolarPrimeraCol As Integer 'col en la que empiezan datos de parámetros de la Solar
    Dim iDatosParametrosSolarPrimeraFil_POR As Integer 'fila en la que empiezan datos de parámetros de la Solar de Portugal
    Dim iDatosParametrosSolarPrimeraCol_POR As Integer 'col en la que empiezan datos de parámetros de la Solar de Portugal
    Dim iDatosParametrosDemandaPrimeraFil As Integer 'fila en la que empiezan datos de parámetros de la Demanda
    Dim iDatosParametrosDemandaPrimeraCol As Integer 'col en la que empiezan datos de parámetros de la Demanda
    Dim iDatosParametrosDemandaPrimeraFil_POR As Integer 'fila en la que empiezan datos de parámetros de la Demanda de Portugal
    Dim iDatosParametrosDemandaPrimeraCol_POR As Integer 'col en la que empiezan datos de parámetros de la Demanda de Portugal
    
    
    Dim t As Integer 'variable auxiliar, número de time step
    Dim Esp As Double 'esperanza E(ln(S_t)) de un modelo schwartz-smith
    Dim Var As Double 'Varianza Var(ln(S_t)) de un modelo schwartz-smith
    Dim EspProducibleHidr As Double 'variable auxiliar para calcular la esperanza del producible hidráulico mensual v0.8
    
    'Definición de variable "StartTime"
    StartTime = Timer
    
    ' Definir Constantes del Modelo
    cdEpsilon = 0.00000001
    cdMWhATWh = 1 / 1000000
    ciNumeroMeses = 12
    ciNumeroParametros = 13 'v0.8 cambiado de 12 a 13
    cbUsarCorrecionForward = True
    ciAPI2 = 1
    ciAPI4 = 2
    ciCAPESIZE = 3
    ciNBP = 4
    ciEURUSD = 5
    ciEUA = 6
    ciDEMANDA = 7 'v0.6
    ciHIDR = 8 'v0.7
    ciHIDR_POR = 9 'v0.8 la hidráulica de Portugal se genera independientemente
    ciNumeroBloquesHidr = 11 'v0.8
    ciNumeroHorasAno = 8760 'v1.0
    ciNumeroParametrosHorarios = 14 'v1.1: subido de 4 a 12; v1.9: subido a 14
    cbVariablesAntiteticas = True 'v3.8: es True si se usan variables antitéticas en la generación de escenarios.
    
    '-----v3.0c -----
    'Para poder mantener fijo el valor de algunas series se definen
    'constantes para la serie eólica y solar (las demás series ya tienen
    'constante asociada.
    ciEOLICA = 9
    ciSOLAR = 10
    'En total existen 10 series (1-API2, 2-API4, 3-Capesize, 4-NBP, 5-EURUSD, 6-EUA, 7-DEMANDA, 8-HIDR, 9-EOLICA, 10-SOLAR)
    'Este parámetro se usa únicamente para definir los valores para mantener fijos los valores de algunas series.
    ciNumeroSeriesAleatoriedad = 10
    '------FINv3.0c----
    
    Sheets("MENU").Select

    cdNumeroVersion = Cells(3, 8).Value
    ciAnoInicio = Cells(4, 8).Value
    ciAnoFin = Cells(5, 8).Value
    ciAnoInicioTablas = 2017 'v4.2
    ciAnoFinTablas = 2050 'v4.2
    ciNumeroAnos = ciAnoFin - ciAnoInicio + 1
    clNumeroEscenarios = Cells(6, 8).Value
    'v1.7 Como mucho podemos hacer 450 escenarios, si no tenemos problemas de memoria
    'V3.8 inicio: Se aumenta el límite a 5000 escenarios para versiones de Excel iguales o superiores a 2010
    #If VBA7 Then
        If clNumeroEscenarios > 5000 Then
            clNumeroEscenarios = 5000
        End If
    #Else
        If clNumeroEscenarios > 450 Then
            clNumeroEscenarios = 450
        End If
    #End If
    'V3.8 fin
    
    ciNumeroSeries = Cells(7, 8).Value
    'v1.0 Leer datos generales series horarios
    ciNumeroEscDemanda = Cells(37, 8).Value
    ciNumeroEscEolica = Cells(38, 8).Value 'v1.1
    ciNumeroEscSolar = Cells(39, 8).Value 'v1.1
    ciNumeroEscHidr = Cells(40, 8).Value 'v1.9
    
    'v1.2: Leer datos de la duración de estados
    If Cells(43, 8).Value = 1 Then
      'La duración y el número de estados está fijada a: 12 periodos (meses); 12 estados por mes;
      'Esto hace que más adelante se van a leer las duraciones fijas de los estados
      cbDuracionEstadosFija = True
      clNumeroPeriodosPorAno = 12
      clNumeroEstadosPorPeriodo = 12
    Else
      'La otra opción es calcula la duración óptima de los estados usando un algoritmo de clusterización.
      'En este caso puede variar el número de periodos y estados
      cbDuracionEstadosFija = False
      clNumeroPeriodosPorAno = Cells(41, 8).Value
      clNumeroEstadosPorPeriodo = Cells(42, 8).Value
    End If
        
    ' Definir parametros de esta función
    iForwardPrimeraFil = 5
    iForwardPrimeraCol = 2
    
    iCholPrimeraFil = 5
    iCholPrimeraCol = 2
    
    iDataPrimeraFil = 14
    iDataPrimeraCol = 3
    
    'v0.8
    iHidrPrimeraFil = 5
    iHidrPrimeraCol = 2
    
    'v1.0
    iDemHorPrimeraFil = 5
    iDemHorPrimeraCol = 2
    iDatosHorariosPrimeraFil = 5
    iDatosHorariosPrimeraCol = 2
    
    iDemHorPrimeraFil_POR = 5
    iDemHorPrimeraCol_POR = 12
    iDatosHorariosPrimeraFil_POR = 11
    iDatosHorariosPrimeraCol_POR = 2
    
    'v1.1
    iEolHorPrimeraFil = 5
    iEolHorPrimeraCol = 2
    iEolHorPrimeraFil_POR = 5
    iEolHorPrimeraCol_POR = 12
    
    iSolHorPrimeraFil = 5
    iSolHorPrimeraCol = 2
    iSolHorPrimeraFil_POR = 5
    iSolHorPrimeraCol_POR = 12
    
    iDatosHorariosEolPrimeraFil = 17
    iDatosHorariosEolPrimeraCol = 2
    iDatosHorariosEolPrimeraFil_POR = 22
    iDatosHorariosEolPrimeraCol_POR = 2
    iDatosHorariosSolPrimeraFil = 27
    iDatosHorariosSolPrimeraCol = 2
    iDatosHorariosSolPrimeraFil_POR = 32
    iDatosHorariosSolPrimeraCol_POR = 2
    
    'v1.9
    iHidrMesPrimeraFil = 5
    iHidrMesPrimeraCol = 2
    iHidrMesPrimeraFil_POR = 5
    iHidrMesPrimeraCol_POR = 12
    
    'v1.2
    iDuracionEstadosPrimeraFil = 5
    iDuracionEstadosPrimeraCol = 2
    
    'v3.0b
    iDatosParametrosEolicaPrimeraFil = 5 + ciAnoInicio - ciAnoInicioTablas
    iDatosParametrosEolicaPrimeraCol = 2
    iDatosParametrosEolicaPrimeraFil_POR = 5 + ciAnoInicio - ciAnoInicioTablas
    iDatosParametrosEolicaPrimeraCol_POR = 16
    iDatosParametrosSolarPrimeraFil = 5 + ciAnoInicio - ciAnoInicioTablas
    iDatosParametrosSolarPrimeraCol = 2
    iDatosParametrosSolarPrimeraFil_POR = 5 + ciAnoInicio - ciAnoInicioTablas
    iDatosParametrosSolarPrimeraCol_POR = 16
    iDatosParametrosDemandaPrimeraFil = 5 + ciAnoInicio - ciAnoInicioTablas
    iDatosParametrosDemandaPrimeraCol = 2
    iDatosParametrosDemandaPrimeraFil_POR = 5 + ciAnoInicio - ciAnoInicioTablas
    iDatosParametrosDemandaPrimeraCol_POR = 16

    
    
    ' Inicializar datos de series
    ReDim cdKappa(ciNumeroSeries) As Double
    ReDim cdLambdaX(ciNumeroSeries) As Double
    ReDim cdSigma(ciNumeroSeries) As Double
    ReDim cdSigmaX(ciNumeroSeries) As Double
    ReDim cdSigmaPsi(ciNumeroSeries) As Double
    ReDim cdMu(ciNumeroSeries) As Double
    ReDim cdMuPsi(ciNumeroSeries) As Double
    ReDim cdMuAstPsi(ciNumeroSeries) As Double
    ReDim cdRhoXPsi(ciNumeroSeries) As Double
    ReDim cddt(ciNumeroSeries) As Double
    ReDim cddtT(ciNumeroSeries) As Double
    ReDim cdXInicial(ciNumeroSeries) As Double
    ReDim cdPsiInicial(ciNumeroSeries) As Double
    ReDim cdSInicial(ciNumeroSeries) As Double
    ReDim cdGamma(ciNumeroSeries) As Double
    
    ' v0.8 para los datos de hidráulica
    ReDim cdHidraulicaValores(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    ReDim cdHidraulicaProbabilidad(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    ReDim cdHidraulicaValores_POR(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    ReDim cdHidraulicaProbabilidad_POR(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    
    ' ----------------------- Leer parámetros de las series ---------------------------------
    ' Kappa
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(14, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdKappa(iSerie) = Cells(14, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdKappa(iSerie)
        End If
    Next iSerie
    
    ' SigmaX
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(15, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdSigmaX(iSerie) = Cells(15, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdSigmaX(iSerie)
        End If
    Next iSerie
    
    ' LambdaX
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(16, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdLambdaX(iSerie) = Cells(16, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdLambdaX(iSerie)
        End If
    Next iSerie
    
    ' SigmaPsi
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(17, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdSigmaPsi(iSerie) = Cells(17, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdSigmaPsi(iSerie)
        End If
    Next iSerie
    
    ' MuAstPsi
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(18, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdMuAstPsi(iSerie) = Cells(18, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdMuAstPsi(iSerie)
        End If
    Next iSerie
    
    ' RhoXPsi
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(19, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdRhoXPsi(iSerie) = Cells(19, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdRhoXPsi(iSerie)
        End If
    Next iSerie
    
    ' MuPsi
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(20, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdMuPsi(iSerie) = Cells(20, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdMuPsi(iSerie)
        End If
    Next iSerie
    
    ' dT
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(21, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cddtT(iSerie) = Cells(21, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cddtT(iSerie)
        End If
    Next iSerie
    
    ' dt
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(22, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cddt(iSerie) = Cells(22, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cddt(iSerie)
        End If
    Next iSerie
    
    ' X0
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(23, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdXInicial(iSerie) = Cells(23, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdXInicial(iSerie)
        End If
    Next iSerie
    
    ' Psi0
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(24, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdPsiInicial(iSerie) = Cells(24, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdPsiInicial(iSerie)
        End If
    Next iSerie
    
    ' Mu
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(25, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdMu(iSerie) = Cells(25, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdMu(iSerie)
        End If
    Next iSerie
    
    ' Sigma
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(26, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdSigma(iSerie) = Cells(26, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdSigma(iSerie)
        End If
    Next iSerie
    
    ' Gamma
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(27, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdGamma(iSerie) = Cells(27, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdGamma(iSerie)
        End If
    Next iSerie
    
    ' S0
    For iSerie = 1 To ciNumeroSeries
        If Abs(Cells(28, iDataPrimeraCol + iSerie - 1).Value) > cdEpsilon Then
            cdSInicial(iSerie) = Cells(28, iDataPrimeraCol + iSerie - 1).Value
            'Debug.Print iSerie, cdSInicial(iSerie)
        End If
    Next iSerie
    
    ' Inicializar SInicial para las series de Schwartz-Smith
    For iSerie = 1 To ciNumeroSeries
        If iSerie = ciAPI2 Or iSerie = ciAPI4 Or iSerie = ciCAPESIZE Or iSerie = ciNBP Then
            cdSInicial(iSerie) = Exp(cdXInicial(iSerie) + cdPsiInicial(iSerie))
        End If
    Next iSerie
    
    '''    For iSerie = 1 To ciNumeroSeries
    '''        Debug.Print iSerie
    '''        Debug.Print cdKappa(iSerie), cdLambdaX(iSerie), cdSigma(iSerie), cdSigmaX(iSerie), cdSigmaPsi(iSerie)
    '''        Debug.Print cdMu(iSerie), cdMuPsi(iSerie), cdMuAstPsi(iSerie), cdRhoXPsi(iSerie), cddt(iSerie), cddtT(iSerie)
    '''        Debug.Print cdXInicial(iSerie), cdPsiInicial(iSerie), cdSInicial(iSerie), cdGamma(iSerie)
    '''
    '''    Next iSerie
    ' ----------------------- FIN leer parametros de las series ---------------------------------
       
    ' ----------------------- v3.0c Leer Booleans de Aleatoriedad -----------------------------------
    ' Se leen los parámetros (booleans) que indican si los valores de una serie se mantienen fijos
    ' o si se generan de manera aleatoria.
    
    Sheets("ALEAT").Select
    ReDim cbSerieAleatoria(ciNumeroSeriesAleatoriedad) As Boolean
    ReDim cbPerfilAleatorio(ciNumeroSeriesAleatoriedad) As Boolean
    
    'Inicialización de los parámetros
    For iSerie = 1 To ciNumeroSeries
        cbSerieAleatoria(iSerie) = True
        If iSerie < 7 Or iSerie = 8 Then
        'Estas series no tienen perfiles asociados así que se inicializa a False
          cbPerfilAleatorio(iSerie) = False
        Else
          cbPerfilAleatorio(iSerie) = True
        End If
    Next iSerie
    
    'Asignar Boolean de Series Aleatorias
    cbSerieAleatoria(ciAPI2) = Cells(5, 2).Value
    cbSerieAleatoria(ciAPI4) = Cells(5, 3).Value
    cbSerieAleatoria(ciCAPESIZE) = Cells(5, 4).Value
    cbSerieAleatoria(ciNBP) = Cells(5, 5).Value
    cbSerieAleatoria(ciEURUSD) = Cells(5, 6).Value
    cbSerieAleatoria(ciEUA) = Cells(5, 7).Value
    cbSerieAleatoria(ciHIDR) = Cells(9, 2).Value
    cbSerieAleatoria(ciDEMANDA) = Cells(9, 3).Value
    cbSerieAleatoria(ciEOLICA) = Cells(9, 4).Value
    cbSerieAleatoria(ciSOLAR) = Cells(9, 5).Value
    
    'Asignar Boolean de Perfiles Aleatorios
    cbPerfilAleatorio(ciHIDR) = Cells(10, 2).Value
    cbPerfilAleatorio(ciDEMANDA) = Cells(10, 3).Value
    cbPerfilAleatorio(ciEOLICA) = Cells(10, 4).Value
    cbPerfilAleatorio(ciSOLAR) = Cells(10, 5).Value

    
    ' ----------------------- 3.0c FIN Leer Booleans de Aleatoriedad -------------------------------
    
    ' ----------------------- Leer los forwards de las series ---------------------------------
    Sheets("FORW").Select
    ReDim cdForward(ciNumeroSeries, ciNumeroAnos, ciNumeroMeses) As Double
    
    'v3.0d: Hay una diferencia entre los años tablas (2012-2040), y los años de estudio (que pueden ser
    '       cualquier cosa, p.e.,(2015-2035). En el código solamente se ejecutan los años de estudio
    '       (2015-2035). El parámetro ciNumeroAnos corresponde al número de años de estudio, y por tanto
    '       iAno=1 corresponde siempre al primer año de estudio (2015 en el ejemplo). En versiones antiguas
    '       se ejecutaban siempre todos los años de las tablas y por tanto pueden existir comentarios
    '       antiguos que hacen mención a 2012 como el primer año.
    '       Se considera que el primer año de estudio es "ahora/hoy" y por tanto se supone que dicho año
    '       no tiene un forward. Por tanto el bucle abajo empieza en iAno=2.
    '       En las tablas de datos de entrada de los Forwards el año n siempre se refiere al año inicio tablas (2012).
    '       por tanto, cuando se leen los forwards, hay que tener cuidado que se lean los forwards de los años de
    '       estudio correctos.
    
    'Se leen los precios forwards de la tabla de datos de entrada
    For iAno = 2 To ciNumeroAnos
      For iMes = 1 To ciNumeroMeses
        For iSerie = 1 To ciNumeroSeries
          'v3.0d: se ha añadido este IF. Solamente las series NO demana, NI hidráulica
          '       pueden usar forwards.
          If iSerie = ciDEMANDA Or iSerie = ciHIDR Or iSerie = ciHIDR_POR Then
          Else
            'v3.0d:
            cdForward(iSerie, iAno, iMes) = Cells(iForwardPrimeraFil + (iAno - 2 + (ciAnoInicio - ciAnoInicioTablas)) * _
                                                ciNumeroMeses + iMes - 1, iForwardPrimeraCol + iSerie - 1).Value
            
            ''cdForward(iSerie, iAno, iMes) = Cells(iForwardPrimeraFil + (iAno - 2) * ciNumeroMeses + iMes - 1, iForwardPrimeraCol + iSerie - 1).Value 'v3.0d comentado (error de años)
            ''cdForward(iAno, iSerie) = Cells(iForwardPrimeraFil + iAno - 2, iForwardPrimeraCol + iSerie - 1).Value 'v0.4 comentado
            ''If iSerie = 1 Then
            ''  Debug.Print "Ano", iAno, "Mes", iMes, "Value", cdForward(iSerie, iAno, iMes)
            ''End If
          End If
        Next iSerie
      Next iMes
    Next iAno
    
    'Solamente para la serie ciEUA hace falta un forward en el primer año de estudio (se pone igual que el forward en el año posterior)
    For iMes = 1 To ciNumeroMeses
      cdForward(ciEUA, 1, iMes) = cdForward(ciEUA, 2, iMes)
    Next iMes
    
    'v0.6: De momento los datos de Forward de la DEMANDA no se usan en el código (simplemente se leen)
    'v0.7: De momento los datos de Forward de la HIDR no se usan en el código (simplemente se leen)
    'v3.0d: Como se ha cambiado (desde la v0.6 y 0.7) la manera de mostrar la demanda y la hidráulica
    '       ya no existen datos para forwards de estas dos series.
    ' ----------------------- FIN Leer los forwards de las series ---------------------------------
    
    
    ' ----------------------- Leer matriz Cholesky ---------------------------------
    Sheets("CHOL").Select
    ReDim cdCholesky(ciNumeroParametros, ciNumeroParametros) As Double
    
    For iParam = 1 To ciNumeroParametros
        For iParam2 = 1 To ciNumeroParametros
            cdCholesky(iParam, iParam2) = Cells(iCholPrimeraFil + iParam - 1, iCholPrimeraCol + iParam2 - 1).Value
            'Debug.Print cdCholesky(iParam, iParam2)
            'v0.8 para la hidráulica de Portugal hay la misma correlación que para España
            If iParam = ciNumeroParametros And iParam2 = ciNumeroParametros Then
              cdCholesky(iParam, iParam2) = 1
            End If
        Next iParam2
    Next iParam
    ' ----------------------- FIN Leer matriz Cholesky ---------------------------------
    
    ' v0.8
    ' ----------------------- Leer datos Hidráulica ---------------------------------
    Sheets("HIDR").Select
    ReDim cdHidraulicaValores(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    ReDim cdHidraulicaProbabilidad(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    ReDim cdHidraulicaValores_POR(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    ReDim cdHidraulicaProbabilidad_POR(ciNumeroMeses, ciNumeroBloquesHidr) As Double
    
    'Datos para España
    For iMes = 1 To ciNumeroMeses
        For iBlq = 1 To ciNumeroBloquesHidr
            cdHidraulicaValores(iMes, iBlq) = Cells(iHidrPrimeraFil + iMes - 1, iHidrPrimeraCol + iBlq - 1).Value
            cdHidraulicaProbabilidad(iMes, iBlq) = Cells(iHidrPrimeraFil + 15 + iMes - 1, iHidrPrimeraCol + iBlq - 1).Value
            'Debug.Print iMes, iBlq, cdHidraulicaProbabilidad(iMes, iBlq)
        Next iBlq
    Next iMes
    
    'Datos para Portugal
    For iMes = 1 To ciNumeroMeses
        For iBlq = 1 To ciNumeroBloquesHidr
            cdHidraulicaValores_POR(iMes, iBlq) = Cells(iHidrPrimeraFil + 30 + iMes - 1, iHidrPrimeraCol + iBlq - 1).Value
            cdHidraulicaProbabilidad_POR(iMes, iBlq) = Cells(iHidrPrimeraFil + 45 + iMes - 1, iHidrPrimeraCol + iBlq - 1).Value
            'Debug.Print iMes, iBlq, cdHidraulicaValores_POR(iMes, iBlq)
        Next iBlq
    Next iMes
    
    'v1.8 Calcular producible hidráulico medio
    o_dProducibleMedio = 0
    o_dProducibleMedio_POR = 0
    For iMes = 1 To ciNumeroMeses
        o_dProducibleMedio = o_dProducibleMedio + cdHidraulicaValores(iMes, 6)
        o_dProducibleMedio_POR = o_dProducibleMedio_POR + cdHidraulicaValores_POR(iMes, 6)
    Next iMes
    
    
    'v1.9 Leer Datos Hidráulica Mensual ------------------
    Sheets("ESC_HIDR").Select
    ReDim cdHidrValores(ciNumeroMeses, ciNumeroEscHidr) As Double
    ReDim cdHidrValores_POR(ciNumeroMeses, ciNumeroEscHidr) As Double
    
    'Leer Datos Hidráulica Perfiles Mensuales
    For iMes = 1 To ciNumeroMeses
        For iCol = 1 To ciNumeroEscHidr
            'Datos de España
            cdHidrValores(iMes, iCol) = Cells(iHidrMesPrimeraFil + iMes - 1, iHidrMesPrimeraCol + iCol - 1).Value
            'Datos de Portugal
            cdHidrValores_POR(iMes, iCol) = Cells(iHidrMesPrimeraFil_POR + iMes - 1, iHidrMesPrimeraCol_POR + iCol - 1).Value
            'Debug.Print iMes, iCol, cdHidrValores(iMes, iCol), cdHidrValores_POR(iMes, iCol)
        Next iCol
    Next iMes
    
    ' v1.9: Se calcula la energía anual por escenario para la Hidráulica.
    ReDim cdHidrEscMes(ciNumeroEscHidr) As Double
    ReDim cdHidrEscMes_POR(ciNumeroEscHidr) As Double
    For iCol = 1 To ciNumeroEscHidr
      SumaEnergia = 0
      SumaEnergia_POR = 0
      For iMes = 1 To ciNumeroMeses
        SumaEnergia = SumaEnergia + cdHidrValores(iMes, iCol)
        SumaEnergia_POR = SumaEnergia_POR + cdHidrValores_POR(iMes, iCol)
      Next iMes
      cdHidrEscMes(iCol) = SumaEnergia
      cdHidrEscMes_POR(iCol) = SumaEnergia_POR
      'Debug.Print iCol, cdHidrEscMes(iCol), cdHidrEscMes_POR(iCol)
    Next iCol
    

    
    ' ----------------------- FIN Leer datos Hidráulica ---------------------------------
    
    ' v1.0
    ' ----------------------- Leer datos para series horarios ---------------------------------
    ' Se inicializa la duración por mes. Al ser un dato general, no depende del área ya que es
    ' igual para España y Portugal.
    ReDim ciDuracionMes(ciNumeroMeses) As Integer
    ReDim ciUltimaHoraMes(ciNumeroMeses) As Integer
    For iMes = 1 To ciNumeroMeses
        If iMes = 3 Or iMes = 5 Or iMes = 7 Or iMes = 8 Or iMes = 10 Or iMes = 12 Then
            ciDuracionMes(iMes) = 744
        ElseIf iMes = 4 Or iMes = 6 Or iMes = 9 Or iMes = 11 Then
            ciDuracionMes(iMes) = 720
        ElseIf iMes = 2 Then
            ciDuracionMes(iMes) = 669 'v1.2 estas duraciones se han adaptado a los escenarios horarios
        ElseIf iMes = 1 Then
            ciDuracionMes(iMes) = 747 'v1.2 estas duraciones se han adaptado a los escenarios horarios
        End If
    Next iMes
    
    For iMes = 1 To ciNumeroMeses
        If iMes = 1 Then
          ciUltimaHoraMes(iMes) = ciDuracionMes(iMes)
        Else
          ciUltimaHoraMes(iMes) = ciUltimaHoraMes(iMes - 1) + ciDuracionMes(iMes)
        End If
    Next iMes
    
   
    'v1.0 Leer Datos Demanda Horaria ------------------
    Sheets("ESC_DEM").Select
    ReDim cdDemandaValores(ciNumeroHorasAno, ciNumeroEscDemanda) As Double
    ReDim cdDemandaValores_POR(ciNumeroHorasAno, ciNumeroEscDemanda) As Double
    
    'Leer Datos
    For iHor = 1 To ciNumeroHorasAno
        For iCol = 1 To ciNumeroEscDemanda
            'Datos de España
            cdDemandaValores(iHor, iCol) = Cells(iDemHorPrimeraFil + iHor - 1, iDemHorPrimeraCol + iCol - 1).Value
            'Datos de Portugal
            cdDemandaValores_POR(iHor, iCol) = Cells(iDemHorPrimeraFil_POR + iHor - 1, iDemHorPrimeraCol_POR + iCol - 1).Value
            'Debug.Print cdDemandaValores(iHor, iCol), cdDemandaValores_POR(iHor, iCol)
        Next iCol
    Next iHor
    
    ' Se calcula la energía por escenario y mes para la Demanda.
    ReDim cdEnergiaEscMes(ciNumeroEscDemanda, ciNumeroMeses) As Double
    ReDim cdEnergiaEscMes_POR(ciNumeroEscDemanda, ciNumeroMeses) As Double
    
    For iCol = 1 To ciNumeroEscDemanda
      SumaEnergia = 0
      SumaEnergia_POR = 0
      For iHor = 1 To ciNumeroHorasAno
        SumaEnergia = SumaEnergia + cdDemandaValores(iHor, iCol)
        SumaEnergia_POR = SumaEnergia_POR + cdDemandaValores_POR(iHor, iCol)
        For iMes = 1 To ciNumeroMeses
          If iHor = ciUltimaHoraMes(iMes) Then
            cdEnergiaEscMes(iCol, iMes) = SumaEnergia * cdMWhATWh 'España
            cdEnergiaEscMes_POR(iCol, iMes) = SumaEnergia_POR * cdMWhATWh 'Portugal
            'Debug.Print SumaEnergia, SumaEnergia_POR
            SumaEnergia = 0
            SumaEnergia_POR = 0
          End If
        Next iMes
      Next iHor
    Next iCol
        
    'Lectura de los datos mensuales para las series horarias
    '--------------------v3.0b ------------------------------
    'Los datos de producción media (mu) y desviación (sigma) ahora dependen de años y de meses.
    
    'Lectura de los datos mensuales para las series horarias
    Sheets("PARAM_DEM").Select
    ReDim acdMuMensualDemanda(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdMuMensualDemanda_POR(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdSigmaMensualDemanda(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdSigmaMensualDemanda_POR(ciNumeroAnos, ciNumeroMeses) As Double
        
    'Leer Datos Mensuales para las series horarias
    For iAno = 1 To ciNumeroAnos
        For iMes = 1 To ciNumeroMeses
            'Datos para Demanda España
            acdMuMensualDemanda(iAno, iMes) = Cells(iDatosParametrosDemandaPrimeraFil + iAno - 1, iDatosParametrosDemandaPrimeraCol + iMes - 1).Value
            acdSigmaMensualDemanda(iAno, iMes) = Cells(iDatosParametrosDemandaPrimeraFil + 37 + iAno - 1, iDatosParametrosDemandaPrimeraCol + iMes - 1).Value
            'Datos para Demanda Portugal
            acdMuMensualDemanda_POR(iAno, iMes) = Cells(iDatosParametrosDemandaPrimeraFil_POR + iAno - 1, iDatosParametrosDemandaPrimeraCol_POR + iMes - 1).Value
            acdSigmaMensualDemanda_POR(iAno, iMes) = Cells(iDatosParametrosDemandaPrimeraFil_POR + 37 + iAno - 1, iDatosParametrosDemandaPrimeraCol_POR + iMes - 1).Value
            'Debug.Print iAno, iMes, acdSigmaMensualDemanda(iAno, iMes)
        Next iMes
    Next iAno
    '-------------- FIN v3.0b ------------------------------
    'v1.0 FIN - Leer Datos Demanda Horaria ------------------
    
    'v1.1 Leer Datos Eólica Horaria ------------------
    Sheets("ESC_EOL").Select
    ReDim cdEolicaValores(ciNumeroHorasAno, ciNumeroEscEolica) As Double
    ReDim cdEolicaValores_POR(ciNumeroHorasAno, ciNumeroEscEolica) As Double
    
    'Leer Datos
    For iHor = 1 To ciNumeroHorasAno
        For iCol = 1 To ciNumeroEscEolica
            'Datos de España
            cdEolicaValores(iHor, iCol) = Cells(iEolHorPrimeraFil + iHor - 1, iEolHorPrimeraCol + iCol - 1).Value
            'Datos de Portugal
            cdEolicaValores_POR(iHor, iCol) = Cells(iEolHorPrimeraFil_POR + iHor - 1, iEolHorPrimeraCol_POR + iCol - 1).Value
            'Debug.Print cdEolicaValores(iHor, iCol), cdEolicaValores_POR(iHor, iCol)
        Next iCol
    Next iHor
    
    ' Se calcula la energía por escenario y mes para la Demanda.
    ReDim cdEolicaEscMes(ciNumeroEscEolica, ciNumeroMeses) As Double
    ReDim cdEolicaEscMes_POR(ciNumeroEscEolica, ciNumeroMeses) As Double
    
    For iCol = 1 To ciNumeroEscEolica
      SumaEnergia = 0
      SumaEnergia_POR = 0
      For iHor = 1 To ciNumeroHorasAno
        SumaEnergia = SumaEnergia + cdEolicaValores(iHor, iCol)
        SumaEnergia_POR = SumaEnergia_POR + cdEolicaValores_POR(iHor, iCol)
        For iMes = 1 To ciNumeroMeses
          If iHor = ciUltimaHoraMes(iMes) Then
            cdEolicaEscMes(iCol, iMes) = SumaEnergia * cdMWhATWh 'España
            cdEolicaEscMes_POR(iCol, iMes) = SumaEnergia_POR * cdMWhATWh 'Portugal
            'Debug.Print SumaEnergia, SumaEnergia_POR
            SumaEnergia = 0
            SumaEnergia_POR = 0
          End If
        Next iMes
      Next iHor
    Next iCol
        
    'Lectura de los datos mensuales para las series horarias
    
    '--------------------v3.0b ------------------------------
    'Los datos de producción media (mu) y desviación (sigma) ahora dependen de años y de meses.
    'Lectura de los datos mensuales para las series horarias
    Sheets("PARAM_EOL").Select
    ReDim acdMuMensualEolica(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdMuMensualEolica_POR(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdSigmaMensualEolica(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdSigmaMensualEolica_POR(ciNumeroAnos, ciNumeroMeses) As Double
    
    
    '--------------------v3.6 -------------------------------
    ReDim acdEsperanzaMensualEolica(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdEsperanzaMensualEolica_POR(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdDesvStdMensualEolica(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdDesvStdMensualEolica_POR(ciNumeroAnos, ciNumeroMeses) As Double
    '-------------- FIN v3.6  -------------------------------
    
    'Leer datos de capacidad renovable existente
    cdCapExistenteEolica = Cells(2, 2).Value
    cdCapExistenteEolica_POR = Cells(2, 16).Value
        
    'Leer Datos Mensuales para las series horarias
    For iAno = 1 To ciNumeroAnos
        For iMes = 1 To ciNumeroMeses
            '--------------------v3.6 -------------------------------
            'Datos para Eólica España
            acdEsperanzaMensualEolica(iAno, iMes) = Cells(iDatosParametrosEolicaPrimeraFil + iAno - 1, iDatosParametrosEolicaPrimeraCol + iMes - 1).Value
            acdDesvStdMensualEolica(iAno, iMes) = Cells(iDatosParametrosEolicaPrimeraFil + 37 + iAno - 1, iDatosParametrosEolicaPrimeraCol + iMes - 1).Value
            'Datos para Eólica Portugal
            acdEsperanzaMensualEolica_POR(iAno, iMes) = Cells(iDatosParametrosEolicaPrimeraFil_POR + iAno - 1, iDatosParametrosEolicaPrimeraCol_POR + iMes - 1).Value
            acdDesvStdMensualEolica_POR(iAno, iMes) = Cells(iDatosParametrosEolicaPrimeraFil_POR + 37 + iAno - 1, iDatosParametrosEolicaPrimeraCol_POR + iMes - 1).Value
            
            If acdEsperanzaMensualEolica(iAno, iMes) = 0 Then
                acdSigmaMensualEolica(iAno, iMes) = 0
                acdMuMensualEolica(iAno, iMes) = 0
            Else
                'Calculo mu y sigma para Eólica España
                acdSigmaMensualEolica(iAno, iMes) = Sqr(Log(1 + (acdDesvStdMensualEolica(iAno, iMes) / acdEsperanzaMensualEolica(iAno, iMes)) ^ 2))
                acdMuMensualEolica(iAno, iMes) = Log(acdEsperanzaMensualEolica(iAno, iMes)) - 0.5 * acdSigmaMensualEolica(iAno, iMes) ^ 2
            End If
            
            If acdEsperanzaMensualEolica_POR(iAno, iMes) = 0 Then
                acdSigmaMensualEolica_POR(iAno, iMes) = 0
                acdMuMensualEolica_POR(iAno, iMes) = 0
            Else
                'Calculo mu y sigma para Eólica Portugal
                acdSigmaMensualEolica_POR(iAno, iMes) = Sqr(Log(1 + (acdDesvStdMensualEolica_POR(iAno, iMes) / acdEsperanzaMensualEolica_POR(iAno, iMes)) ^ 2))
                acdMuMensualEolica_POR(iAno, iMes) = Log(acdEsperanzaMensualEolica_POR(iAno, iMes)) - 0.5 * acdSigmaMensualEolica_POR(iAno, iMes) ^ 2
                'Debug.Print iAno, iMes, acdSigmaMensualEolica(iAno, iMes)
            End If
            '-------------- FIN v3.6  -------------------------------
        Next iMes
    Next iAno
    '-------------- FIN v3.0b ------------------------------
    'v1.1 FIN - Leer Datos Eólica Horaria ------------------
    
    'v1.1 Leer Datos Solar Horaria ------------------
    Sheets("ESC_SOL").Select
    ReDim cdSolarValores(ciNumeroHorasAno, ciNumeroEscSolar) As Double
    ReDim cdSolarValores_POR(ciNumeroHorasAno, ciNumeroEscSolar) As Double
    
    'Leer Datos
    For iHor = 1 To ciNumeroHorasAno
        For iCol = 1 To ciNumeroEscSolar
            'Datos de España
            cdSolarValores(iHor, iCol) = Cells(iSolHorPrimeraFil + iHor - 1, iSolHorPrimeraCol + iCol - 1).Value
            'Datos de Portugal
            cdSolarValores_POR(iHor, iCol) = Cells(iSolHorPrimeraFil_POR + iHor - 1, iSolHorPrimeraCol_POR + iCol - 1).Value
            'Debug.Print cdSolarValores(iHor, iCol), cdSolarValores_POR(iHor, iCol)
        Next iCol
    Next iHor
    
    ' Se calcula la energía por escenario y mes para la Solar.
    ReDim cdSolarEscMes(ciNumeroEscSolar, ciNumeroMeses) As Double
    ReDim cdSolarEscMes_POR(ciNumeroEscSolar, ciNumeroMeses) As Double
    
    For iCol = 1 To ciNumeroEscSolar
      SumaEnergia = 0
      SumaEnergia_POR = 0
      For iHor = 1 To ciNumeroHorasAno
        SumaEnergia = SumaEnergia + cdSolarValores(iHor, iCol)
        SumaEnergia_POR = SumaEnergia_POR + cdSolarValores_POR(iHor, iCol)
        For iMes = 1 To ciNumeroMeses
          If iHor = ciUltimaHoraMes(iMes) Then
            cdSolarEscMes(iCol, iMes) = SumaEnergia * cdMWhATWh 'España
            cdSolarEscMes_POR(iCol, iMes) = SumaEnergia_POR * cdMWhATWh 'Portugal
            'Debug.Print SumaEnergia, SumaEnergia_POR
            SumaEnergia = 0
            SumaEnergia_POR = 0
          End If
        Next iMes
      Next iHor
    Next iCol
        
    'Lectura de los datos mensuales para las series horarias
    
    '--------------------v3.0b ------------------------------
    'Los datos de producción media (mu) y desviación (sigma) ahora dependen de años y de meses.
    
    'Lectura de los datos mensuales para las series horarias
    Sheets("PARAM_SOL").Select
    ReDim acdMuMensualSolar(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdMuMensualSolar_POR(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdSigmaMensualSolar(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdSigmaMensualSolar_POR(ciNumeroAnos, ciNumeroMeses) As Double
    
    '--------------------v3.6 -------------------------------
    ReDim acdEsperanzaMensualSolar(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdEsperanzaMensualSolar_POR(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdDesvStdMensualSolar(ciNumeroAnos, ciNumeroMeses) As Double
    ReDim acdDesvStdMensualSolar_POR(ciNumeroAnos, ciNumeroMeses) As Double
    '-------------- FIN v3.6  -------------------------------
        
    
    'Leer datos de capacidad renovable existente
    cdCapExistenteSolar = Cells(2, 2).Value
    cdCapExistenteSolar_POR = Cells(2, 16).Value
        
    'Leer Datos Mensuales para las series horarias
    For iAno = 1 To ciNumeroAnos
        For iMes = 1 To ciNumeroMeses
            '--------------------v3.6 -------------------------------
            'Datos para Solar España
            acdEsperanzaMensualSolar(iAno, iMes) = Cells(iDatosParametrosSolarPrimeraFil + iAno - 1, iDatosParametrosSolarPrimeraCol + iMes - 1).Value
            acdDesvStdMensualSolar(iAno, iMes) = Cells(iDatosParametrosSolarPrimeraFil + 37 + iAno - 1, iDatosParametrosSolarPrimeraCol + iMes - 1).Value
            'Datos para Solar Portugal
            acdEsperanzaMensualSolar_POR(iAno, iMes) = Cells(iDatosParametrosSolarPrimeraFil_POR + iAno - 1, iDatosParametrosSolarPrimeraCol_POR + iMes - 1).Value
            acdDesvStdMensualSolar_POR(iAno, iMes) = Cells(iDatosParametrosSolarPrimeraFil_POR + 37 + iAno - 1, iDatosParametrosSolarPrimeraCol_POR + iMes - 1).Value
            
            If acdEsperanzaMensualSolar(iAno, iMes) = 0 Then
                acdSigmaMensualSolar(iAno, iMes) = 0
                acdMuMensualSolar(iAno, iMes) = 0
            Else
                'Calculo mu y sigma para Solar España
                acdSigmaMensualSolar(iAno, iMes) = Sqr(Log(1 + (acdDesvStdMensualSolar(iAno, iMes) / acdEsperanzaMensualSolar(iAno, iMes)) ^ 2))
                acdMuMensualSolar(iAno, iMes) = Log(acdEsperanzaMensualSolar(iAno, iMes)) - 0.5 * acdSigmaMensualSolar(iAno, iMes) ^ 2
            End If
            
            
            If acdEsperanzaMensualSolar_POR(iAno, iMes) = 0 Then
                acdSigmaMensualSolar_POR(iAno, iMes) = 0
                acdMuMensualSolar_POR(iAno, iMes) = 0
            Else
                'Calculo mu y sigma para Solar Portugal
                acdSigmaMensualSolar_POR(iAno, iMes) = Sqr(Log(1 + (acdDesvStdMensualSolar_POR(iAno, iMes) / acdEsperanzaMensualSolar_POR(iAno, iMes)) ^ 2))
                acdMuMensualSolar_POR(iAno, iMes) = Log(acdEsperanzaMensualSolar_POR(iAno, iMes)) - 0.5 * acdSigmaMensualSolar_POR(iAno, iMes) ^ 2
                'Debug.Print iAno, iMes, acdMuMensualSolar(iAno, iMes)
            End If
            '-------------- FIN v3.6  -------------------------------
        Next iMes
    Next iAno
    '-------------- FIN v3.0b -----------------------------
    'v1.1 FIN - Leer Datos Solar Horaria ------------------
    

    
    ' ----------------------- FIN Leer datos para series horarios ---------------------------------
    
    'v1.2
    ' ----------------------- Leer datos ESTADOS fijos ---------------------------------
    Sheets("DUR").Select
    ReDim cdDuracionEstados(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim cdDuracionEstados_POR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim csNombrePeriodos(clNumeroPeriodosPorAno) As String
    
       
    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          'Caso duración fijo
          If cbDuracionEstadosFija = True Then
            cdDuracionEstados(iAno, iPer, iEst) = Cells(iDuracionEstadosPrimeraFil + iEst - 1, iDuracionEstadosPrimeraCol + iPer - 1).Value
            cdDuracionEstados_POR(iAno, iPer, iEst) = cdDuracionEstados(iAno, iPer, iEst)
            'Debug.Print iAno, iPer, iEst, cdDuracionEstados(iAno, iPer, iEst)
          'Caso duraciones calculadas por clusterización
          Else
            'TODO
          End If
        Next iEst
      Next iPer
    Next iAno
    
    'Definir Nombre de los Periodos en Caso duración fijo
    If cbDuracionEstadosFija = True Then
      csNombrePeriodos(1) = "Ene"
      csNombrePeriodos(2) = "Feb"
      csNombrePeriodos(3) = "Mar"
      csNombrePeriodos(4) = "Abr"
      csNombrePeriodos(5) = "May"
      csNombrePeriodos(6) = "Jun"
      csNombrePeriodos(7) = "Jul"
      csNombrePeriodos(8) = "Ago"
      csNombrePeriodos(9) = "Sep"
      csNombrePeriodos(10) = "Oct"
      csNombrePeriodos(11) = "Nov"
      csNombrePeriodos(12) = "Dic"
    End If
    
    ' ----------------------- FIN Leer datos ESTADOS fijos ---------------------------------
    
    
    ' ----------------------- Calcular valores esperados de series ---------------------------------
    ReDim cdEsperanzaSeries(ciNumeroSeries, ciNumeroAnos, ciNumeroMeses) As Double 'v0.4 incluido meses
       
    'Como para los forwards, no hay esperanza para el año 2012 ya que es el "ahora".
       
    'Para los años 2013-2040 hay que calcular la esperanza dependiendo del modelo
    'que se usa para cada serie
    For iSerie = 1 To ciNumeroSeries
        For iAno = 2 To ciNumeroAnos
          For iMes = 1 To ciNumeroMeses
            t = (iAno - 2) * ciNumeroMeses + iMes
            'Modelo Schwartz Smith
            If iSerie = ciAPI2 Or iSerie = ciAPI4 Or iSerie = ciCAPESIZE Or iSerie = ciNBP Then
                Esp = Exp(-cdKappa(iSerie) * t * cddtT(iSerie)) * cdXInicial(iSerie) + cdPsiInicial(iSerie) + cdMuPsi(iSerie) * t * cddtT(iSerie)
                Var = (1 - Exp(-2 * cdKappa(iSerie) * t * cddtT(iSerie))) * cdSigmaX(iSerie) ^ 2 / (2 * cdKappa(iSerie)) _
                    + cdSigmaPsi(iSerie) ^ 2 * t * cddtT(iSerie) _
                    + 2 * (1 - Exp(-cdKappa(iSerie) * t * cddtT(iSerie))) * (cdRhoXPsi(iSerie) * cdSigmaX(iSerie) * cdSigmaPsi(iSerie)) / cdKappa(iSerie)
                       
                cdEsperanzaSeries(iSerie, iAno, iMes) = Exp(Esp + 0.5 * Var)
                If iSerie = ciAPI2 Then
                    'Debug.Print cdEsperanzaSeries(iSerie, iAno, iMes)
                End If
            'Modelo movimiento Browniano simplificado
            ElseIf iSerie = ciEURUSD Then
            'v0.4 comentado
            '''                If iAno = 2 Then
            '''                    cdEsperanzaSeries(iSerie, iAno, iMes) = cdSInicial(iSerie)
            '''                Else
            '''                    cdEsperanzaSeries(iSerie, iAno, iMes) = cdEsperanzaSeries(iSerie, iAno - 1, iMes) + _
            '''                                                      (cdForward(iSerie, iAno - 1, iMes) - cdEsperanzaSeries(iSerie, iAno - 1, iMes))
            '''                End If
                
                'Esperanza del movimiento Browniano v0.4
                cdEsperanzaSeries(iSerie, iAno, iMes) = cdSInicial(iSerie) * Exp(cdMu(iSerie) * t)
                
            'Modelo reversión a la media
            ElseIf iSerie = ciEUA Then
                'Para una reversión a la media no se usa la esperanza teórica, sino que un valor
                'que depende de la serie, el cual NO se calcula aquí sino que en la función
                'CalcularSeries. Esto aquí solamente es una inicialización.
                cdEsperanzaSeries(iSerie, iAno, iMes) = 0
                'v3.0c: se calcula el valor esperado de la serie para luego poder mantenerlo fijo si se quiere
                cdEsperanzaSeries(iSerie, iAno, iMes) = cdSInicial(iSerie) * Exp(-cdKappa(iSerie) * t) + _
                                                            cdForward(iSerie, iAno, iMes) * (1 - Exp(-cdKappa(iSerie) * t))
                
                'Debug.Print iAno, iMes, cdEsperanzaSeries(iSerie, iAno, iMes)
            'v0.6 modelo para demanda
            ElseIf iSerie = ciDEMANDA Then
                'Lo que se va a hacer
                cdEsperanzaSeries(iSerie, iAno, iMes) = cdSInicial(iSerie) * (1 + cdMu(iSerie) / 100) ^ (iAno - 1)
                'Debug.Print cdEsperanzaSeries(iSerie, iAno, iMes)
                'Comentado en la v0.8 y reemplazado por lo que está debajo
                '''            'v0.7 modelo para hidráulica
                '''            ElseIf iSerie = ciHIDR Then
                '''                'Lo que se va a hacer
                '''                cdEsperanzaSeries(iSerie, iAno, iMes) = cdSInicial(iSerie) * (1 + cdMu(iSerie) / 100) ^ (iAno - 1)
                '''                'Debug.Print cdEsperanzaSeries(iSerie, iAno, iMes)
            'v0.8: modelo para la hidráulica se ha cambiado
            ElseIf iSerie = ciHIDR Then
                'El valor medio se obtiene mirando el percentil del 50%, lo cual es el bloque 6
                cdEsperanzaSeries(iSerie, iAno, iMes) = cdHidraulicaValores(iMes, 6)
                'Debug.Print cdEsperanzaSeries(iSerie, iAno, iMes)
    
            'v0.8: modelo para la hidráulica de Portugal
            ElseIf iSerie = ciHIDR_POR Then
                'El valor medio se obtiene mirando el percentil del 50%, lo cual es el bloque 6
                cdEsperanzaSeries(iSerie, iAno, iMes) = cdHidraulicaValores_POR(iMes, 6)
                

                                
            End If
          Next iMes
        Next iAno
    Next iSerie
    ' ----------------------- FIN Calcular valores esperados de series ---------------------------------
       
    
    Sheets("MENU").Select

End Sub
