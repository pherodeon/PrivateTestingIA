Attribute VB_Name = "NumerosAleatorios"
Option Explicit

Function RandomExpande(ByRef semilla As Long) As Double
    
    Dim zi                          As Long     ' Variables auxiliares
    Dim lowpdr                      As Long
    Dim hi31                        As Long
    
    Dim modlus, mult1, mult2        As Long     ' Constantes del algoritmo
    modlus = 2147483647                         ' 2 elevado a 31
    mult1 = 24112
    mult2 = 26143
    Dim dosa7, dosa16, dosa15   As Long               ' Potencias de dos
    dosa16 = 65536
    dosa15 = 32768
    dosa7 = 128

    zi = semilla                                ' Leer el valor de la semilla

    lowpdr = (zi And 65535) * mult1
    hi31 = (zi / dosa16) * mult1 + (lowpdr / dosa16)
    zi = ((lowpdr And 65535) - modlus) + (shl((hi31 And 32767), 16)) + (hi31 / dosa15)
                                                ' shl es desplazar binario a la izquierda
                                                ' /65536 equivale a desplazar binario 16 a la derecha
                                                ' /32768 lo mismo pero 15
    If (zi < 0) Then zi = zi + modlus
    
    lowpdr = (zi And 65535) * mult2
    hi31 = (zi / dosa16) * mult2 + (lowpdr / dosa16)
    zi = ((lowpdr And 65535) - modlus) + (shl((hi31 And 32767), 16)) + (hi31 / dosa15)
    If (zi < 0) Then zi = zi + modlus
    
    semilla = zi                                ' Reponer la semilla con el nuevo valor

    RandomExpande = (((zi / dosa7) Or 1) + 1) / 16777216# ' Divide entre 2^24
                                                ' Valor aleatorio entre 0 y 1 que se devuelve
    Exit Function
End Function

Function GeneraSemillas(numero As Integer) As Long()
    ' --------------------------------------------------------
    '  Funcion GeneraSemilla
    '
    '    Inspirado en W. H. Press,  S.A. Teulolsky y otros
    '    "Numerical Recipes in C "
    '    Cambridge University Press , New York 1992
    '    Genera hasta 21474 semillas de series
    '     de 100.000 numeros aleatorios
    ' --------------------------------------------------------

    
    Dim z As Double                                 ' Semilla de las semillas
    z = 1973272912
    
    Dim modlus As Double
    modlus = 2147483647                             ' 2 elevado a 31
    
    Dim i As Integer                                ' Contador
    'Dim GeneraSemillas(1) As Long
    ReDim GeneraSemillas(numero) As Long
    ReDim GeneraSemillasAux(numero) As Long

    For i = 1 To numero
        z = Resto(715 * z, modlus)
        z = Resto(1058 * z, modlus)
        z = Resto(1385 * z, modlus)
        GeneraSemillasAux(i) = Int(z)
    Next i

    GeneraSemillas = GeneraSemillasAux

End Function

Public Function shl(ByVal Value As Long, ByVal Shift As Byte) As Long
    ' --------------------------------------------------------
    '
    '  Funcion shl Bitwise left function (desplazamiento de bits a la izquierda
    '
    '    Left shifting is equal to multiplying Value by 2^Shift.
    '    But to avoid an overflow error we use small trick:
    ' --------------------------------------------------------
    shl = Value
    If Shift > 0 Then
        Dim i As Byte
        Dim m As Long
        For i = 1 To Shift
            m = shl And &H40000000              ' save 30th bit
            shl = (shl And &H3FFFFFFF) * 2      ' clear 30th and 31st bits
            If m <> 0 Then
                shl = shl Or &H80000000         ' set 31st bit
            End If
        Next i
    End If
End Function

Function RandomNormal(media As Double, varianza As Double, ByRef semilla As Long) As Double
    '
    '  Funcion RandomNormal
    '
    '    Generador de numeros distribuidos según N(media,varianza)
    '    Inspirado en W. H. Press,  S.A. Teulolsky y otros
    '    "Numerical Recipes in C "
    '    Cambridge University Press , New York 1992
    ' --------------------------------------------------------'

    Dim un As Double                                ' Valor de la muestra N(0,1)
    Dim u1, u2 As Double                            ' Numeros aleatorios
    Dim v1, v2 As Double                            ' Auxiliares
    Dim rsq As Double                               ' Distancia al origen al cuadrado
    Dim desv_tipica As Double                       ' Desviación típica
    
    While (rsq >= 1 Or rsq = 0)                     ' Repetir si no estamos en el círculo unidad
        u1 = RandomExpande(semilla)                 ' Sortear dos números aleatorios U(0,1)
        u2 = RandomExpande(semilla)
        '' u1 = Rnd(semilla)                           ' Sortear dos números aleatorios U(0,1)
        '' u2 = Rnd(semilla)
        v1 = 2 * u1 - 1                             ' Tomar un punto en un cuadrado de 2x2 centrado en el origen
        v2 = 2 * u2 - 1
        rsq = v1 * v1 + v2 * v2                     ' Calcular cuadrado de la distancia al origen
    Wend
    
    un = v1 * Sqr(-2 * Log(rsq) / rsq)              ' Transformacion de Box-Muller
    desv_tipica = Sqr(Abs(varianza))                ' Calcular la desviacion tipica
    RandomNormal = un * desv_tipica + media         ' Devolver valor ajustado a media y varianza
   
End Function

Function Resto(a As Double, b As Double) As Double
  ' --------------------------------------------------------
  '
  '  Funcion Resto
  '
  '    Devuelve el resto de una división
  '
  ' --------------------------------------------------------
    Resto = a - Int(a / b) * b
End Function

Sub RandomNormalParametros(media As Double, _
                           varianza As Double, _
                           numeroaleat As Integer, _
                           VectorNumeros() As Double)
  '    Calcular "numeroaleat" números aleatorios IID N(media, varianza) y guardarlo en VectorNumeros
  '    Generador de numeros distribuidos según N(media,varianza)
  '    Inspirado en W. H. Press,  S.A. Teulolsky y otros
  '    "Numerical Recipes in C"
  '    Cambridge University Press , New York 1992
  ' --------------------------------------------------------
    Dim un As Double                                ' Valor de la muestra N(0,1)
    Dim u1, u2 As Double                            ' Numeros aleatorios
    Dim v1, v2 As Double                            ' Auxiliares
    Dim rsq As Double                               ' Distancia al origen al cuadrado
    Dim desv_tipica As Double                       ' Desviación típica
    Dim iNum As Integer                             ' Contados de número de números IID que queremos generar
        
    For iNum = 1 To numeroaleat
        ' Inicialización de variables locales
        rsq = 0
        u1 = 0
        u2 = 0
        v1 = 0
        v2 = 0
        un = 0
        desv_tipica = 0
        
        While (rsq >= 1 Or rsq = 0)                     ' Repetir si no estamos en el círculo unidad
            u1 = Rnd()                                  ' Sortear dos números aleatorios U(0,1)
            u2 = Rnd()
            v1 = 2 * u1 - 1                             ' Tomar un punto en un cuadrado de 2x2 centrado en el origen
            v2 = 2 * u2 - 1
            rsq = v1 * v1 + v2 * v2                     ' Calcular cuadrado de la distancia al origen
        Wend
        
        un = v1 * Sqr(-2 * Log(rsq) / rsq)              ' Transformacion de Box-Muller
        desv_tipica = Sqr(Abs(varianza))                ' Calcular la desviacion tipica
        VectorNumeros(iNum) = un * desv_tipica + media         ' Devolver valor ajustado a media y varianza
    Next iNum
    
End Sub

Sub CorreladosParametros(media As Double, _
                         numeroaleat As Integer, _
                         VectorInput() As Double, _
                         VectorOutput() As Double, _
                         Cholesky() As Double)
    '    Calcular "numeroaleat" números aleatorios IID N(media, varianza) correlados por
    '    la matriz de Cholesky
    ' --------------------------------------------------------
    Dim sum As Double       ' Variable auximilar que suma los valores de cholesky
    Dim iNum As Integer     ' Contados de número de números IID que queremos generar
    Dim iNum2 As Integer    ' Contados de número de números IID que queremos generar
        
    For iNum = 1 To numeroaleat
      sum = 0
      
      For iNum2 = 1 To iNum
        sum = sum + Cholesky(iNum, iNum2) * VectorInput(iNum2)
      Next iNum2
      VectorOutput(iNum) = media + sum
      'Debug.Print VectorInput(iNum), VectorOutput(iNum)
    Next iNum
    
End Sub

