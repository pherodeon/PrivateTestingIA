Attribute VB_Name = "Constantes"
Option Explicit

Public ciNumeroSeries As Integer 'El número de series para las que hay que generar escenarios
Public clNumeroEscenarios As Long 'El número de escenarios que hay que generar para cada serie
Public ciNumeroParametros As Integer 'El número de parámetros aleatorios totales de todas las series (menos las series horarias)
Public ciNumeroParametrosHorarios As Integer 'El número de parámetros aleatorios que se necesita para series horarias v1.0
Public ciNumeroBloquesHidr As Integer 'El número de bloques para la hidráulica v0.8
Public ciAnoInicio As Integer 'El año inicio del horizonte temporal
Public ciAnoInicioTablas As Integer 'El año inicio de las tablas v2.2
Public ciAnoFinTablas As Integer 'El año fin de las tablas v2.2
Public ciAnoFin As Integer 'El año final del horizonte temporal
Public ciNumeroAnos As Integer 'El número de años en el horizonte temporal
Public ciNumeroMeses As Integer 'El número de meses por año
Public cdEpsilon As Double 'Constante que simula el valor cero
Public ciAPI2 As Integer 'Constante de la serie API2
Public ciAPI4 As Integer 'Constante de la serie API4
Public ciCAPESIZE As Integer 'Constante de la serie CAPESIZE
Public ciNBP As Integer 'Constante de la serie NBP
Public ciEURUSD As Integer 'Constante de la serie del cambio Euro Dólar
Public ciEUA As Integer 'Constante de la serie EUA, emisiones de CO2
Public ciDEMANDA As Integer 'Constante de la serie DEMANDA v0.6
Public ciHIDR As Integer 'Constante de la serie HIDR v0.7
Public ciHIDR_POR As Integer 'Constante de la serie HIDR_POR para Portugal v0.8
Public cdNumeroVersion As Double 'Constante la versión del código
Public cbUsarCorrecionForward As Boolean 'Constante que indica si se usa la correción de (Forward -Esperanza)
Public cbVariablesAntiteticas As Boolean 'Constante que indica si se usan variables antitéticas v3.8
'v1.2
Public clNumeroPeriodosPorAno As Long 'Número de Periodos por año (normalmente meses)
Public clNumeroEstadosPorPeriodo As Long 'Número de Estados por periodo
Public cbDuracionEstadosFija As Boolean 'Constante que indica si se usa (1) si se usan 12 periodos (meses) y 12 estados con duración fija por mes
'v3.0c: Nuevas constantes que se usan para poder mantener algunos valores de series fijos
Public ciEOLICA As Integer 'Constante para las series de la eólica
Public ciSOLAR As Integer 'Constante para las series de la solar
Public ciNumeroSeriesAleatoriedad As Integer 'El número de series que se pueden mantener fijo


'Parámetros de los modelos Schwartz-Smith, reversión a la media, etc.
Public cdKappa() As Double
Public cdLambdaX() As Double
Public cdSigma() As Double
Public cdSigmaX() As Double
Public cdSigmaPsi() As Double
Public cdMu() As Double
Public cdMuPsi() As Double
Public cdMuAstPsi() As Double
Public cdRhoXPsi() As Double
Public cddt() As Double
Public cddtT() As Double
Public cdXInicial() As Double
Public cdPsiInicial() As Double
Public cdSInicial() As Double
Public cdGamma() As Double

'Datos que se usan para crear los escenarios luego
Public cdForward() As Double 'Precios forward de cada serie y cada año
Public cdCholesky() As Double 'Matriz de Cholesky (que caracteriza la covarianza entre parámetros) de todos los parámetros
Public cdEsperanzaSeries() As Double 'Esperanza teórica de las series (no existe para serie EUA)

'Resultados de las series
Public s_SerieAPI2() As Double
Public s_SerieAPI4() As Double
Public s_SerieCAPESIZE() As Double
Public s_SerieNBP() As Double
Public s_SerieEURUSD() As Double
Public s_SerieEUA() As Double
Public s_SerieDEMANDA() As Double 'v0.6
Public s_SerieHIDR() As Double 'v0.7
Public s_SerieHIDR_POR() As Double 'v0.8 la hidráulica de Portugal se genera de manera independiente
'v1.9: Como a partir de esta versión se requieren valores mensuales de la hidráulica, se añade
'      una nueva variable aquí que representa la serie por periodo (mensual).
Public s_SerieMesHIDR() As Double
Public s_SerieMesHIDR_POR() As Double

'v1.0: Resultados de las series horarias
Public s_SerieHorDEMANDA() As Double
Public s_SerieHorEOLICA() As Double
Public s_SerieHorSOLAR() As Double
Public s_SerieHorDEMANDA_POR() As Double
Public s_SerieHorEOLICA_POR() As Double
Public s_SerieHorSOLAR_POR() As Double

'v2.1: Resultados de demanda punta
Public s_SeriePUN_ESP() As Double   'Demanda punta en España
Public s_SeriePUN_POR() As Double   'Demanda punta en Portugal
Public s_SeriePUN_MIB() As Double   'Demanda punta en Mibel

'v0.8: Datos del producible en España y en Portugal
Public cdHidraulicaValores() As Double
Public cdHidraulicaProbabilidad() As Double
Public cdHidraulicaValores_POR() As Double 'Valores para Portugal
Public cdHidraulicaProbabilidad_POR() As Double

'v1.8: Calcular output producible anual medio
Public o_dProducibleMedio As Double
Public o_dProducibleMedio_POR As Double

'v1.0: Datos adicionales para obtener series horarios
'Datos generales
Public ciNumeroHorasAno As Integer 'Constante que representa el número de horas del año
Public ciNumeroEscDemanda As Integer 'Constante del número de escenarios de Demanda que se consideran
Public ciNumeroEscEolica As Integer 'Constante del número de escenarios de Eólica que se consideran v1.1
Public ciNumeroEscSolar As Integer 'Constante del número de escenarios de Solar que se consideran v1.1
Public ciNumeroEscHidr As Integer 'Constante del número de escenarios de Hidráulica que se consideran v1.9

'Datos de escenarios horarios
Public cdDemandaValores() As Double 'Valores horarios de los escenarios de la demanda
Public cdDemandaValores_POR() As Double 'Valores horarios de los escenarios de la demanda
Public cdEolicaValores() As Double 'Valores horarios de los escenarios de la eólica
Public cdEolicaValores_POR() As Double 'Valores horarios de los escenarios de la eólica
Public cdSolarValores() As Double 'Valores horarios de los escenarios de la solar v1.1
Public cdSolarValores_POR() As Double 'Valores horarios de los escenarios de la solar v1.1
Public cdHidrValores() As Double 'Valores horarios de los escenarios de la hidráulica v1.9
Public cdHidrValores_POR() As Double 'Valores horarios de los escenarios de la hidráulica v1.9

'v3.0c: comentado porque ya es obsoleto
''''Datos mensuales Demanda
'''Public cdMuMensualDemanda() As Double 'Crecimiento (en%) medio anual de demanda mensual
'''Public cdMuMensualDemanda_POR() As Double 'Crecimiento (en%) medio anual de demanda mensual
'''Public cdSigmaMensualDemanda() As Double 'Desviación anual de demanda mensual
'''Public cdSigmaMensualDemanda_POR() As Double 'Desviación anual de demanda mensual
'''Public cdSInicialMensualDemanda() As Double 'Valor en año inicio tablas de la demanda mensual
'''Public cdSInicialMensualDemanda_POR() As Double 'Valor en año inicio tablas de la demanda mensual
'''
''''Datos mensuales Eólica v1.1
'''Public cdMuMensualEolica() As Double 'Crecimiento (en%) medio anual de Eolica mensual
'''Public cdMuMensualEolica_POR() As Double 'Crecimiento (en%) medio anual de Eolica mensual
'''Public cdSigmaMensualEolica() As Double 'Desviación anual de Eolica mensual
'''Public cdSigmaMensualEolica_POR() As Double 'Desviación anual de Eolica mensual
''''Datos mensuales Solar v1.1
'''Public cdMuMensualSolar() As Double 'Crecimiento (en%) medio anual de Solar mensual
'''Public cdMuMensualSolar_POR() As Double 'Crecimiento (en%) medio anual de Solar mensual
'''Public cdSigmaMensualSolar() As Double 'Desviación anual de Solar mensual
'''Public cdSigmaMensualSolar_POR() As Double 'Desviación anual de Solar mensual