Sub CalcularSeries()
  'En esta función se generan los escenarios de las series de parámetros.

  'v1.7: todos los integers cambiados a Long por problema de memoria
  'Definición de variables locales
  Dim iAnos As Long  'Contador de años
  Dim iAno As Long   'Contador de años
  Dim iPer As Long   'Contador de periodos
  Dim iSerie As Long 'Contador de series
  Dim iParam As Long 'Contador de parametros
  Dim iEscen As Long 'Contador de escenarios
  Dim iMes As Long   'Contador de meses por año
  Dim iBlq As Long   'Contador de bloques hidráulicos v0.8
  Dim iHor As Long 'Contador de horas al año v1.0
  Dim iCol As Long 'Contador de los escenarios disponibles en la colección v1.0
  Dim iEst As Long 'Contador de estados por periodo v1.2
  Dim iEst2 As Long 'Contador de estados por periodo v3.2
  
  Dim IID_N() As Double        'Números aleatorios IID de distribución N(0,1)
  Dim Correlados_N() As Double 'Números aleatorios correlados de distribución N(0,1)
  Dim Semillas() As Long       'Semillas para los números aleatorios
  Dim IID_N_HOR() As Double    'Números aleatorios IID para las series horarias v1.0
  
  'v3.8: para guardar los números aleatorios y calcular los valores antitéticos
  Dim ANTIT_IID_N() As Double        'Números aleatorios por escenarios IID de distribución N(0,1) para calcular valor antitético
  Dim ANTIT_IID_N_HOR() As Double    'Números aleatorios por escenarios IID de distribución N(0,1) para calcular valor antitético series horarias
  ReDim ANTIT_IID_N(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses, ciNumeroParametros) As Double
  ReDim ANTIT_IID_N_HOR(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses, ciNumeroParametrosHorarios) As Double
  '''  Dim XAPI2t() As Double           'Valores para X del parámetro API2 de cada time step t
  '''  Dim PsiAPI2t() As Double         'Valores para Psi del parámetro API2 de cada time step t
  '''  Dim XAPI4t() As Double           'Valores para X del parámetro API4 de cada time step t
  '''  Dim PsiAPI4t() As Double         'Valores para Psi del parámetro API4 de cada time step t
  '''  Dim XCAPESIZEt() As Double       'Valores para X del parámetro CAPESIZE de cada time step t
  '''  Dim PsiCAPESIZEt() As Double     'Valores para Psi del parámetro CAPESIZE de cada time step t
  '''  Dim XNBPt() As Double            'Valores para X del parámetro NBP de cada time step t
  '''  Dim PsiNBPt() As Double          'Valores para Psi del parámetro NBP de cada time step t
  '''  Dim dXAPI2t() As Double          'Valores para dX del parámetro API2 de cada time step t
  '''  Dim dPsiAPI2t() As Double        'Valores para dPsi del parámetro API2 de cada time step t
  '''  Dim dXAPI4t() As Double          'Valores para dX del parámetro API4 de cada time step t
  '''  Dim dPsiAPI4t() As Double        'Valores para dPsi del parámetro API4 de cada time step t
  '''  Dim dXCAPESIZEt() As Double      'Valores para dX del parámetro CAPESIZE de cada time step t
  '''  Dim dPsiCAPESIZEt() As Double    'Valores para dPsi del parámetro CAPESIZE de cada time step t
  '''  Dim dXNBPt() As Double           'Valores para dX del parámetro NBP de cada time step t
  '''  Dim dPsiNBPt() As Double         'Valores para dPsi del parámetro NBP de cada time step t
  '''  Dim dSEURUSDt() As Double        'Valores para dPsi del parámetro NBP de cada time step t
  '''  Dim dSEUAt() As Double        'Valores para dPsi del parámetro NBP de cada time step t
  
  'Definición parámetros aleatórios y su índice realacionado
  Dim iXAPI2 As Integer
  Dim iPsiAPI2 As Integer
  Dim iXAPI4 As Integer
  Dim iPsiAPI4 As Integer
  Dim iXCAPESIZE As Integer
  Dim iPsiCAPESIZE As Integer
  Dim iXNBP As Integer
  Dim iPsiNBP As Integer
  Dim iEspEURUSD As Integer
  Dim iEspEUA As Integer
  Dim iEspDEMANDA As Integer 'v0.6
  Dim iEspHIDR As Integer 'v0.7
  Dim iEspHIDR_POR As Integer 'v0.8
  'v1.0
  Dim iDemHor1 As Integer
  Dim iDemHor2 As Integer
  Dim iDemHor1_POR As Integer
  Dim iDemHor2_POR As Integer
  'v1.1
  Dim iEolHor1 As Integer
  Dim iEolHor2 As Integer
  Dim iEolHor1_POR As Integer
  Dim iEolHor2_POR As Integer
  Dim iSolHor1 As Integer
  Dim iSolHor2 As Integer
  Dim iSolHor1_POR As Integer
  Dim iSolHor2_POR As Integer
  'v1.9
  Dim iHidrMes1 As Integer
  Dim iHidrMes1_POR As Integer
  
  'v3.0c: para debugear
  Dim hValorEscen() As Double
  ReDim hValorEscen(ciNumeroAnos, ciNumeroHorasAno) As Double
  
  'Definición del valor de X o Psi del último mes
  Dim UltimoXAPI2m As Double
  Dim UltimoPsiAPI2m As Double
  Dim UltimoXAPI4m As Double
  Dim UltimoPsiAPI4m As Double
  Dim UltimoXCAPESIZEm As Double
  Dim UltimoPsiCAPESIZEm As Double
  Dim UltimoXNBPm As Double
  Dim UltimoPsiNBPm As Double
  Dim UltimoSEUAm As Double
  Dim UltimoSEURUSDm As Double
  
  'v0.8: variables auxiliares para el cálculo del agua
  Dim ProximoBloque As Integer
  Dim ProbabilidadAcumulada As Double
  Dim PorcentajeProbabilidad As Double
  
  'v3.2
  Dim sParametrosMatrizTransicion As String
  Dim sOutputAno As String
  Dim sOutputMes As String
  Dim sOutputEst As String
  Dim sOutputEst2 As String
  Dim FicheroID As Integer 'Número del fichero de texto libre
  
  'v3.8
  Dim bAleatoriosAntiteticos As Boolean 'Indica si en este escenario se usan variables antitéticas o no
  
  'v3.5
  Dim MatrizTransiciones_Media() As Double 'Matriz de transiciones que representa la media de las demás matrices por escenario
  ReDim MatrizTransiciones_Media(ciNumeroAnos, ciNumeroMeses, clNumeroEstadosPorPeriodo, clNumeroEstadosPorPeriodo) As Double
  
  'v1.0: Definición variables que contienen el escenario horario par cada año
  ReDim EscenarioHorarioDemanda(clNumeroEscenarios, ciNumeroAnos) As Integer
  ReDim EscenarioHorarioDemanda_POR(clNumeroEscenarios, ciNumeroAnos) As Integer
  ReDim EscenarioHorarioEolica(clNumeroEscenarios, ciNumeroAnos) As Integer
  ReDim EscenarioHorarioEolica_POR(clNumeroEscenarios, ciNumeroAnos) As Integer
  ReDim EscenarioHorarioSolar(clNumeroEscenarios, ciNumeroAnos) As Integer
  ReDim EscenarioHorarioSolar_POR(clNumeroEscenarios, ciNumeroAnos) As Integer
  
  'v1.9: Definición variables que contienen el escenario horario para la hidráulica para cada año
  ReDim EscenarioMesHidraulica(clNumeroEscenarios, ciNumeroAnos) As Integer
  ReDim EscenarioMesHidraulica_POR(clNumeroEscenarios, ciNumeroAnos) As Integer
  

  '0.) Initializar los resultados de las series
  ReDim s_SerieAPI2(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SerieAPI4(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SerieCAPESIZE(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SerieNBP(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SerieEURUSD(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SerieEUA(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SerieDEMANDA(clNumeroEscenarios, ciNumeroAnos) As Double 'v0.6
  ReDim s_SerieHIDR(clNumeroEscenarios, ciNumeroAnos) As Double 'v0.7
  ReDim s_SerieHIDR_POR(clNumeroEscenarios, ciNumeroAnos) As Double 'v0.8
  ReDim s_SerieMesHIDR(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno) As Double 'v1.9
  ReDim s_SerieMesHIDR_POR(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno) As Double 'v1.9
  '''  'v1.0 (v1.6: se ha comentado y reemplazado por algo sin dependencia en escenarios)
  '''  ReDim s_SerieHorDEMANDA(clNumeroEscenarios, ciNumeroAnos, ciNumeroHorasAno) As Double
  '''  ReDim s_SerieHorDEMANDA_POR(clNumeroEscenarios, ciNumeroAnos, ciNumeroHorasAno) As Double
  '''  ReDim s_SerieHorEOLICA(clNumeroEscenarios, ciNumeroAnos, ciNumeroHorasAno) As Double
  '''  ReDim s_SerieHorEOLICA_POR(clNumeroEscenarios, ciNumeroAnos, ciNumeroHorasAno) As Double
  '''  ReDim s_SerieHorSOLAR(clNumeroEscenarios, ciNumeroAnos, ciNumeroHorasAno) As Double
  '''  ReDim s_SerieHorSOLAR_POR(clNumeroEscenarios, ciNumeroAnos, ciNumeroHorasAno) As Double

  'Esto es una variable local que se usa para calcular los valores de energía mensuales
  ReDim s_SerieMesDEMANDA(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses) As Double
  ReDim s_SerieMesDEMANDA_POR(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses) As Double
  ReDim s_SerieMesEOLICA(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses) As Double
  ReDim s_SerieMesEOLICA_POR(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses) As Double
  ReDim s_SerieMesSOLAR(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses) As Double
  ReDim s_SerieMesSOLAR_POR(clNumeroEscenarios, ciNumeroAnos, ciNumeroMeses) As Double
  
  'v2.1 Redimensionas las variables de las demandas puntas ------
  ReDim s_SeriePUN_ESP(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SeriePUN_POR(clNumeroEscenarios, ciNumeroAnos) As Double
  ReDim s_SeriePUN_MIB(clNumeroEscenarios, ciNumeroAnos) As Double
  'FIN v2.1------------------------------------------------------
  
  'v1.7: se comenta lo anterior y se borra la dependencia de esta variable a los escenarios
  '''  'v1.6: Se definen las variables que van a contener la información de los estados
  '''  ReDim cdEstadosDEMANDA(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
  '''  ReDim cdEstadosDEMANDA_POR(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
  '''  ReDim cdEstadosEOLICA(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
  '''  ReDim cdEstadosEOLICA_POR(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
  '''  ReDim cdEstadosSOLAR(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
  '''  ReDim cdEstadosSOLAR_POR(clNumeroEscenarios, ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim cdEstadosDEMANDA(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim cdEstadosDEMANDA_POR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim cdEstadosEOLICA(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim cdEstadosEOLICA_POR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim cdEstadosSOLAR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
    ReDim cdEstadosSOLAR_POR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double

    'Inicialización del índice de cada parámetro aleatório
    iXAPI2 = 1
    iPsiAPI2 = 2
    iXAPI4 = 3
    iPsiAPI4 = 4
    iXCAPESIZE = 5
    iPsiCAPESIZE = 6
    iXNBP = 7
    iPsiNBP = 8
    iEspEURUSD = 9
    iEspEUA = 10
    iEspDEMANDA = 11 'v0.6
    iEspHIDR = 12 'v0.7
    iEspHIDR_POR = 13 'v0.7
    
    'v1.0: Inicialización del índice de parámetros aleatorios horarios
    iDemHor1 = 1
    iDemHor2 = 2
    iDemHor1_POR = 3
    iDemHor2_POR = 4
    'v1.1
    iEolHor1 = 5
    iEolHor2 = 6
    iEolHor1_POR = 7
    iEolHor2_POR = 8
    iSolHor1 = 9
    iSolHor2 = 10
    iSolHor1_POR = 11
    iSolHor2_POR = 12
    'v1.9
    iHidrMes1 = 13
    iHidrMes1_POR = 14
    
    Semillas = GeneraSemillas(ciNumeroParametros + ciNumeroParametrosHorarios)
      
    
    '1.) Calcular las series
    'En este bucle generamos las series de los parámetros para todos los escenarios
    For iEscen = 1 To clNumeroEscenarios
    
      'v3.8: se pone a true bAleatoriosAntiteticos si cbVariablesAntiteticas = True y si el escenario
      '      es un número par.
      bAleatoriosAntiteticos = False
      If cbVariablesAntiteticas = True And (iEscen Mod 2 = 0) Then
          bAleatoriosAntiteticos = True
      End If
    
      'v1.6: se ha eliminado la dependencia de encenarios y por tanto se tiene que volver
      '      a inicializar esta variable para cada escenario.
      ReDim s_SerieHorDEMANDA(ciNumeroAnos, ciNumeroHorasAno) As Double
      ReDim s_SerieHorDEMANDA_POR(ciNumeroAnos, ciNumeroHorasAno) As Double
      ReDim s_SerieHorEOLICA(ciNumeroAnos, ciNumeroHorasAno) As Double
      ReDim s_SerieHorEOLICA_POR(ciNumeroAnos, ciNumeroHorasAno) As Double
      ReDim s_SerieHorSOLAR(ciNumeroAnos, ciNumeroHorasAno) As Double
      ReDim s_SerieHorSOLAR_POR(ciNumeroAnos, ciNumeroHorasAno) As Double
      
      '--- Inicio v3.2 ----------
      ReDim MatrizTransiciones(ciNumeroAnos, ciNumeroMeses, clNumeroEstadosPorPeriodo, clNumeroEstadosPorPeriodo) As Double
      ReDim MatrizTransiciones_POR(ciNumeroAnos, ciNumeroMeses, clNumeroEstadosPorPeriodo, clNumeroEstadosPorPeriodo) As Double
      '--- Fin v3.2 ---
        
      For iAnos = 1 To ciNumeroAnos

        ReDim Suma_MesAPI2(ciNumeroAnos) As Double
        ReDim Suma_MesAPI4(ciNumeroAnos) As Double
        ReDim Suma_MesCAPESIZE(ciNumeroAnos) As Double
        ReDim Suma_MesNBP(ciNumeroAnos) As Double
        ReDim Suma_MesEUA(ciNumeroAnos) As Double
        ReDim Suma_MesEURUSD(ciNumeroAnos) As Double
        ReDim Suma_MesHIDR(ciNumeroAnos) As Double 'v0.8
        ReDim Suma_MesHIDR_POR(ciNumeroAnos) As Double 'v0.8

        
        'Inicializar valores anuales para las series Schwartz-Smith
        ReDim XAPI2m(ciNumeroMeses) As Double
        ReDim PsiAPI2m(ciNumeroMeses) As Double
        ReDim dXAPI2m(ciNumeroMeses) As Double
        ReDim dPsiAPI2m(ciNumeroMeses) As Double
        ReDim XAPI4m(ciNumeroMeses) As Double
        ReDim PsiAPI4m(ciNumeroMeses) As Double
        ReDim dXAPI4m(ciNumeroMeses) As Double
        ReDim dPsiAPI4m(ciNumeroMeses) As Double
        ReDim XCAPESIZEm(ciNumeroMeses) As Double
        ReDim PsiCAPESIZEm(ciNumeroMeses) As Double
        ReDim dXCAPESIZEm(ciNumeroMeses) As Double
        ReDim dPsiCAPESIZEm(ciNumeroMeses) As Double
        ReDim XNBPm(ciNumeroMeses) As Double
        ReDim PsiNBPm(ciNumeroMeses) As Double
        ReDim dXNBPm(ciNumeroMeses) As Double
        ReDim dPsiNBPm(ciNumeroMeses) As Double
        ReDim SEUAm(ciNumeroMeses) As Double
        ReDim dSEUAm(ciNumeroMeses) As Double
        ReDim SEURUSDm(ciNumeroMeses) As Double
        ReDim dSEURUSDm(ciNumeroMeses) As Double
        
        'v0.8: inicializar valores para el cálculo de la hidráulica
        ReDim SHIDRm(ciNumeroMeses) As Double
        ReDim SHIDRm_POR(ciNumeroMeses) As Double
        
        'v1.0 ------ inicio ------
        'En cada bucle reinicializamos los números aleatorios que usamos
        ReDim IID_N_HOR(ciNumeroParametrosHorarios) As Double
        
        'Se sortea el escenario horario dentro del pool que se considera para este año.
        'Demanda
        IID_N_HOR(iDemHor1) = Rnd(Semillas(ciNumeroParametros + iDemHor1))
        IID_N_HOR(iDemHor1_POR) = Rnd(Semillas(ciNumeroParametros + iDemHor1_POR))
        EscenarioHorarioDemanda(iEscen, iAnos) = Int(IID_N_HOR(iDemHor1) * ciNumeroEscDemanda + 1)
        EscenarioHorarioDemanda_POR(iEscen, iAnos) = Int(IID_N_HOR(iDemHor1_POR) * ciNumeroEscDemanda + 1)
        
        '----------- v3.0c -------------------------------
        'Por dato de entrada se puede NO sortear el perfil
        'de demanda y siempre coger el primer perfil por definición.
        If cbPerfilAleatorio(ciDEMANDA) = False Then
          EscenarioHorarioDemanda(iEscen, iAnos) = 1
          EscenarioHorarioDemanda_POR(iEscen, iAnos) = 1
        End If
        '----------- v3.0c -------------------------------
        
        'v1.1: Eólica y Solar
        IID_N_HOR(iEolHor1) = Rnd(Semillas(ciNumeroParametros + iEolHor1))
        IID_N_HOR(iEolHor1_POR) = Rnd(Semillas(ciNumeroParametros + iEolHor1_POR))
        IID_N_HOR(iSolHor1) = Rnd(Semillas(ciNumeroParametros + iSolHor1))
        IID_N_HOR(iSolHor1_POR) = Rnd(Semillas(ciNumeroParametros + iSolHor1_POR))
        EscenarioHorarioEolica(iEscen, iAnos) = Int(IID_N_HOR(iEolHor1) * ciNumeroEscEolica + 1)
        EscenarioHorarioEolica_POR(iEscen, iAnos) = Int(IID_N_HOR(iEolHor1_POR) * ciNumeroEscEolica + 1)
        EscenarioHorarioSolar(iEscen, iAnos) = Int(IID_N_HOR(iSolHor1) * ciNumeroEscSolar + 1)
        EscenarioHorarioSolar_POR(iEscen, iAnos) = Int(IID_N_HOR(iSolHor1_POR) * ciNumeroEscSolar + 1)
        
        '----------- v3.0c -------------------------------
        'Por dato de entrada se puede NO sortear el perfil
        'de eólica/solar y siempre coger el primer perfil por definición.
        If cbPerfilAleatorio(ciEOLICA) = False Then
          EscenarioHorarioEolica(iEscen, iAnos) = 1
          EscenarioHorarioEolica_POR(iEscen, iAnos) = 1
        End If
        
        If cbPerfilAleatorio(ciSOLAR) = False Then
          EscenarioHorarioSolar(iEscen, iAnos) = 1
          EscenarioHorarioSolar_POR(iEscen, iAnos) = 1
        End If
        '----------- v3.0c -------------------------------
        
        'v1.9: Hidráulica
        IID_N_HOR(iHidrMes1) = Rnd(Semillas(ciNumeroParametros + iHidrMes1))
        IID_N_HOR(iHidrMes1_POR) = Rnd(Semillas(ciNumeroParametros + iHidrMes1_POR))
        EscenarioMesHidraulica(iEscen, iAnos) = Int(IID_N_HOR(iHidrMes1) * ciNumeroEscHidr + 1)
        EscenarioMesHidraulica_POR(iEscen, iAnos) = Int(IID_N_HOR(iHidrMes1_POR) * ciNumeroEscHidr + 1)
        'Debug.Print iAnos, EscenarioMesHidraulica(iEscen, iAnos)
        
        '----------- v3.0c -------------------------------
        'Por dato de entrada se puede NO sortear el perfil
        'de hidráulica y siempre coger el primer perfil por definición.
        If cbPerfilAleatorio(ciHIDR) = False Then
          EscenarioMesHidraulica(iEscen, iAnos) = 1
          EscenarioMesHidraulica_POR(iEscen, iAnos) = 1
        End If
        '----------- v3.0c -------------------------------
        
        'v1.0 ------ fin ------
        
        'Si estamos en el primer año, i.e., 2012, no hace falta generar números aleatorios
        'porque tenemos los valores iniciales SInicial para todos los parámetros
        If iAnos = 1 Then
          'Valores iniciales de las series
          s_SerieAPI2(iEscen, iAnos) = cdSInicial(ciAPI2)
          s_SerieAPI4(iEscen, iAnos) = cdSInicial(ciAPI4)
          s_SerieCAPESIZE(iEscen, iAnos) = cdSInicial(ciCAPESIZE)
          s_SerieNBP(iEscen, iAnos) = cdSInicial(ciNBP)
          s_SerieEURUSD(iEscen, iAnos) = cdSInicial(ciEURUSD)
          s_SerieEUA(iEscen, iAnos) = cdSInicial(ciEUA)
          s_SerieDEMANDA(iEscen, iAnos) = cdSInicial(ciDEMANDA) 'v0.6
          '''s_SerieHIDR(iEscen, iAnos) = cdSInicial(ciHIDR) 'v0.7
          'v0.8
          For iMes = 1 To ciNumeroMeses
            'Como en el año 1 no se calcula la esperanza, se usa la del año 2 ya que para esta
            'serie la esperanza siempre es la misma independiente del año
            s_SerieHIDR(iEscen, iAnos) = s_SerieHIDR(iEscen, iAnos) + cdEsperanzaSeries(ciHIDR, iAnos + 1, iMes)
            s_SerieHIDR_POR(iEscen, iAnos) = s_SerieHIDR_POR(iEscen, iAnos) + cdEsperanzaSeries(ciHIDR_POR, iAnos + 1, iMes)
            
            'v1.9: esta es el valor mensual. Siempre se elige el primer escenario como dato del año inicio.
            s_SerieMesHIDR(iEscen, iAnos, iMes) = cdHidrValores(iMes, 1)
            s_SerieMesHIDR_POR(iEscen, iAnos, iMes) = cdHidrValores_POR(iMes, 1)
          Next iMes
          
          'v1.0: En el primer año el valor de cada serie horaria se pone al valor del primer escenario horario dado como dato
          'y el valor de la energía mensual del primer año se pone al valor del dato dado también.
          For iHor = 1 To ciNumeroHorasAno
            s_SerieHorDEMANDA(iAnos, iHor) = cdDemandaValores(iHor, 1)
            s_SerieHorDEMANDA_POR(iAnos, iHor) = cdDemandaValores_POR(iHor, 1)
            'v1.1: añadido Eolica y Solar
            s_SerieHorEOLICA(iAnos, iHor) = cdEolicaValores(iHor, 1)
            s_SerieHorEOLICA_POR(iAnos, iHor) = cdEolicaValores_POR(iHor, 1)
            s_SerieHorSOLAR(iAnos, iHor) = cdSolarValores(iHor, 1)
            s_SerieHorSOLAR_POR(iAnos, iHor) = cdSolarValores_POR(iHor, 1)
          Next iHor
          
          For iMes = 1 To ciNumeroMeses
            'v3.0b comentado y reemplazado por lo de abajo
            '''          s_SerieMesDEMANDA(iEscen, iAnos, iMes) = cdSInicialMensualDemanda(iMes)
            '''          s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = cdSInicialMensualDemanda_POR(iMes)
            'v2.3 comentado y reemplazado por lo que está abajo
            '''          'v1.1: añadido Eolica y Solar
            '''          s_SerieMesEOLICA(iEscen, iAnos, iMes) = cdMuMensualEolica(iMes)
            '''          s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = cdMuMensualEolica_POR(iMes)
            '''          s_SerieMesSOLAR(iEscen, iAnos, iMes) = cdMuMensualSolar(iMes)
            '''          s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = cdMuMensualSolar_POR(iMes)
            'v3.0b comentado y reemplazado por lo que está abajo
            '''          'v2.3: para la Eolica y Solar se usa una distribución log normal
            '''          s_SerieMesEOLICA(iEscen, iAnos, iMes) = Exp(cdMuMensualEolica(iMes) + cdSigmaMensualEolica(iMes) ^ 2 / 2)
            '''          s_SerieMesSOLAR(iEscen, iAnos, iMes) = Exp(cdMuMensualSolar(iMes) + cdSigmaMensualSolar(iMes) ^ 2 / 2)
            '''          s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = Exp(cdMuMensualEolica_POR(iMes) + cdSigmaMensualEolica_POR(iMes) ^ 2 / 2)
            '''          s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = Exp(cdMuMensualSolar_POR(iMes) + cdSigmaMensualSolar_POR(iMes) ^ 2 / 2)

            'v3.0b: ya se usan datos diferentes para generar la serie de demanda (media producción en lugar de crecimiento)
            s_SerieMesDEMANDA(iEscen, iAnos, iMes) = acdMuMensualDemanda(1, iMes)
            s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = acdMuMensualDemanda_POR(1, iMes)
            
            'v3.0b: Se usan datos diferentes para estas series (provienen de las tablas PARAM_EOL/SOL)
            '       Sigue siendo una lognormal para Eólica y Solar. El "1" significa que se usa el dato del primer año
            '       de estudio (que no es el año inicio tablas).
            s_SerieMesEOLICA(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica(1, iMes) + acdSigmaMensualEolica(1, iMes) ^ 2 / 2)
            s_SerieMesSOLAR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar(1, iMes) + acdSigmaMensualSolar(1, iMes) ^ 2 / 2)
            s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica_POR(1, iMes) + acdSigmaMensualEolica_POR(1, iMes) ^ 2 / 2)
            s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar_POR(1, iMes) + acdSigmaMensualSolar_POR(1, iMes) ^ 2 / 2)

          Next iMes
        
      'No estamos en el primer año, así que hay que general números aleatorios
      Else
             
        'Inicializar el valor del último mes
        If iAnos = 2 Then
            UltimoXAPI2m = cdXInicial(ciAPI2)
            UltimoPsiAPI2m = cdPsiInicial(ciAPI2)
            UltimoXAPI4m = cdXInicial(ciAPI4)
            UltimoPsiAPI4m = cdPsiInicial(ciAPI4)
            UltimoXCAPESIZEm = cdXInicial(ciCAPESIZE)
            UltimoPsiCAPESIZEm = cdPsiInicial(ciCAPESIZE)
            UltimoXNBPm = cdXInicial(ciNBP)
            UltimoPsiNBPm = cdPsiInicial(ciNBP)
            UltimoSEUAm = cdSInicial(ciEUA)
            UltimoSEURUSDm = cdSInicial(ciEURUSD)
        End If
        
        For iMes = 1 To ciNumeroMeses
        
            'En cada bucle reinicializamos los números aleatorios que usamos
            ReDim IID_N(ciNumeroParametros) As Double
            ReDim Correlados_N(ciNumeroParametros) As Double
            
            
            'v0.3: comentado y reemplazado por el generador de números aleatorios de Efra
            '''            '1a.) Obtener ciNumeroParametros números IID N(0,1) para este mes en este año y este escenario
            '''            '     con el generador de números aleatorios de VisualBasic
            '''            Call RandomNormalParametros(0, 1, ciNumeroParametros, IID_N)
            
            '1a.) Obtener ciNumeroParametros números IID N(0,1) para este mes en este año y este escenario
            '     con el generador de números aleatorios de Efra - pata negra

            IID_N(iXAPI2) = RandomNormal(0, 1, Semillas(iXAPI2))
            IID_N(iPsiAPI2) = RandomNormal(0, 1, Semillas(iPsiAPI2))
            IID_N(iXAPI4) = RandomNormal(0, 1, Semillas(iXAPI4))
            IID_N(iPsiAPI4) = RandomNormal(0, 1, Semillas(iPsiAPI4))
            IID_N(iXCAPESIZE) = RandomNormal(0, 1, Semillas(iXCAPESIZE))
            IID_N(iPsiCAPESIZE) = RandomNormal(0, 1, Semillas(iPsiCAPESIZE))
            IID_N(iXNBP) = RandomNormal(0, 1, Semillas(iXNBP))
            IID_N(iPsiNBP) = RandomNormal(0, 1, Semillas(iPsiNBP))
            IID_N(iEspEURUSD) = RandomNormal(0, 1, Semillas(iEspEURUSD))
            IID_N(iEspEUA) = RandomNormal(0, 1, Semillas(iEspEUA))
                              

            IID_N(iEspDEMANDA) = RandomNormal(cdMu(ciDEMANDA), cdSigma(ciDEMANDA), Semillas(iEspDEMANDA)) 'v0.6
            '''IID_N(iEspHIDR) = RandomNormal(cdMu(ciHIDR), cdSigma(ciHIDR), Semillas(iEspHIDR)) 'v0.7
            'Nuestra probabilidad debe caer entre [0,1]
            IID_N(iEspHIDR) = Rnd(Semillas(iEspHIDR)) 'v0.8
            'v2.0: como de momento no tenemos ningunos datos de correlación de producible
            '      hidráulico entre España y Portugal, a partir de esta versión se hace un
            '      parche y se comenta la línea de abajo de la versión v0.8 (que representaba
            '      una correlación 0 entre Esp y Por, lo cual era poco realista). En la v2.0
            '      se va a suponer que el número es exactamente el mismo para España y Portugal.
            'IID_N(iEspHIDR_POR) = Rnd(Semillas(iEspHIDR_POR)) 'v0.8
            IID_N(iEspHIDR_POR) = IID_N(iEspHIDR) 'v2.0
            
            'v3.8: ---- inicio ----
            'se cambia el valor del número aleatório al número antitético para serie
            'Hidráulica
            ANTIT_IID_N(iEscen, iAnos, iMes, iEspHIDR) = IID_N(iEspHIDR)
            ANTIT_IID_N(iEscen, iAnos, iMes, iEspHIDR_POR) = IID_N(iEspHIDR_POR)
            If bAleatoriosAntiteticos Then
                IID_N(iEspHIDR) = 1 - ANTIT_IID_N(iEscen - 1, iAnos, iMes, iEspHIDR)
                IID_N(iEspHIDR_POR) = 1 - ANTIT_IID_N(iEscen - 1, iAnos, iMes, iEspHIDR_POR)
            End If
            'v3.8: ---- fin -------
            
            'v1.0: se generan los números aleatorios para las series horarias. En concreto,
            'los números que se generan se usan para obtener valores aleatorios mensuales.
            'v3.0b reemplazado por lo de abajo. La demanda ya no se genera a través de un factor de crecimiento.
            ''' IID_N_HOR(iDemHor2) = RandomNormal(cdMuMensualDemanda(iMes), cdSigmaMensualDemanda(iMes), Semillas(ciNumeroParametros + iDemHor2))
            ''' IID_N_HOR(iDemHor2_POR) = RandomNormal(cdMuMensualDemanda_POR(iMes), cdSigmaMensualDemanda_POR(iMes), Semillas(ciNumeroParametros + iDemHor2_POR))
            
            'v3.0b: La demanda ya no se genera con un dato de crecimiento sino que con su media y desviación.
            IID_N_HOR(iDemHor2) = RandomNormal(acdMuMensualDemanda(iAnos, iMes), acdSigmaMensualDemanda(iAnos, iMes), Semillas(ciNumeroParametros + iDemHor2))
            IID_N_HOR(iDemHor2_POR) = RandomNormal(acdMuMensualDemanda_POR(iAnos, iMes), acdSigmaMensualDemanda_POR(iAnos, iMes), Semillas(ciNumeroParametros + iDemHor2_POR))

            'v3.8: ---- inicio ----
            'se cambia el valor del número aleatório al número antitético para serie
            'Demanda en España y Portugal
            ANTIT_IID_N_HOR(iEscen, iAnos, iMes, iDemHor2) = IID_N_HOR(iDemHor2)
            ANTIT_IID_N_HOR(iEscen, iAnos, iMes, iDemHor2_POR) = IID_N_HOR(iDemHor2_POR)

            If bAleatoriosAntiteticos Then
                IID_N_HOR(iDemHor2) = 2 * acdMuMensualDemanda(iAnos, iMes) - ANTIT_IID_N_HOR(iEscen - 1, iAnos, iMes, iDemHor2)
                IID_N_HOR(iDemHor2_POR) = 2 * acdMuMensualDemanda_POR(iAnos, iMes) - ANTIT_IID_N_HOR(iEscen - 1, iAnos, iMes, iDemHor2_POR)
            End If
            'v3.8: ---- fin -------

            'v2.3: comentado lo de abajo y reemplazado por una lognormal
            ''' 'v1.1: lo mismo para series de Eólica y Solar
            ''' IID_N_HOR(iEolHor2) = RandomNormal(cdMuMensualEolica(iMes), cdSigmaMensualEolica(iMes), Semillas(ciNumeroParametros + iEolHor2))
            ''' IID_N_HOR(iEolHor2_POR) = RandomNormal(cdMuMensualEolica_POR(iMes), cdSigmaMensualEolica_POR(iMes), Semillas(ciNumeroParametros + iEolHor2_POR))
            ''' IID_N_HOR(iSolHor2) = RandomNormal(cdMuMensualSolar(iMes), cdSigmaMensualSolar(iMes), Semillas(ciNumeroParametros + iSolHor2))
            ''' IID_N_HOR(iSolHor2_POR) = RandomNormal(cdMuMensualSolar_POR(iMes), cdSigmaMensualSolar_POR(iMes), Semillas(ciNumeroParametros + iSolHor2_POR))
            
            'v2.3: se cambia la eólica y la solar a una lognormal (en lugar de una normal)
            IID_N_HOR(iEolHor2) = RandomNormal(0, 1, Semillas(ciNumeroParametros + iEolHor2))
            IID_N_HOR(iSolHor2) = RandomNormal(0, 1, Semillas(ciNumeroParametros + iSolHor2))
            IID_N_HOR(iEolHor2_POR) = RandomNormal(0, 1, Semillas(ciNumeroParametros + iEolHor2_POR))
            IID_N_HOR(iSolHor2_POR) = RandomNormal(0, 1, Semillas(ciNumeroParametros + iSolHor2_POR))
            
            'v3.8: ---- inicio ----
            'se cambia el valor del número aleatório al número antitético para series que usan
            'variables aleatorias N(0,1) que son:
            'Schwartz Smith: NBP, Capesize, Api2, Api4; y tb series: €/$, EUA; Eólica y Solar
            ANTIT_IID_N(iEscen, iAnos, iMes, iXAPI2) = IID_N(iXAPI2)
            ANTIT_IID_N(iEscen, iAnos, iMes, iPsiAPI2) = IID_N(iPsiAPI2)
            ANTIT_IID_N(iEscen, iAnos, iMes, iXAPI4) = IID_N(iXAPI4)
            ANTIT_IID_N(iEscen, iAnos, iMes, iPsiAPI4) = IID_N(iPsiAPI4)
            ANTIT_IID_N(iEscen, iAnos, iMes, iXCAPESIZE) = IID_N(iXCAPESIZE)
            ANTIT_IID_N(iEscen, iAnos, iMes, iPsiCAPESIZE) = IID_N(iPsiCAPESIZE)
            ANTIT_IID_N(iEscen, iAnos, iMes, iXNBP) = IID_N(iXNBP)
            ANTIT_IID_N(iEscen, iAnos, iMes, iPsiNBP) = IID_N(iPsiNBP)
            ANTIT_IID_N(iEscen, iAnos, iMes, iEspEURUSD) = IID_N(iEspEURUSD)
            ANTIT_IID_N(iEscen, iAnos, iMes, iEspEUA) = IID_N(iEspEUA)
            
            ANTIT_IID_N_HOR(iEscen, iAnos, iMes, iEolHor2) = IID_N_HOR(iEolHor2)
            ANTIT_IID_N_HOR(iEscen, iAnos, iMes, iSolHor2) = IID_N_HOR(iSolHor2)
            ANTIT_IID_N_HOR(iEscen, iAnos, iMes, iEolHor2_POR) = IID_N_HOR(iEolHor2_POR)
            ANTIT_IID_N_HOR(iEscen, iAnos, iMes, iSolHor2_POR) = IID_N_HOR(iSolHor2_POR)

            If bAleatoriosAntiteticos Then
                IID_N(iXAPI2) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iXAPI2)
                IID_N(iPsiAPI2) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iPsiAPI2)
                IID_N(iXAPI4) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iXAPI4)
                IID_N(iPsiAPI4) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iPsiAPI4)
                IID_N(iXCAPESIZE) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iXCAPESIZE)
                IID_N(iPsiCAPESIZE) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iPsiCAPESIZE)
                IID_N(iXNBP) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iXNBP)
                IID_N(iPsiNBP) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iPsiNBP)
                IID_N(iEspEURUSD) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iEspEURUSD)
                IID_N(iEspEUA) = -ANTIT_IID_N(iEscen - 1, iAnos, iMes, iEspEUA)
                
                IID_N_HOR(iEolHor2) = -ANTIT_IID_N_HOR(iEscen - 1, iAnos, iMes, iEolHor2)
                IID_N_HOR(iSolHor2) = -ANTIT_IID_N_HOR(iEscen - 1, iAnos, iMes, iSolHor2)
                IID_N_HOR(iEolHor2_POR) = -ANTIT_IID_N_HOR(iEscen - 1, iAnos, iMes, iEolHor2_POR)
                IID_N_HOR(iSolHor2_POR) = -ANTIT_IID_N_HOR(iEscen - 1, iAnos, iMes, iSolHor2_POR)
            End If
            'v3.8: ---- fin -------
            

            'v3.8 comentado: lo de abajo solamente tenía sentido cuando la eólica y la solar se generaban con distribuciones normales
            '     como, a partir de la v2.3 ya se genera una lognormal, ya no hay que chequear si es negativo, como la serie
            '     en si, no va a serlo nunca.
            ''' 'v1.2: chequear que ningún valor de Eólica y Solar haya salido negativo. En caso de que sí, poner valor a cero.
            ''' 'Se chequean solamente eólica y solar (y no demanda) porque en el caso de la demanda se genera el porcentaje de crecimiento,
            ''' 'el cual puede salir negativo.
            ''' 'v1.5: Esto antes era un bucle if con varios elseif. El problema que causaba era que si por ejemplo la solar en España se ponía
            ''' 'a cero, ya ni se miraba la solar en Portugal por lo cual se ponían valores negativos que - a pesar de este bucle - no se eliminaban.
            ''' 'Ahora que hay un bucle IF individual para cada tecnología, ya no debería pasar.
            ''' If IID_N_HOR(iEolHor2) < 0 Then
            '''   IID_N_HOR(iEolHor2) = 0
            ''' End If
            ''' If IID_N_HOR(iEolHor2_POR) < 0 Then
            '''   IID_N_HOR(iEolHor2_POR) = 0
            ''' End If
            ''' If IID_N_HOR(iSolHor2) < 0 Then
            '''   IID_N_HOR(iSolHor2) = 0
            ''' End If
            ''' If IID_N_HOR(iSolHor2_POR) < 0 Then
            '''   IID_N_HOR(iSolHor2_POR) = 0
            ''' End If
            

            '1b.) Convertir estos "ciNumeroParametros" números IID N(0,1) en números con una
            '     correlación que nos describe la matriz Cholesky "cdCholesky"
            Call CorreladosParametros(0, ciNumeroParametros, IID_N, Correlados_N, cdCholesky)
            
            '1c.) Con estos números aleatorios N(0,1) correlados, calcular los valores de las
            '     "ciNumeroSeries" series para este año y este escenario
                  

            
            ' ---------- API2 por Meses ----------
            If iMes = 1 Then
                dXAPI2m(iMes) = -cdKappa(ciAPI2) * UltimoXAPI2m * cddtT(ciAPI2) + cdSigmaX(ciAPI2) * Correlados_N(iXAPI2) * Sqr(cddtT(ciAPI2))
                dPsiAPI2m(iMes) = cdMuPsi(ciAPI2) * cddtT(ciAPI2) + cdSigmaPsi(ciAPI2) * Correlados_N(iPsiAPI2) * Sqr(cddtT(ciAPI2))
                XAPI2m(iMes) = UltimoXAPI2m + dXAPI2m(iMes)
                PsiAPI2m(iMes) = UltimoPsiAPI2m + dPsiAPI2m(iMes)
            Else
                dXAPI2m(iMes) = -cdKappa(ciAPI2) * XAPI2m(iMes - 1) * cddtT(ciAPI2) + cdSigmaX(ciAPI2) * Correlados_N(iXAPI2) * Sqr(cddtT(ciAPI2))
                dPsiAPI2m(iMes) = cdMuPsi(ciAPI2) * cddtT(ciAPI2) + cdSigmaPsi(ciAPI2) * Correlados_N(iPsiAPI2) * Sqr(cddtT(ciAPI2))
                XAPI2m(iMes) = XAPI2m(iMes - 1) + dXAPI2m(iMes)
                PsiAPI2m(iMes) = PsiAPI2m(iMes - 1) + dPsiAPI2m(iMes)
            End If
                        
            UltimoXAPI2m = XAPI2m(iMes)
            UltimoPsiAPI2m = PsiAPI2m(iMes)
            
            'v0.4 añadido correción al forward
            If cbUsarCorrecionForward = True Then
              Suma_MesAPI2(iAnos) = Suma_MesAPI2(iAnos) + _
                                    Exp(XAPI2m(iMes) + PsiAPI2m(iMes)) + (cdForward(ciAPI2, iAnos, iMes) - cdEsperanzaSeries(ciAPI2, iAnos, iMes))
            Else
              Suma_MesAPI2(iAnos) = Suma_MesAPI2(iAnos) + Exp(XAPI2m(iMes) + PsiAPI2m(iMes))
            End If
            

            'Debug.Print s_SerieAPI2(iEscen, iAnos - 1), s_SerieAPI2(iEscen, iAnos), (cdForward(iAnos, ciAPI2) - cdEsperanzaSeries(iAnos, ciAPI2))
            ' -------- FIN API2 por Meses--------
            
            ' ---------- API4 ----------
            If iMes = 1 Then
                dXAPI4m(iMes) = -cdKappa(ciAPI4) * UltimoXAPI4m * cddtT(ciAPI4) + cdSigmaX(ciAPI4) * Correlados_N(iXAPI4) * Sqr(cddtT(ciAPI4))
                dPsiAPI4m(iMes) = cdMuPsi(ciAPI4) * cddtT(ciAPI4) + cdSigmaPsi(ciAPI4) * Correlados_N(iPsiAPI4) * Sqr(cddtT(ciAPI4))
                XAPI4m(iMes) = UltimoXAPI4m + dXAPI4m(iMes)
                PsiAPI4m(iMes) = UltimoPsiAPI4m + dPsiAPI4m(iMes)
            Else
                dXAPI4m(iMes) = -cdKappa(ciAPI4) * XAPI4m(iMes - 1) * cddtT(ciAPI4) + cdSigmaX(ciAPI4) * Correlados_N(iXAPI4) * Sqr(cddtT(ciAPI4))
                dPsiAPI4m(iMes) = cdMuPsi(ciAPI4) * cddtT(ciAPI4) + cdSigmaPsi(ciAPI4) * Correlados_N(iPsiAPI4) * Sqr(cddtT(ciAPI4))
                XAPI4m(iMes) = XAPI4m(iMes - 1) + dXAPI4m(iMes)
                PsiAPI4m(iMes) = PsiAPI4m(iMes - 1) + dPsiAPI4m(iMes)
            End If
            
            UltimoXAPI4m = XAPI4m(iMes)
            UltimoPsiAPI4m = PsiAPI4m(iMes)
            
            'v0.4 añadido correción al forward
            If cbUsarCorrecionForward = True Then
              Suma_MesAPI4(iAnos) = Suma_MesAPI4(iAnos) + _
                                    Exp(XAPI4m(iMes) + PsiAPI4m(iMes)) + (cdForward(ciAPI4, iAnos, iMes) - cdEsperanzaSeries(ciAPI4, iAnos, iMes))
            Else
              Suma_MesAPI4(iAnos) = Suma_MesAPI4(iAnos) + Exp(XAPI4m(iMes) + PsiAPI4m(iMes))
            End If
            
            
            'Debug.Print s_SerieAPI4(iEscen, iAnos - 1), s_SerieAPI4(iEscen, iAnos), (cdForward(iAnos, ciAPI4) - cdEsperanzaSeries(iAnos, ciAPI4))
            ' -------- FIN API4 --------
            
            ' ---------- CAPESIZE ----------
            If iMes = 1 Then
                dXCAPESIZEm(iMes) = -cdKappa(ciCAPESIZE) * UltimoXCAPESIZEm * cddtT(ciCAPESIZE) + cdSigmaX(ciCAPESIZE) * Correlados_N(iXCAPESIZE) * Sqr(cddtT(ciCAPESIZE))
                dPsiCAPESIZEm(iMes) = cdMuPsi(ciCAPESIZE) * cddtT(ciCAPESIZE) + cdSigmaPsi(ciCAPESIZE) * Correlados_N(iPsiCAPESIZE) * Sqr(cddtT(ciCAPESIZE))
                XCAPESIZEm(iMes) = UltimoXCAPESIZEm + dXCAPESIZEm(iMes)
                PsiCAPESIZEm(iMes) = UltimoPsiCAPESIZEm + dPsiCAPESIZEm(iMes)
            Else
                dXCAPESIZEm(iMes) = -cdKappa(ciCAPESIZE) * XCAPESIZEm(iMes - 1) * cddtT(ciCAPESIZE) + cdSigmaX(ciCAPESIZE) * Correlados_N(iXCAPESIZE) * Sqr(cddtT(ciCAPESIZE))
                dPsiCAPESIZEm(iMes) = cdMuPsi(ciCAPESIZE) * cddtT(ciCAPESIZE) + cdSigmaPsi(ciCAPESIZE) * Correlados_N(iPsiCAPESIZE) * Sqr(cddtT(ciCAPESIZE))
                XCAPESIZEm(iMes) = XCAPESIZEm(iMes - 1) + dXCAPESIZEm(iMes)
                PsiCAPESIZEm(iMes) = PsiCAPESIZEm(iMes - 1) + dPsiCAPESIZEm(iMes)
            End If
            
            UltimoXCAPESIZEm = XCAPESIZEm(iMes)
            UltimoPsiCAPESIZEm = PsiCAPESIZEm(iMes)

            'v0.4 añadido correción al forward
            If cbUsarCorrecionForward = True Then
              Suma_MesCAPESIZE(iAnos) = Suma_MesCAPESIZE(iAnos) + _
                                        Exp(XCAPESIZEm(iMes) + PsiCAPESIZEm(iMes)) + (cdForward(ciCAPESIZE, iAnos, iMes) - cdEsperanzaSeries(ciCAPESIZE, iAnos, iMes))
            Else
              Suma_MesCAPESIZE(iAnos) = Suma_MesCAPESIZE(iAnos) + Exp(XCAPESIZEm(iMes) + PsiCAPESIZEm(iMes))
            End If
            
            
            ' -------- FIN CAPESIZE --------
            
            ' ---------- NBP ----------
            If iMes = 1 Then
                dXNBPm(iMes) = -cdKappa(ciNBP) * UltimoXNBPm * cddtT(ciNBP) + cdSigmaX(ciNBP) * Correlados_N(iXNBP) * Sqr(cddtT(ciNBP))
                dPsiNBPm(iMes) = cdMuPsi(ciNBP) * cddtT(ciNBP) + cdSigmaPsi(ciNBP) * Correlados_N(iPsiNBP) * Sqr(cddtT(ciNBP))
                XNBPm(iMes) = UltimoXNBPm + dXNBPm(iMes)
                PsiNBPm(iMes) = UltimoPsiNBPm + dPsiNBPm(iMes)
            Else
                dXNBPm(iMes) = -cdKappa(ciNBP) * XNBPm(iMes - 1) * cddtT(ciNBP) + cdSigmaX(ciNBP) * Correlados_N(iXNBP) * Sqr(cddtT(ciNBP))
                dPsiNBPm(iMes) = cdMuPsi(ciNBP) * cddtT(ciNBP) + cdSigmaPsi(ciNBP) * Correlados_N(iPsiNBP) * Sqr(cddtT(ciNBP))
                XNBPm(iMes) = XNBPm(iMes - 1) + dXNBPm(iMes)
                PsiNBPm(iMes) = PsiNBPm(iMes - 1) + dPsiNBPm(iMes)
            End If
            
            UltimoXNBPm = XNBPm(iMes)
            UltimoPsiNBPm = PsiNBPm(iMes)
            
            'v0.4 añadido correción al forward
            If cbUsarCorrecionForward = True Then
              Suma_MesNBP(iAnos) = Suma_MesNBP(iAnos) + _
                                   Exp(XNBPm(iMes) + PsiNBPm(iMes)) + (cdForward(ciNBP, iAnos, iMes) - cdEsperanzaSeries(ciNBP, iAnos, iMes))
            Else
              Suma_MesNBP(iAnos) = Suma_MesNBP(iAnos) + Exp(XNBPm(iMes) + PsiNBPm(iMes))
            End If
            
            
            ' -------- FIN NBP --------
            
            ' ----------- EUA ----------
            If iMes = 1 Then
              dSEUAm(iMes) = cdKappa(ciEUA) * (cdForward(ciEUA, iAnos, iMes) - UltimoSEUAm) * cddtT(ciEUA) + _
                            cdSigma(ciEUA) * UltimoSEUAm ^ cdGamma(ciEUA) * Correlados_N(iEspEUA) * Sqr(cddtT(ciEUA))
              SEUAm(iMes) = UltimoSEUAm + dSEUAm(iMes)
            Else
              dSEUAm(iMes) = cdKappa(ciEUA) * (cdForward(ciEUA, iAnos, iMes) - SEUAm(iMes - 1)) * cddtT(ciEUA) + _
                            cdSigma(ciEUA) * SEUAm(iMes - 1) ^ cdGamma(ciEUA) * Correlados_N(iEspEUA) * Sqr(cddtT(ciEUA))
              SEUAm(iMes) = SEUAm(iMes - 1) + dSEUAm(iMes)
            End If
            UltimoSEUAm = SEUAm(iMes)
            
            Suma_MesEUA(iAnos) = Suma_MesEUA(iAnos) + SEUAm(iMes)

            'Debug.Print iAnos, s_SerieEUA(iEscen, iAnos - 1), s_SerieEUA(iEscen, iAnos)
            ' -------- FIN EUA ---------
            
            ' ----------- EURUSD ----------
            ' movimiento Browniano
            
            If iMes = 1 Then
              dSEURUSDm(iMes) = cdSigma(ciEURUSD) * UltimoSEURUSDm * Correlados_N(iEspEURUSD) + cdMu(ciEURUSD)
              SEURUSDm(iMes) = UltimoSEURUSDm + dSEURUSDm(iMes)
            Else
              
              dSEURUSDm(iMes) = cdSigma(ciEURUSD) * SEURUSDm(iMes - 1) * Correlados_N(iEspEURUSD) + cdMu(ciEURUSD)
              SEURUSDm(iMes) = SEURUSDm(iMes - 1) + dSEURUSDm(iMes)
              
            End If
            UltimoSEURUSDm = SEURUSDm(iMes)
            
            'v0.4 añadido correción al forward
            If cbUsarCorrecionForward = True Then
              Suma_MesEURUSD(iAnos) = Suma_MesEURUSD(iAnos) + SEURUSDm(iMes) + _
                                      (cdForward(ciEURUSD, iAnos, iMes) - cdEsperanzaSeries(ciEURUSD, iAnos, iMes))
            Else
              Suma_MesEURUSD(iAnos) = Suma_MesEURUSD(iAnos) + SEURUSDm(iMes)
            End If
            
            'Debug.Print s_SerieEURUSD(iEscen, iAnos - 1), s_SerieEURUSD(iEscen, iAnos), (cdForward(iAnos, ciEURUSD) - cdEsperanzaSeries(iAnos, ciEURUSD))
            ' -------- FIN EURUSD ---------
            
            ' ----------- DEMANDA ----------v0.6
            ' Como la demanda se calcula solamente una vez por año, de momento
            ' la calculamos con el número aleatorio del primer mes y ya está.
            
            If iMes = 1 Then
              s_SerieDEMANDA(iEscen, iAnos) = s_SerieDEMANDA(iEscen, iAnos - 1) * (1 + Correlados_N(iEspDEMANDA) / 100)
              'Debug.Print s_SerieDEMANDA(iEscen, iAnos)
            End If
            
            'Debug.Print s_SerieEURUSD(iEscen, iAnos - 1), s_SerieEURUSD(iEscen, iAnos), (cdForward(iAnos, ciEURUSD) - cdEsperanzaSeries(iAnos, ciEURUSD))
            ' -------- FIN DEMANDA ---------
            
            'Comentado en la versión v0.8
            ''' ' ----------- HIDR ----------v0.7
            ''' ' Como la demanda se calcula solamente una vez por año, de momento
            ''' ' la calculamos con el número aleatoria del primer mes y ya está.
            '''
            ''' If iMes = 1 Then
            '''   s_SerieHIDR(iEscen, iAnos) = s_SerieHIDR(iEscen, iAnos - 1) * (1 + Correlados_N(iEspHIDR) / 100)
            '''   'Debug.Print s_SerieHIDR(iEscen, iAnos)
            ''' End If
            '''
            ''' 'Debug.Print s_SerieEURUSD(iEscen, iAnos - 1), s_SerieEURUSD(iEscen, iAnos), (cdForward(iAnos, ciEURUSD) - cdEsperanzaSeries(iAnos, ciEURUSD))
            ''' ' -------- FIN HIDR ---------
            
            ' ----------- HIDR ----------v0.8
            ' Basado el los percentiles dados en los datos de entrada
            ProximoBloque = 0
            ProbabilidadAcumulada = 0
            PorcentajeProbabilidad = 0
            
            For iBlq = 1 To ciNumeroBloquesHidr - 1
                       
              'Se comprueba si el valor de Correlados_N(iEspHIDR) está entre el bloque iBlq y el siguiente
              If Correlados_N(iEspHIDR) >= cdHidraulicaProbabilidad(iMes, iBlq) And _
                 Correlados_N(iEspHIDR) <= cdHidraulicaProbabilidad(iMes, iBlq + 1) Then
                 
                 ProximoBloque = iBlq
                 Exit For
              
              End If
            
            Next iBlq
     
            PorcentajeProbabilidad = (Correlados_N(iEspHIDR) - cdHidraulicaProbabilidad(iMes, ProximoBloque)) / (cdHidraulicaProbabilidad(iMes, ProximoBloque + 1) - cdHidraulicaProbabilidad(iMes, ProximoBloque))
            SHIDRm(iMes) = cdHidraulicaValores(iMes, ProximoBloque) + PorcentajeProbabilidad * (cdHidraulicaValores(iMes, ProximoBloque + 1) - cdHidraulicaValores(iMes, ProximoBloque))
                         
            'Esto solamente es la suma de la hidráulica producible de los meses. La hidráulica fija se suma después.
            Suma_MesHIDR(iAnos) = Suma_MesHIDR(iAnos) + SHIDRm(iMes)
            'Debug.Print iAnos, iMes, SHIDRm(iMes)
            ' -------- FIN HIDR ---------
            
            ' ----------- HIDR_POR ----------v0.8
            ' Basado el los percentiles dados en los datos de entrada
            ProximoBloque = 0
            ProbabilidadAcumulada = 0
            PorcentajeProbabilidad = 0
            
            For iBlq = 1 To ciNumeroBloquesHidr - 1
                       
              'Se comprueba si el valor de Correlados_N(iEspHIDR) está entre el bloque iBlq y el siguiente
              If Correlados_N(iEspHIDR_POR) >= cdHidraulicaProbabilidad_POR(iMes, iBlq) And _
                 Correlados_N(iEspHIDR_POR) <= cdHidraulicaProbabilidad_POR(iMes, iBlq + 1) Then
                 
                 ProximoBloque = iBlq
                 Exit For
              
              End If
            
            Next iBlq
     
            PorcentajeProbabilidad = (Correlados_N(iEspHIDR_POR) - cdHidraulicaProbabilidad_POR(iMes, ProximoBloque)) / (cdHidraulicaProbabilidad_POR(iMes, ProximoBloque + 1) - cdHidraulicaProbabilidad_POR(iMes, ProximoBloque))
            SHIDRm_POR(iMes) = cdHidraulicaValores_POR(iMes, ProximoBloque) + PorcentajeProbabilidad * (cdHidraulicaValores_POR(iMes, ProximoBloque + 1) - cdHidraulicaValores_POR(iMes, ProximoBloque))

            'Esto solamente es la suma de la hidráulica producible de los meses. La hidráulica fija se suma después.
            Suma_MesHIDR_POR(iAnos) = Suma_MesHIDR_POR(iAnos) + SHIDRm_POR(iMes)
            'Debug.Print iAnos, iMes, SHIDRm(iMes)
            ' -------- FIN HIDR_POR ---------
            
            'v1.0 ------------- Cálculo mensual para series horarias -----------------------
            
            'v3.0b: se reemplaza por lo que está abajo
            '''            'Cálculo Demanda mensual España y Portugal
            '''            s_SerieMesDEMANDA(iEscen, iAnos, iMes) = s_SerieMesDEMANDA(iEscen, iAnos - 1, iMes) * (1 + IID_N_HOR(iDemHor2) / 100)
            '''            s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = s_SerieMesDEMANDA_POR(iEscen, iAnos - 1, iMes) * (1 + IID_N_HOR(iDemHor2_POR) / 100)
            '''            'Debug.Print s_SerieMesDEMANDA(iEscen, iAnos, iMes)
            
            'v2.3: se reemplaza la normal por una log-normal
            '''  'v1.1: Cálculo Eólica y Solar mensual España y Portugal
            '''  s_SerieMesEOLICA(iEscen, iAnos, iMes) = IID_N_HOR(iEolHor2)
            '''  s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = IID_N_HOR(iEolHor2_POR)
            '''  s_SerieMesSOLAR(iEscen, iAnos, iMes) = IID_N_HOR(iSolHor2)
            '''  s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = IID_N_HOR(iSolHor2_POR)
            
            'v3.0b: se reemplaza por le que está abajo (sigue siendo una lognormal pero ahora los datos de entrada dependen de años).
            ''' 'v2.3: se cambia la eólica y la solar y ahora es una lognormal
            ''' s_SerieMesEOLICA(iEscen, iAnos, iMes) = Exp(cdMuMensualEolica(iMes) + cdSigmaMensualEolica(iMes) * IID_N_HOR(iEolHor2))
            ''' s_SerieMesSOLAR(iEscen, iAnos, iMes) = Exp(cdMuMensualSolar(iMes) + cdSigmaMensualSolar(iMes) * IID_N_HOR(iSolHor2))
            ''' s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = Exp(cdMuMensualEolica_POR(iMes) + cdSigmaMensualEolica_POR(iMes) * IID_N_HOR(iEolHor2_POR))
            ''' s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = Exp(cdMuMensualSolar_POR(iMes) + cdSigmaMensualSolar_POR(iMes) * IID_N_HOR(iSolHor2_POR))
            ''' 'v3.0b: Demanda:
            ''' '       Cálculo Demanda mensual España y Portugal (ya no se calcula con un %de crecimiento sin que directamente)
            ''' 'v3.0c: Se ha añadido el IF
            ''' If cbSerieAleatoria(ciDEMANDA) = True Then
            '''   s_SerieMesDEMANDA(iEscen, iAnos, iMes) = IID_N_HOR(iDemHor2)
            '''   s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = IID_N_HOR(iDemHor2_POR)
            ''' Else
            '''   s_SerieMesDEMANDA(iEscen, iAnos, iMes) = acdMuMensualDemanda(iAnos, iMes)
            '''   s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = acdMuMensualDemanda_POR(iAnos, iMes)
            ''' End If
            ''' 'Debug.Print iEscen, iAnos, iMes, s_SerieMesDEMANDA(iEscen, iAnos, iMes)
            
            s_SerieMesDEMANDA(iEscen, iAnos, iMes) = IID_N_HOR(iDemHor2)
            ' If iMes = 2 And iAnos = 2 Then
            '     Debug.Print EscenarioHorarioDemanda(iEscen, iAnos), iEscen, iAnos, iMes, s_SerieMesDEMANDA(iEscen, iAnos, iMes)
            ' End If
            s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = IID_N_HOR(iDemHor2_POR)
            
            'v3.0b: Eólica y Solar:
            '       A partir de esta versión se usan datos de entrada diferentes para Demanda, Solar y Eólica (que provienen de hojas de
            '       entrada PARAM_DEM, PARAM_EOL, y PARAM_SOL. La diferencia más importante es que estos datos ahora dependen del año también.
            s_SerieMesEOLICA(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica(iAnos, iMes) + acdSigmaMensualEolica(iAnos, iMes) * IID_N_HOR(iEolHor2))
            s_SerieMesSOLAR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar(iAnos, iMes) + acdSigmaMensualSolar(iAnos, iMes) * IID_N_HOR(iSolHor2))
            s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica_POR(iAnos, iMes) + acdSigmaMensualEolica_POR(iAnos, iMes) * IID_N_HOR(iEolHor2_POR))
            s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar_POR(iAnos, iMes) + acdSigmaMensualSolar_POR(iAnos, iMes) * IID_N_HOR(iSolHor2_POR))
                        
            ' -----------  v3.0c --------------
            ' Si existe un boolean correspondiente algunas series se mantienen fijas y toman su valor esperado.
            
            'DEMANDA
            If cbSerieAleatoria(ciDEMANDA) = False And iEscen = 1 Then
              s_SerieMesDEMANDA(iEscen, iAnos, iMes) = acdMuMensualDemanda(iAnos, iMes)
              s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = acdMuMensualDemanda_POR(iAnos, iMes)
            ElseIf cbSerieAleatoria(ciDEMANDA) = False And iEscen > 1 Then
              s_SerieMesDEMANDA(iEscen, iAnos, iMes) = s_SerieMesDEMANDA(iEscen - 1, iAnos, iMes)
              s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) = s_SerieMesDEMANDA_POR(iEscen - 1, iAnos, iMes)
            End If
            
            'EOLICA
            If cbSerieAleatoria(ciEOLICA) = False And iEscen = 1 Then
              s_SerieMesEOLICA(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica(iAnos, iMes) + acdSigmaMensualEolica(iAnos, iMes) ^ 2 / 2)
              s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica_POR(iAnos, iMes) + acdSigmaMensualEolica_POR(iAnos, iMes) ^ 2 / 2)
            ElseIf cbSerieAleatoria(ciEOLICA) = False And iEscen > 1 Then
              s_SerieMesEOLICA(iEscen, iAnos, iMes) = s_SerieMesEOLICA(iEscen - 1, iAnos, iMes)
              s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = s_SerieMesEOLICA_POR(iEscen - 1, iAnos, iMes)
            End If


            'SOLAR
            If cbSerieAleatoria(ciSOLAR) = False And iEscen = 1 Then
              s_SerieMesSOLAR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar(iAnos, iMes) + acdSigmaMensualSolar(iAnos, iMes) ^ 2 / 2)
              s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar_POR(iAnos, iMes) + acdSigmaMensualSolar_POR(iAnos, iMes) ^ 2 / 2)
            ElseIf cbSerieAleatoria(ciSOLAR) = False And iEscen > 1 Then
              s_SerieMesSOLAR(iEscen, iAnos, iMes) = s_SerieMesSOLAR(iEscen - 1, iAnos, iMes)
              s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = s_SerieMesSOLAR_POR(iEscen - 1, iAnos, iMes)
            End If
            
            ''' 'EOLICA
            ''' If cbSerieAleatoria(ciEOLICA) = False Then
            '''   s_SerieMesEOLICA(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica(iAnos, iMes) + acdSigmaMensualEolica(iAnos, iMes) ^ 2 / 2)
            '''   s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualEolica_POR(iAnos, iMes) + acdSigmaMensualEolica_POR(iAnos, iMes) ^ 2 / 2)
            ''' End If
            ''' 'SOLAR
            ''' If cbSerieAleatoria(ciSOLAR) = False Then
            '''   s_SerieMesSOLAR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar(iAnos, iMes) + acdSigmaMensualSolar(iAnos, iMes) ^ 2 / 2)
            '''   s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) = Exp(acdMuMensualSolar_POR(iAnos, iMes) + acdSigmaMensualSolar_POR(iAnos, iMes) ^ 2 / 2)
            ''' End If
            ' -----------  FIN v3.0c --------------
            
            ' If iMes = 1 And iEscen = 2 Then
            '   Debug.Print iEscen, iAnos, iMes, s_SerieMesDEMANDA(iEscen, iAnos, iMes)
            ' End If
            'v1.0 ------------- FIN Cálculo mensual para series horarias -----------------------
            
        Next iMes
        
        'Escribir el valor de la serie y usar o no el término de la correción de (Forward - Esperanza)
        'v0.4 la corrección al forward ya se hace antes
        ''' If cbUsarCorrecionForward = True Then
        '''     s_SerieAPI2(iEscen, iAnos) = Suma_MesAPI2(iAnos) / ciNumeroMeses + (cdForward(iAnos, ciAPI2) - cdEsperanzaSeries(iAnos, ciAPI2))
        '''     s_SerieAPI4(iEscen, iAnos) = Suma_MesAPI4(iAnos) / ciNumeroMeses + (cdForward(iAnos, ciAPI4) - cdEsperanzaSeries(iAnos, ciAPI4))
        '''     s_SerieCAPESIZE(iEscen, iAnos) = Suma_MesCAPESIZE(iAnos) / ciNumeroMeses + (cdForward(iAnos, ciCAPESIZE) - cdEsperanzaSeries(iAnos, ciCAPESIZE))
        '''     s_SerieNBP(iEscen, iAnos) = Suma_MesNBP(iAnos) / ciNumeroMeses + (cdForward(iAnos, ciNBP) - cdEsperanzaSeries(iAnos, ciNBP))
        '''     s_SerieEUA(iEscen, iAnos) = Suma_MesEUA(iAnos) / ciNumeroMeses
        '''     s_SerieEURUSD(iEscen, iAnos) = Suma_MesEURUSD(iAnos) / ciNumeroMeses + (cdForward(iAnos, ciEURUSD) - cdEsperanzaSeries(iAnos, ciEURUSD))
        ''' Else
        '''     s_SerieAPI2(iEscen, iAnos) = Suma_MesAPI2(iAnos) / ciNumeroMeses
        '''     s_SerieAPI4(iEscen, iAnos) = Suma_MesAPI4(iAnos) / ciNumeroMeses
        '''     s_SerieCAPESIZE(iEscen, iAnos) = Suma_MesCAPESIZE(iAnos) / ciNumeroMeses
        '''     s_SerieNBP(iEscen, iAnos) = Suma_MesNBP(iAnos) / ciNumeroMeses
        '''     s_SerieEUA(iEscen, iAnos) = Suma_MesEUA(iAnos) / ciNumeroMeses
        '''     s_SerieEURUSD(iEscen, iAnos) = Suma_MesEURUSD(iAnos) / ciNumeroMeses
        ''' End If
        
        'v0.4 la corrección al forward ya se hace antes
        s_SerieAPI2(iEscen, iAnos) = Suma_MesAPI2(iAnos) / ciNumeroMeses
        s_SerieAPI4(iEscen, iAnos) = Suma_MesAPI4(iAnos) / ciNumeroMeses
        s_SerieCAPESIZE(iEscen, iAnos) = Suma_MesCAPESIZE(iAnos) / ciNumeroMeses
        s_SerieNBP(iEscen, iAnos) = Suma_MesNBP(iAnos) / ciNumeroMeses
        s_SerieEUA(iEscen, iAnos) = Suma_MesEUA(iAnos) / ciNumeroMeses
        s_SerieEURUSD(iEscen, iAnos) = Suma_MesEURUSD(iAnos) / ciNumeroMeses
        's_SerieEUA(iEscen, iAnos) = s_SerieEUA(iEscen, iAnos - 1) * 1 + dSEUAt(iAnos)
        
        'v0.8 Hay que sumar lo que nos ha salido de hidráulica producible en este año
        s_SerieHIDR(iEscen, iAnos) = Suma_MesHIDR(iAnos)  'v0.8
        s_SerieHIDR_POR(iEscen, iAnos) = Suma_MesHIDR_POR(iAnos)  'v0.8
        
        '----------------------------- v3.0c ----------------------------------------
        ' A continuación se corrigen los valores de las series si existe
        ' un boolean que dice que hay que mantenerlo fijo
        Dim SumaEsperanzaExacta As Double
                        
        'API2
        SumaEsperanzaExacta = 0
        If cbSerieAleatoria(ciAPI2) = False Then
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciAPI2, iAnos, iMes)
            Next iMes
        
            s_SerieAPI2(iEscen, iAnos) = SumaEsperanzaExacta / ciNumeroMeses
        End If
        
        'API4
        SumaEsperanzaExacta = 0
        If cbSerieAleatoria(ciAPI4) = False Then
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciAPI4, iAnos, iMes)
            Next iMes
        
            s_SerieAPI4(iEscen, iAnos) = SumaEsperanzaExacta / ciNumeroMeses
        End If
        
        'CAPESIZE
        SumaEsperanzaExacta = 0
        If cbSerieAleatoria(ciCAPESIZE) = False Then
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciCAPESIZE, iAnos, iMes)
            Next iMes
        
            s_SerieCAPESIZE(iEscen, iAnos) = SumaEsperanzaExacta / ciNumeroMeses
        End If
        
        'NBP
        SumaEsperanzaExacta = 0
        If cbSerieAleatoria(ciNBP) = False Then
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciNBP, iAnos, iMes)
            Next iMes
        
            s_SerieNBP(iEscen, iAnos) = SumaEsperanzaExacta / ciNumeroMeses
        End If
        
        'EURUSD
        SumaEsperanzaExacta = 0
        If cbSerieAleatoria(ciEURUSD) = False Then
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciEURUSD, iAnos, iMes)
            Next iMes
        
            s_SerieEURUSD(iEscen, iAnos) = SumaEsperanzaExacta / ciNumeroMeses
        End If
        
        'EUA
        SumaEsperanzaExacta = 0
        If cbSerieAleatoria(ciEUA) = False Then
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciEUA, iAnos, iMes)
            Next iMes
        
            s_SerieEUA(iEscen, iAnos) = SumaEsperanzaExacta / ciNumeroMeses
        End If
        
        'HIDR y HIDR_POR
        If cbSerieAleatoria(ciHIDR) = False Then
            SumaEsperanzaExacta = 0
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciHIDR, iAnos, iMes)
            Next iMes
            s_SerieHIDR(iEscen, iAnos) = SumaEsperanzaExacta
          
            SumaEsperanzaExacta = 0
            For iMes = 1 To ciNumeroMeses
              SumaEsperanzaExacta = SumaEsperanzaExacta + cdEsperanzaSeries(ciHIDR_POR, iAnos, iMes)
            Next iMes
            'v3.0_e: la división por el número de meses era errónea y se ha eliminado
            ''s_SerieHIDR_POR(iEscen, iAnos) = SumaEsperanzaExacta/ciNumeroMeses
            s_SerieHIDR_POR(iEscen, iAnos) = SumaEsperanzaExacta
          
        End If
        '----------------------------- FIN v3.0c ----------------------------------------

        
      End If
      
      'v1.0 ----------- Cálculo de los valores horarios de las series ---------------
      'Aquí se obtienen los valores horarios a partir del escenario horario escogido y los
      'valores mensuales generados anteriormente.
      
      '' '3.0c:
      '' ReDim ValorFijoDemanda(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
      '' ReDim ValorFijoDemanda_POR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
      '' ReDim ValorFijoEolica(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
      '' ReDim ValorFijoEolica_POR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
      '' ReDim ValorFijoSolar(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double
      '' ReDim ValorFijoSolar_POR(ciNumeroAnos, clNumeroPeriodosPorAno, clNumeroEstadosPorPeriodo) As Double

      ' For iMes = 1 To ciNumeroMeses
      '   s_SerieMesDEMANDA(iEscen, iAnos, iMes) = 0
      ' Next iMes
      
      For iHor = 1 To ciNumeroHorasAno
        For iMes = 1 To ciNumeroMeses
        
          If iHor <= ciUltimaHoraMes(iMes) And iHor >= ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + 1 Then
            'Demanda horaria:
            'Cada hora del escenario horario escogido, i.e. EscenarioHorarioDemanda(iEscen, iAnos), hay que multiplicarla
            'por un factor, dependiendo si el valor aleatorio de demanda mensual s_SerieMesDEMANDA es mayor o inferior a la
            'demanda que se obtiene en el escenario horario fijo cdEnergiaEscMes.
            s_SerieHorDEMANDA(iAnos, iHor) = cdDemandaValores(iHor, EscenarioHorarioDemanda(iEscen, iAnos)) * _
                s_SerieMesDEMANDA(iEscen, iAnos, iMes) / cdEnergiaEscMes(EscenarioHorarioDemanda(iEscen, iAnos), iMes)
            s_SerieHorDEMANDA_POR(iAnos, iHor) = cdDemandaValores_POR(iHor, EscenarioHorarioDemanda_POR(iEscen, iAnos)) * _
                s_SerieMesDEMANDA_POR(iEscen, iAnos, iMes) / cdEnergiaEscMes_POR(EscenarioHorarioDemanda_POR(iEscen, iAnos), iMes)
            'v1.1: Eólica y Solar horaria
            s_SerieHorEOLICA(iAnos, iHor) = cdEolicaValores(iHor, EscenarioHorarioEolica(iEscen, iAnos)) * _
                s_SerieMesEOLICA(iEscen, iAnos, iMes) / cdEolicaEscMes(EscenarioHorarioEolica(iEscen, iAnos), iMes)
            s_SerieHorEOLICA_POR(iAnos, iHor) = cdEolicaValores_POR(iHor, EscenarioHorarioEolica_POR(iEscen, iAnos)) * _
                s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) / cdEolicaEscMes_POR(EscenarioHorarioEolica_POR(iEscen, iAnos), iMes)
                
            s_SerieHorSOLAR(iAnos, iHor) = cdSolarValores(iHor, EscenarioHorarioSolar(iEscen, iAnos)) * _
                s_SerieMesSOLAR(iEscen, iAnos, iMes) / cdSolarEscMes(EscenarioHorarioSolar(iEscen, iAnos), iMes)
            s_SerieHorSOLAR_POR(iAnos, iHor) = cdSolarValores_POR(iHor, EscenarioHorarioSolar_POR(iEscen, iAnos)) * _
                s_SerieMesSOLAR_POR(iEscen, iAnos, iMes) / cdSolarEscMes_POR(EscenarioHorarioSolar_POR(iEscen, iAnos), iMes)
          End If
                    
        Next iMes
      Next iHor
      
      ''' 'Test: sumar las horas fijas por factor y la suma por mes.
      ''' Dim help As Double
      ''' For iMes = 1 To 12
      '''   Debug.Print "esc", iEscen, "ano", iAnos, "mes", iMes, "solar", s_SerieMesSOLAR_POR(iEscen, iAnos, iMes)
      ''' Next iMes
      ''' help = 0
      ''' If iEscen > 1 Then
      '''   For iHor = 1 To ciNumeroHorasAno
      '''     help = help + Abs(hValorEscen(iAnos, iHor) - s_SerieHorDEMANDA(iAnos, iHor))
      '''   Next iHor
      '''   Debug.Print "iEscen:", iEscen, "Ano:", iAnos, "Valor(iEsc-(iEsc-1)):", help
      ''' End If
      ''' For iHor = 1 To ciNumeroHorasAno
      '''   hValorEscen(iAnos, iHor) = s_SerieHorDEMANDA(iAnos, iHor)
      ''' Next iHor
 

      ''' help = 0
      ''' For iHor = 1 To ciNumeroHorasAno
      '''   help = help + s_SerieHorSOLAR_POR(iAnos, iHor)
      ''' Next iHor
      ''' help = help * cdMWhATWh
      ''' Debug.Print "iEscen:", iEscen, "Ano:", iAnos, "EolicaEspHor", help
      ''' 
      ''' For iMes = 1 To ciNumeroMeses
      '''   help = help - s_SerieMesSOLAR_POR(iEscen, iAnos, iMes)
      '''   'Debug.Print iMes, s_SerieMesEOLICA_POR(iEscen, iAnos, iMes) / cdMWhATWh
      ''' Next iMes
      ''' 
      ''' Debug.Print "iEscen:", iEscen, "Ano:", iAnos, "SolarPorMens", help

      
      'v1.0 ----------- FIN Cálculo de los valores horarios de las series ---------------
      
      'El valor inicial de las series de demanda punta está puesto a cero. En el siguente
      'bucle, se recorren todas las horas del año y se elige la con el valor más alto.
      
      For iHor = 1 To ciNumeroHorasAno
      
        'Para España: Si el valor actual el mayor que el de las horas anteriores, lo reemplazamos
        If s_SerieHorDEMANDA(iAnos, iHor) > s_SeriePUN_ESP(iEscen, iAnos) Then
          s_SeriePUN_ESP(iEscen, iAnos) = s_SerieHorDEMANDA(iAnos, iHor)
          'Debug.Print iEscen, iAnos, s_SeriePUN_ESP(iEscen, iAnos)
        End If
        
        'Para Portugal: Si el valor actual el mayor que el de las horas anteriores, lo reemplazamos
        If s_SerieHorDEMANDA_POR(iAnos, iHor) > s_SeriePUN_POR(iEscen, iAnos) Then
          s_SeriePUN_POR(iEscen, iAnos) = s_SerieHorDEMANDA_POR(iAnos, iHor)
        End If
        
        'Para Mibel: Si el valor actual el mayor que el de las horas anteriores, lo reemplazamos
        If (s_SerieHorDEMANDA(iAnos, iHor) + s_SerieHorDEMANDA_POR(iAnos, iHor)) > s_SeriePUN_MIB(iEscen, iAnos) Then
          s_SeriePUN_MIB(iEscen, iAnos) = s_SerieHorDEMANDA(iAnos, iHor) + s_SerieHorDEMANDA_POR(iAnos, iHor)
        End If
        
      Next iHor
      'Debug.Print "iEscen:", iEscen, "Ano:", iAnos, s_SeriePUN_ESP(iEscen, iAnos)
      'v2.1 ----------- obtener demanda punta españa, portugal y mibel ------------------
      
      
      'v2.1 ----------- FIN obtener demanda punta españa, portugal y mibel --------------
      
      'v1.9 ----------- Cálculo de los valores mensuales de la serie hidráulica ---------------
      'A partir del dato anual que se ha calculado, se obtienen los resultados mensuales
      'multiplicando por el factor adecuado según el perfil. Solamente se hace a partir del segundo
      'año, ya que el primero se pone al valor del escenario 1.
      If cdHidrEscMes(EscenarioMesHidraulica(iEscen, iAnos)) > 0 And iAnos > 1 Then
        For iMes = 1 To ciNumeroMeses
          s_SerieMesHIDR(iEscen, iAnos, iMes) = s_SerieHIDR(iEscen, iAnos) * cdHidrValores(iMes, EscenarioMesHidraulica(iEscen, iAnos)) _
                                                    / cdHidrEscMes(EscenarioMesHidraulica(iEscen, iAnos))
        Next iMes
      End If
      
      If cdHidrEscMes_POR(EscenarioMesHidraulica_POR(iEscen, iAnos)) > 0 And iAnos > 1 Then
        For iMes = 1 To ciNumeroMeses
          s_SerieMesHIDR_POR(iEscen, iAnos, iMes) = s_SerieHIDR_POR(iEscen, iAnos) * cdHidrValores_POR(iMes, EscenarioMesHidraulica_POR(iEscen, iAnos)) _
                                                    / cdHidrEscMes_POR(EscenarioMesHidraulica_POR(iEscen, iAnos))
        Next iMes
      End If

      'v1.9 ----------- FIN Cálculo de los valores mensuales de la serie hidráulica ---------------
      
      '2.) --  v1.6: Cálculo de los estados por periodos a partir de las series horarias --
      'v1.6: En esta versión se mueve el punto 2.) - que anteriormente se hacía después del bucle de escenarios -
      'dentro de este bucle. De esta manera nos podemos deshacer de la dependencia de clNumeroEscenarios de todas
      'las variables - lo cual causa problemas de memoria.
      
      '2a.) Definition of local variables
      ReDim s_SerieHorDemNeta(ciNumeroAnos, ciNumeroHorasAno) As Double 'Serie horaria de demanda neta
      ReDim s_SerieHorDemNeta_POR(ciNumeroAnos, ciNumeroHorasAno) As Double 'Serie horaria de demanda neta
      Dim IndicesHoras() As Double 'Vector que contiene el número chronológico de cada hora ordenada
      Dim IndicesHoras_POR() As Double 'Vector que contiene el número chronológico de cada hora ordenada para Portugal
        
      Dim LimSup As Double 'variable auxiliar
      Dim Cont As Integer 'contador auxiliar
      Dim DurTemp As Double 'duración temporal
      Dim DurTemp_POR As Double 'duración temporal
      Dim SumaAuxDemanda As Double 'variable auxiliar
      Dim SumaAuxEolica As Double 'variable auxiliar
      Dim SumaAuxSolar As Double 'variable auxiliar
      Dim SumaAuxDemanda_POR As Double 'variable auxiliar
      Dim SumaAuxEolica_POR As Double 'variable auxiliar
      Dim SumaAuxSolar_POR As Double 'variable auxiliar
      Dim TotalMes As Double 'var debug
      
      '2b.) Calcular serie horaria de la demanda neta
      For iHor = 1 To ciNumeroHorasAno
        'Demanda neta se calcula como: la demanda menos eólica menos solar

        s_SerieHorDemNeta(iAnos, iHor) = s_SerieHorDEMANDA(iAnos, iHor) - _
                                                 s_SerieHorEOLICA(iAnos, iHor) - _
                                                 s_SerieHorSOLAR(iAnos, iHor)

        s_SerieHorDemNeta_POR(iAnos, iHor) = s_SerieHorDEMANDA_POR(iAnos, iHor) - _
                                                     s_SerieHorEOLICA_POR(iAnos, iHor) - _
                                                     s_SerieHorSOLAR_POR(iAnos, iHor)
        'Si hay más régimen especial que demanda, la demanda neta se pone a cero
        If s_SerieHorDemNeta(iAnos, iHor) < 0 Then
          s_SerieHorDemNeta(iAnos, iHor) = 0
        ElseIf s_SerieHorDemNeta_POR(iAnos, iHor) < 0 Then
          s_SerieHorDemNeta_POR(iAnos, iHor) = 0
        End If

      Next iHor

      '2c.) Calcular estados de la serie horaria de la demanda neta
          
      For iMes = 1 To ciNumeroMeses
    
           ReDim VectorDemNetaMensual(1 To ciDuracionMes(iMes)) As Double
           ReDim VectorDemNetaMensual_POR(1 To ciDuracionMes(iMes)) As Double
           ReDim IndicesHoras(1 To ciDuracionMes(iMes)) As Double
           ReDim IndicesHoras_POR(1 To ciDuracionMes(iMes)) As Double
           
           '--- Inicio v3.2 ----------
           ReDim PertenenciaEstado(1 To ciDuracionMes(iMes)) As Double
           ReDim PertenenciaEstado_POR(1 To ciDuracionMes(iMes)) As Double
           '--- Fin v3.2 ---
    
           LimSup = ciDuracionMes(iMes)
           Cont = 1
           DurTemp = cdDuracionEstados(iAnos, iMes, Cont)
           DurTemp_POR = cdDuracionEstados_POR(iAnos, iMes, Cont)
           SumaAuxDemanda = 0
           SumaAuxEolica = 0
           SumaAuxSolar = 0
           SumaAuxDemanda_POR = 0
           SumaAuxEolica_POR = 0
           SumaAuxSolar_POR = 0
           TotalMes = 0
    
           'Inicializar el VectorDemNetaMensual con los datos horarios de demanda neta
           For iHor = 1 To ciDuracionMes(iMes)
             VectorDemNetaMensual(iHor) = s_SerieHorDemNeta(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + iHor)
             VectorDemNetaMensual_POR(iHor) = s_SerieHorDemNeta_POR(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + iHor)
             IndicesHoras(iHor) = iHor
             IndicesHoras_POR(iHor) = iHor
           Next iHor
    
           'Ordenar el VectorDemNetaMensual (de mayor a menos) y calcular el índice cronológico
           'de las horas correspondientes para España y Portugal
           Call ObtenerMonotonasQuickSort(VectorDemNetaMensual, 1, LimSup, IndicesHoras)
           Call ObtenerMonotonasQuickSort(VectorDemNetaMensual_POR, 1, LimSup, IndicesHoras_POR)
    
           'Calcular los estados con duración fija
           For iHor = 1 To ciDuracionMes(iMes)
    
             SumaAuxDemanda = SumaAuxDemanda + s_SerieHorDEMANDA(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + IndicesHoras(iHor))
             SumaAuxDemanda_POR = SumaAuxDemanda_POR + s_SerieHorDEMANDA_POR(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + IndicesHoras_POR(iHor))
    
             SumaAuxEolica = SumaAuxEolica + s_SerieHorEOLICA(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + IndicesHoras(iHor))
             SumaAuxEolica_POR = SumaAuxEolica_POR + s_SerieHorEOLICA_POR(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + IndicesHoras_POR(iHor))
    
             SumaAuxSolar = SumaAuxSolar + s_SerieHorSOLAR(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + IndicesHoras(iHor))
             SumaAuxSolar_POR = SumaAuxSolar_POR + s_SerieHorSOLAR_POR(iAnos, ciUltimaHoraMes(iMes) - ciDuracionMes(iMes) + IndicesHoras_POR(iHor))
             
             '---- Inicio v3.2 ----------
             PertenenciaEstado(IndicesHoras(iHor)) = Cont
             PertenenciaEstado_POR(IndicesHoras_POR(iHor)) = Cont
             '---- FIN v3.2 -------------
    
             'Si llegamos a la última hora del estado Cont
             'OJO: Este bucle if solamente funciona si las duraciones en Portugal y España son iguales. Si no lo son,
             'hay que adaptar el bucle IF.
             If iHor >= DurTemp Then
    
               'Calcular el valor medio para cada estado 'Cont'
               cdEstadosDEMANDA(iAnos, iMes, Cont) = SumaAuxDemanda / cdDuracionEstados(iAnos, iMes, Cont)
               cdEstadosEOLICA(iAnos, iMes, Cont) = SumaAuxEolica / cdDuracionEstados(iAnos, iMes, Cont)
               cdEstadosSOLAR(iAnos, iMes, Cont) = SumaAuxSolar / cdDuracionEstados(iAnos, iMes, Cont)
               cdEstadosDEMANDA_POR(iAnos, iMes, Cont) = SumaAuxDemanda_POR / cdDuracionEstados(iAnos, iMes, Cont)
               cdEstadosEOLICA_POR(iAnos, iMes, Cont) = SumaAuxEolica_POR / cdDuracionEstados(iAnos, iMes, Cont)
               cdEstadosSOLAR_POR(iAnos, iMes, Cont) = SumaAuxSolar_POR / cdDuracionEstados(iAnos, iMes, Cont)

               'Poner el valor de la duración del siguiente estado y reinicializar variables auxiliares
               If Cont < clNumeroEstadosPorPeriodo Then
                 DurTemp = DurTemp + cdDuracionEstados(iAnos, iMes, Cont + 1)
               End If
               Cont = Cont + 1
               SumaAuxDemanda = 0
               SumaAuxDemanda_POR = 0
               SumaAuxEolica = 0
               SumaAuxEolica_POR = 0
               SumaAuxSolar = 0
               SumaAuxSolar_POR = 0
    
             End If
    
           Next iHor

           
           '---- Inicio v3.2 ----------
           'Calcular la matriz de transiciones para este Año y Mes usando el vector
           'PertenenciaEstado de manera incremental.
           For iHor = 2 To ciDuracionMes(iMes)
           
             MatrizTransiciones(iAnos, iMes, PertenenciaEstado(iHor - 1), PertenenciaEstado(iHor)) = _
                    MatrizTransiciones(iAnos, iMes, PertenenciaEstado(iHor - 1), PertenenciaEstado(iHor)) + 1
             MatrizTransiciones_POR(iAnos, iMes, PertenenciaEstado_POR(iHor - 1), PertenenciaEstado_POR(iHor)) = _
                    MatrizTransiciones_POR(iAnos, iMes, PertenenciaEstado_POR(iHor - 1), PertenenciaEstado_POR(iHor)) + 1
           
           Next iHor
           
          ' Dim xxxx As Double
          ' xxxx = 0
          '
          ' For iHor = 1 To clNumeroEstadosPorPeriodo
          '      For iEst = 1 To clNumeroEstadosPorPeriodo
          '          xxxx = xxxx + MatrizTransiciones_POR(iHor, iEst)
          '      Next iEst
          ' Next iHor
          
           
           '---- FIN v3.2 -------------
           
      Next iMes
      
      '2.) -- v1.6 FIN Cálculo de los estados por periodos a partir de las series horarias --
      
    Next iAnos
    
    '----------------------------------- Inicio v3.2 ------------------------------------
    'Escribir matriz de transiciones para cada escenario en un fichero txt aparte en una nueva carpeta
    'con el número del escenario.
    
    'En el primer escenario comprobamos si la nueva carpeta existe. Si sí, la borramos,
    'y si no la volvemos a crear.
    If iEscen = 1 Then
        'Si ya existe la carpeta, borra los antiguos ficheros
        If Dir(ThisWorkbook.Path & "\MatrizTransiciones\", vbDirectory) <> "" Then
            Open ThisWorkbook.Path & "\MatrizTransiciones\tmp.dat" For Output As #1 'v3.7: para evitar errores cuando la carpeta está creada pero vacía
            Close #1                                                                '      se cierra luego de crearlo
            Kill ThisWorkbook.Path & "\MatrizTransiciones\*.*"
        'Si no existe, entonces creamos la carpeta
        Else
            MkDir ThisWorkbook.Path & "\MatrizTransiciones\"
        End If
    End If
        
    'Se escriben las matrices de transiciones de cada escenario
    'Asignamos el nombre del archivo
    sParametrosMatrizTransicion = ThisWorkbook.Path & "\MatrizTransiciones\TM" & CStr(iEscen) & ".dat"
    'Eliminamos el archivo si existiera
    If Dir(sParametrosMatrizTransicion) <> "" Then
        Kill sParametrosMatrizTransicion
    End If
    
    'Abrimos el archivo
    FicheroID = FreeFile
    Open sParametrosMatrizTransicion For Output As #FicheroID
    'Escribimos el archivo: Se escribe la matriz de transición en el formato adecuado para GAMS
    
    Print #FicheroID, "*MAT_TRANS(y,t,l,ll) Matriz de transiciones entre estados [p.u.]"
    
    'OJO: de momento asumimos que la matriz de transiciones es igual para España y Portugal para
    '     simplificar la cantidad de datos. Cuando se quiera cambiar eso, se puede descomentar
    '     lo de abajo, donde se escriben los datos por separado.
    
    'Se escribe la matriz de transiciones para España/Portugal
    For iAnos = 1 To ciNumeroAnos
        sOutputAno = CStr(ciAnoInicio + iAnos - 1)
        For iMes = 1 To ciNumeroMeses
            sOutputMes = "Per" & CStr(iMes)
            For iEst = 1 To clNumeroEstadosPorPeriodo
                sOutputEst = "E" & CStr(iEst)
                For iEst2 = 1 To clNumeroEstadosPorPeriodo
                    sOutputEst2 = "E" & CStr(iEst2)
                    If MatrizTransiciones(iAnos, iMes, iEst, iEst2) > 0 Then
                        Print #FicheroID, "MAT_TRANS('"; sOutputAno; "','"; sOutputMes; "','"; _
                            sOutputEst; "','"; sOutputEst2; "')="; Spc(1); MatrizTransiciones(iAnos, iMes, iEst, iEst2); ";"
                    End If
                Next iEst2
            Next iEst
        Next iMes
    Next iAnos
                
    ''' 'Se escribe la matriz de transiciones para España
    ''' For iAnos = 1 To ciNumeroAnos
    '''     sOutputAno = CStr(ciAnoInicio + iAnos - 1)
    '''     For iMes = 1 To ciNumeroMeses
    '''         sOutputMes = "Per" & CStr(iMes)
    '''         For iEst = 1 To clNumeroEstadosPorPeriodo
    '''             sOutputEst = "E" & CStr(iEst)
    '''             For iEst2 = 1 To clNumeroEstadosPorPeriodo
    '''                 sOutputEst2 = "E" & CStr(iEst2)
    '''                 If MatrizTransiciones(iAnos, iMes, iEst, iEst2) > 0 Then
    '''                     Print #FicheroID, "MAT_TRANS('Esp','"; sOutputAno; "','"; sOutputMes; "','"; _
    '''                         sOutputEst; "','"; sOutputEst2; "')="; Spc(1); MatrizTransiciones(iAnos, iMes, iEst, iEst2); ";"
    '''                 End If
    '''             Next iEst2
    '''         Next iEst
    '''     Next iMes
    ''' Next iAnos
    ''' 
    ''' 'Se escribe la matriz de transiciones para Portugal
    ''' For iAnos = 1 To ciNumeroAnos
    '''     sOutputAno = CStr(ciAnoInicio + iAnos - 1)
    '''     For iMes = 1 To ciNumeroMeses
    '''         sOutputMes = "Per" & CStr(iMes)
    '''         For iEst = 1 To clNumeroEstadosPorPeriodo
    '''             sOutputEst = "E" & CStr(iEst)
    '''             For iEst2 = 1 To clNumeroEstadosPorPeriodo
    '''                 sOutputEst2 = "E" & CStr(iEst2)
    '''                 If MatrizTransiciones_POR(iAnos, iMes, iEst, iEst2) > 0 Then
    '''                     Print #FicheroID, "MAT_TRANS('Por','"; sOutputAno; "','"; sOutputMes; "','"; _
    '''                         sOutputEst; "','"; sOutputEst2; "')="; Spc(1); MatrizTransiciones_POR(iAnos, iMes, iEst, iEst2); ";"
    '''                 End If
    '''             Next iEst2
    '''         Next iEst
    '''     Next iMes
    ''' Next iAnos
    
    'Cerramos el archivo
    Close #FicheroID
    '----------------------------------- FIN v3.2 ------------------------------------
    
    '----------------------------------- v3.5 ------------------------------------
    'v3.5: en esta versión se incluye la escritura de la matriz de transición TM0, que es la media de las demás matrices
    
    'Se calcula la media de las matrices de transiciones para España
    For iAnos = 1 To ciNumeroAnos
        For iMes = 1 To ciNumeroMeses
            For iEst = 1 To clNumeroEstadosPorPeriodo
                For iEst2 = 1 To clNumeroEstadosPorPeriodo
                    MatrizTransiciones_Media(iAnos, iMes, iEst, iEst2) = MatrizTransiciones_Media(iAnos, iMes, iEst, iEst2) + _
                                                                            MatrizTransiciones(iAnos, iMes, iEst, iEst2) / clNumeroEscenarios
                Next iEst2
            Next iEst
        Next iMes
    Next iAnos
    
    
    'En el último escenario calculamos la media de las matrices de transiciones y escribimos este fichero
    If iEscen = clNumeroEscenarios Then
       
        'Se escriben las matrices de transiciones de cada escenario
        'Asignamos el nombre del archivo
        sParametrosMatrizTransicion = ThisWorkbook.Path & "\MatrizTransiciones\TM0.dat"
        'Eliminamos el archivo si existiera
        If Dir(sParametrosMatrizTransicion) <> "" Then
            Kill sParametrosMatrizTransicion
        End If
        
        'Abrimos el archivo
        FicheroID = FreeFile
        Open sParametrosMatrizTransicion For Output As #FicheroID
        'Escribimos el archivo: Se escribe la matriz de transición en el formato adecuado para GAMS
        
        Print #FicheroID, "*MAT_TRANS(y,t,l,ll) Matriz de transiciones entre estados [p.u.]"
        
        'OJO: de momento asumimos que la matriz de transiciones es igual para España y Portugal para
        '     simplificar la cantidad de datos. Cuando se quiera cambiar eso, se puede descomentar
        '     lo de abajo, donde se escriben los datos por separado.
        
        'Se escribe la media de las matrices de transiciones para España/Portugal
        For iAnos = 1 To ciNumeroAnos
            sOutputAno = CStr(ciAnoInicio + iAnos - 1)
            For iMes = 1 To ciNumeroMeses
                sOutputMes = "Per" & CStr(iMes)
                For iEst = 1 To clNumeroEstadosPorPeriodo
                    sOutputEst = "E" & CStr(iEst)
                    For iEst2 = 1 To clNumeroEstadosPorPeriodo
                        sOutputEst2 = "E" & CStr(iEst2)
                        If MatrizTransiciones_Media(iAnos, iMes, iEst, iEst2) > 0 Then
                            Print #FicheroID, "MAT_TRANS('"; sOutputAno; "','"; sOutputMes; "','"; _
                                sOutputEst; "','"; sOutputEst2; "')="; Spc(1); MatrizTransiciones_Media(iAnos, iMes, iEst, iEst2); ";"
                        End If
                    Next iEst2
                Next iEst
            Next iMes
        Next iAnos
        
        'Cerramos el archivo
        Close #FicheroID
    
    End If
    '----------------------------------- FIN v3.5 ------------------------------------
    
    
    '3.) --- Escribir Resultados Estados y Duraciones --------------------------
    'v1.7: En esta versión se ha incluido la escritura de datos dentro del bucle del
    'cálculo para no tener ninguna variable global que dependa del escenario, y a la vez
    'de los estados porque causa problemas de la memoria.
    
    Dim iPrimeraFil As Long
    Dim iPrimeraCol As Long
    Dim iPrimeraColEsc As Long 'v2.2
    Dim sEscenario As String
    Dim Path As String
    Dim clNumeroEstadosPorAno As Long 'Numero de periodos que caben en un año
    Dim MaxNumEscFormato As Long 'Número máximo de escenarios para el que puede escribir el formato
    
    MaxNumEscFormato = clNumeroEscenarios
    If clNumeroEscenarios > 100 Then
      MaxNumEscFormato = 100
    End If
           
    'Cambio en v2.2
    ''iPrimeraFil = 6
    ''iPrimeraCol = 3
    iPrimeraFil = 6
    iPrimeraCol = 3 + ciAnoInicio - ciAnoInicioTablas
    iPrimeraColEsc = 3

    Application.ScreenUpdating = False
      
    Path = ThisWorkbook.Worksheets("MENU").TBArchivoSalidas.Text
      
    If iEscen = 1 Then
        'opening workbook
        Workbooks.Open Filename:=Path
        clNumeroEstadosPorAno = clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo
    End If
      
    Sheets("DEM_ESP").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
      
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer

    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdEstadosDEMANDA(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno
    
    'Demanda Portugal
    Sheets("DEM_POR").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
    
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer

    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdEstadosDEMANDA_POR(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno
      
    'Eólica España
    Sheets("EOL_ESP").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
    
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer

    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdEstadosEOLICA(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno
    
    
    'Eólica Portugal
    Sheets("EOL_POR").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
    
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer

    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdEstadosEOLICA_POR(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno

    'Solar España
    Sheets("SOL_ESP").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
    
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer
    
    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdEstadosSOLAR(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno

    'Solar Portugal
    Sheets("SOL_POR").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
    
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer
    
    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdEstadosSOLAR_POR(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno
    
    'Duraciones Estados España
    Sheets("DUR_ESP").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
    
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer
    

    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdDuracionEstados(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno
    
    
    'Duraciones Estados Portugal
    Sheets("DUR_POR").Select
    Call FormatoCeldasDatosTabla(iPrimeraFil, iPrimeraColEsc, iPrimeraFil + (MaxNumEscFormato * clNumeroPeriodosPorAno * clNumeroEstadosPorPeriodo) - 1, iPrimeraColEsc + ciNumeroAnos - 1)
    Call FormatoElementosTabla(iPrimeraFil, iPrimeraColEsc - 1)
    
    'Solamente se escriben los labels de las columnas y las filas una vez
    If iEscen = 1 Then
        For iAno = 1 To ciNumeroAnos
          Cells(iPrimeraFil - 1, iPrimeraCol + iAno - 1).Value = ciAnoInicio + iAno - 1
        Next iAno
    End If
    
    For iPer = 1 To clNumeroPeriodosPorAno
      For iEst = 1 To clNumeroEstadosPorPeriodo
        sEscenario = "S" + CStr(iEscen) + "." + csNombrePeriodos(iPer) + "." + "E" + CStr(iEst)
        Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraColEsc - 1).Value = sEscenario
      Next iEst
    Next iPer
    

    For iAno = 1 To ciNumeroAnos
      For iPer = 1 To clNumeroPeriodosPorAno
        For iEst = 1 To clNumeroEstadosPorPeriodo
          Cells(iPrimeraFil + (clNumeroEstadosPorAno * (iEscen - 1) + (clNumeroPeriodosPorAno * (iPer - 1)) + iEst) - 1, iPrimeraCol + iAno - 1).Value = _
                    cdDuracionEstados_POR(iAno, iPer, iEst)
        Next iEst
      Next iPer
    Next iAno
    
    
    Application.ScreenUpdating = True
    
    '3.) --- FIN - Escribir Resultados Estados y Duraciones -------------------------
    
  Next iEscen
     
End Sub

Public Sub ObtenerMonotonasQuickSort(VectorAOrdenar() As Double, LimiteInferior As Integer, LimiteSuperior As Double, Indice() As Double)



  ' Algortimo para ordenar vectores: QuickSort
  ' 1. Se elige como valor pivote el del medio
  ' 2. Se empieza por el primer valor hasta encontrar el primer valor no ordenado
  ' 3. Lo mismo desde el final del vector
  ' 4. Se intercambian los valores desordenados
  ' 5. Se repite hasta el medio del vector
  ' 6. Se aplica recursivamente esta función en la mitad inferior y superior
  ' v1.2: se ha añadido que además se calculan los íncides iniciales cronológicos de las horas ordenadas

  Dim ValorPivote As Double
  Dim ValorTemp As Double
  Dim IndiceTemp As Double
  Dim LimiteInferiorTemp As Integer
  Dim LimiteSuperiorTemp As Double

  LimiteInferiorTemp = LimiteInferior
  LimiteSuperiorTemp = LimiteSuperior

  ValorPivote = VectorAOrdenar((LimiteInferior + LimiteSuperior) \ 2)

  While (LimiteInferiorTemp < LimiteSuperiorTemp)

    ' Comparacion de valores
    While (VectorAOrdenar(LimiteInferiorTemp) > ValorPivote And LimiteInferiorTemp < LimiteSuperior)
      LimiteInferiorTemp = LimiteInferiorTemp + 1
    Wend

    While (ValorPivote > VectorAOrdenar(LimiteSuperiorTemp) And LimiteSuperiorTemp > LimiteInferior)
      LimiteSuperiorTemp = LimiteSuperiorTemp - 1
    Wend
    
    If LimiteInferiorTemp < LimiteSuperiorTemp Then
      ValorTemp = VectorAOrdenar(LimiteInferiorTemp)
      VectorAOrdenar(LimiteInferiorTemp) = VectorAOrdenar(LimiteSuperiorTemp)
      VectorAOrdenar(LimiteSuperiorTemp) = ValorTemp
      ' v1.2: cambiar el índice de estos valores
      IndiceTemp = Indice(LimiteInferiorTemp)
      Indice(LimiteInferiorTemp) = Indice(LimiteSuperiorTemp)
      Indice(LimiteSuperiorTemp) = IndiceTemp
    End If
    If LimiteInferiorTemp <= LimiteSuperiorTemp Then
      LimiteInferiorTemp = LimiteInferiorTemp + 1
      LimiteSuperiorTemp = LimiteSuperiorTemp - 1
    End If

  Wend

  'Recursión para cada lado del vector
  If (LimiteInferior < LimiteSuperiorTemp) Then
    Call ObtenerMonotonasQuickSort(VectorAOrdenar, LimiteInferior, LimiteSuperiorTemp, Indice)
  End If
  If (LimiteInferiorTemp < LimiteSuperior) Then
    Call ObtenerMonotonasQuickSort(VectorAOrdenar, LimiteInferiorTemp, LimiteSuperior, Indice)
  End If



End Sub