'v3.0b: Datos por año y mes de Demanda, Eólica, y Solar: la media (Mu) y la desviación (Sigma)
Public acdMuMensualEolica() As Double 'Producción media anual de Eolica mensual
Public acdMuMensualEolica_POR() As Double 'Producción media anual de Eolica mensual
Public acdSigmaMensualEolica() As Double 'Desviación anual de Eolica mensual
Public acdSigmaMensualEolica_POR() As Double 'Desviación anual de Eolica mensual
Public acdMuMensualSolar() As Double 'Producción media anual de Solar mensual
Public acdMuMensualSolar_POR() As Double 'Producción media anual de Solar mensual
Public acdSigmaMensualSolar() As Double 'Desviación anual de Solar mensual
Public acdSigmaMensualSolar_POR() As Double 'Desviación anual de Solar mensual
Public acdMuMensualDemanda() As Double 'Producción media anual de Demanda mensual
Public acdMuMensualDemanda_POR() As Double 'Producción media anual de Demanda mensual
Public acdSigmaMensualDemanda() As Double 'Desviación anual de Demanda mensual
Public acdSigmaMensualDemanda_POR() As Double 'Desviación anual de Demanda mensual

'--------------------v3.6 -------------------------------
Public acdEsperanzaMensualEolica() As Double 'Esperanza de la Producción Eolica mensual
Public acdEsperanzaMensualEolica_POR() As Double 'Esperanza de la Producción Eolica mensual
Public acdDesvStdMensualEolica() As Double 'Desviación estándar de la Producción Eolica mensual
Public acdDesvStdMensualEolica_POR() As Double 'Desviación estándar de la Producción Eolica mensual

Public acdEsperanzaMensualSolar() As Double 'Esperanza de la Producción Eolica mensual
Public acdEsperanzaMensualSolar_POR() As Double 'Esperanza de la Producción Eolica mensual
Public acdDesvStdMensualSolar() As Double 'Desviación estándar de la Producción Eolica mensual
Public acdDesvStdMensualSolar_POR() As Double 'Desviación estándar de la Producción Eolica mensual
'-------------- FIN v3.6  -------------------------------





Public ciDuracionMes() As Integer 'Duración de meses en horas
Public ciUltimaHoraMes() As Integer 'Número de la última hora de cada mes

Public cdEnergiaEscMes() As Double 'Demanda total por mes y escenario dentro de la colección
Public cdEnergiaEscMes_POR() As Double 'Demanda total por mes y escenario dentro de la colección
Public cdEolicaEscMes() As Double 'Eolica total por mes y escenario dentro de la colección v1.1
Public cdEolicaEscMes_POR() As Double 'Eolica total por mes y escenario dentro de la colección v1.1
Public cdSolarEscMes() As Double 'Eolica total por mes y escenario dentro de la colección v1.1
Public cdSolarEscMes_POR() As Double 'Eolica total por mes y escenario dentro de la colección v1.1
Public cdHidrEscMes() As Double 'Hidráulica total por mes y escenario dentro de la colección v1.9
Public cdHidrEscMes_POR() As Double 'Hidráulica en Portugal total por mes y escenario dentro de la colección v1.9

'Datos conversión
Public cdMWhATWh As Double 'Convierte MWh en TWh

'v1.2
'Datos estados:
Public cdDuracionEstados() As Double 'Duración de los estados por periodo en horas
Public cdDuracionEstados_POR() As Double 'Duración de los estados por periodo en horas

Public cdEstadosDEMANDA() As Double 'Valor [MW] de la demanda por estado
Public cdEstadosDEMANDA_POR() As Double 'Valor [MW] de la demanda en Portugal por estado
Public cdEstadosEOLICA() As Double 'Valor [MW] de la eólica por estado
Public cdEstadosEOLICA_POR() As Double 'Valor [MW] de la eólica en Portugal por estado
Public cdEstadosSOLAR() As Double 'Valor [MW] de la solar por estado
Public cdEstadosSOLAR_POR() As Double 'Valor [MW] de la solar en Portugal por estado

Public csNombrePeriodos() As String 'Nombre de los periodos

'v1.6
'Definición de los datos de capacidad renovable existente. Este dato NO se usa en
'la generación de series. Solamente se escribe en la hoja RES de las salidas para
'tener una referencia de la capacidad existente. Este dato se usa para estimar los
'datos de producción que sí se usan para generar series.
Public cdCapExistenteEolica As Double
Public cdCapExistenteEolica_POR As Double
Public cdCapExistenteSolar As Double
Public cdCapExistenteSolar_POR As Double

'v1.7: para calcular el tiempo de ejecución
Public StartTime As Double
Public EndTime As Double

'v3.0c:
Public cbSerieAleatoria() As Boolean 'Boolean que es 1 cuando la serie se genera de manera aleatoria (0 si se mantiene fijo).
Public cbPerfilAleatorio() As Boolean 'Boolean que es 1 cuando el perfil de la serie se genera de manera aleatoria (0 si se mantiene fijo).

Public Const cdMWhAMMBtu As Double = 0.29307107 'v3.7: para imprimir los resultados del NBP














