"""LCOE - related calculations

Performs economic assessment of a project
"""
# %% Libraries
from IPython.display import display
import logging
import numpy as np
# pip install numpy-financial
import numpy_financial as npf
import pandas as pd
import time
log = logging.getLogger('ess4ce')

# %% Auxiliary functions
def get_finance_cols_by_type():
    financ_nom_cols = [
        'Nom_PV_CAPEX', 'Nom_WP_CAPEX', 'Nom_ESS_CAPEX', 'Nom_Other_costs', 'Nom_Guarantees',
        'Nom_PV_OPEX', 'Nom_WP_OPEX', 'Nom_ESS_OPEX', 'Nom_ESS_repl', 'Nom_Cash_Flow', 'Nom_revenues',
        'Nom_Outflow',
        ]
    financ_dis_cols = [
        'Dis_PV_CAPEX', 'Dis_WP_CAPEX', 'Dis_ESS_CAPEX', 'Dis_Other_costs', 'Dis_Guarantees',
        'Dis_PV_OPEX', 'Dis_WP_OPEX', 'Dis_ESS_OPEX', 'Dis_ESS_repl', 'Dis_Cash_Flow', 'Dis_revenues',
        'Dis_Outflow',
        ]
    financ_sum_cols = ['LCOE', 'LCOS', 'NPV', 'IRR']

    return financ_nom_cols, financ_dis_cols, financ_sum_cols

def syth_parameters():
    """Synthetic parameters for local execution and unit-test."""
    
    # Data dicts ###############################################################
    RES = dict()
    RES['Solar_installed'] = 0.33  # 20 MW
    RES['Wind_installed' ] = 0.66  # 50 MW

    Plant = dict()
    Plant['POI'] = 50

    ESS = dict()
    ESS['Calendar_life'] = 15

    Econ = dict()
    ess_h = 4
    Econ['CAPEX_PV'     ] = 0.55           # MEur./MW
    Econ['CAPEX_WP'     ] = 1              # MEur./MW
    Econ['CAPEX_ESS'    ] = 0.18 * ess_h   # MEur./MW
    Econ['BOS_PV'       ] = 0.05           # MEur./MW
    Econ['BOS_WP'       ] = 0.05           # MEur./MW
    Econ['Other_costs'  ] = RES['Solar_installed'] + RES['Wind_installed'] * 0.05  # MEur.

    Econ['Guarantees'   ] = 0.001          # MEur./año
    Econ['ESS_interp'   ] = 1              # Indica si se interpola o no el coste de capital del almacenamiento. {0, 1}
    Econ['Repl_ESS'     ] = 0.18 * ess_h   # Coste de capital del reemplazo del almacenamiento (MEur./MW).
    Econ['Fixed_PV'     ] = 24.7e-3        # Coste de O&M fijo de la instalación eólica (MEur./MW/año).
    Econ['Fixed_WP'     ] = 12e-3          # Coste de O&M fijo de la instalación solar  (MEur./MW/año).
    Econ['Variable_PV'  ] = 0.002e-3       # Coste de O&M variable de la inst. solar  (MEur./MWh).
    Econ['Variable_WP'  ] = 0.002e-3       # Coste de O&M variable de la inst. eólica (MEur./MWh).
    Econ['OPEX_ESS'     ] = 0.002e-3       # Coste de O&M del almacenamiento (MEur./MW/año).
    Econ['Interest_rate'] = 3
    Econ['Discount_rate'] = 3
    Econ['Escalation'   ] = 3

    # Model dicts ##############################################################
    Data = dict()
    Data['ess_investment_years'] = [15]  # , 30
    Data['Rated_power' ] = 0.001  # Plant['POI'] * 0.5 # La batería muy pequeña para que no entre en LCOE, etc.
    Data['Rated_energy'] = 4 * Data['Rated_power' ]

    Simu = dict()
    Simu['Project_duration'] = 35

    # Liqu in format [years by concept]
    Liqu = dict()
    for y in range(1, Simu['Project_duration']+1):
        PV_prod = RES['Solar_installed'] * 2100  # power x heq. = energy
        WP_prod = RES['Wind_installed' ] * 3500  # power x heq. = energy
        ESS_thr = Data['Rated_power'   ] *  400  # power x heq. = energy
        Total_revenue = ((50 * PV_prod * 0.7) + (50 * WP_prod * 0.9)) * 1e-6  # * (Econ['Escalation'   ]**y)  # 50 avg pool price (0.7, 0.9):(PV, WP) captured price
        Liqu[y] = dict(
            PV_prod=PV_prod,  # MWh
            WP_prod=WP_prod,  # MWh
            ESS_thr=ESS_thr,  # MWh
            Total_revenue=Total_revenue,  # MEur.
        )
    # Liqu in format [concept by years] (In case format of Liqu is modified):
    # Liqu['PV_prod'      ] = [RES['Solar_installed'] * 2000] * Simu['Project_duration']  # MWh
    # Liqu['WP_prod'      ] = [RES['Wind_installed' ] * 3000] * Simu['Project_duration']  # MWh
    # Liqu['ESS_thr'      ] = [Data['Rated_energy'  ] * 1000] * Simu['Project_duration']  # MWh
    # Liqu['Total_revenue'] = [((50 * Liqu[y]['PV_prod'  ] * 0.9) + (50 * Liqu[y]['WP_prod'  ] * 0.7) ) * 1e-6 for y in range(Simu['Project_duration'])]   # MEur.

    return RES, Plant, ESS, Data, Econ, Simu, Liqu

# %% Main
def finance(RES, Plant, ESS, Data, Econ, Simu, Liqu):
    """Calculation of financial results at the end of the simulation."""
    init_time = time.time()
    Financ = dict()

    # Init
    i = 0.01 * Econ['Interest_rate']
    e = 0.01 * Econ['Escalation']
    d = 0.01 * Econ['Discount_rate']
    Y = Simu['Project_duration']
    PV_inst = RES['Solar_installed']
    WP_inst = RES['Wind_installed']
    ESS_inst = Data['Rated_power']
    # POI_inst = Plant['POI']

    CRF = (i * (1 + i) ** Y) / ((1 + i) ** Y - 1)
    T = Y
    # Si T = ESS['Calendar_life']  # Habría que usar algo así: x[i] - x[i-1]
    CRFx = {x: (i * (1 + i) ** (T - x + 1)) / ((1 + i) ** (T - x + 1)) for x in Data['ess_investment_years']}
    # del T

    # Init vectors as lists of zeros
    financ_nom_cols, financ_dis_cols, _ = get_finance_cols_by_type()
    for col in financ_nom_cols + financ_dis_cols:
        Financ[col] = [0] * (Y + 1)

    # Calculos financieros preliminares ----------------------------------------
    # Nominal values
    Financ['Nom_PV_CAPEX'   ][0] = (Econ['CAPEX_PV'] + Econ['BOS_PV']) * PV_inst
    Financ['Nom_WP_CAPEX'   ][0] = (Econ['CAPEX_WP'] + Econ['BOS_WP']) * WP_inst
    Financ['Nom_ESS_CAPEX'  ][0] =  Econ['CAPEX_ESS'] * Data['Rated_power']
    Financ['Nom_Other_costs'][0] =  Econ['Other_costs']
    for y in range(1, Y + 1):
        Financ['Nom_Guarantees' ][y] = (1 + e)**(y - 1) * CRF * Econ['Guarantees' ]  # TODO. why CRF is here?
        Financ['Nom_PV_OPEX'    ][y] = (1 + e)**(y - 1) *      (Econ['Variable_PV'] * Liqu[y]['PV_prod'] + Econ['Fixed_PV'] * PV_inst)
        Financ['Nom_WP_OPEX'    ][y] = (1 + e)**(y - 1) *      (Econ['Variable_WP'] * Liqu[y]['WP_prod'] + Econ['Fixed_WP'] * WP_inst)
        Financ['Nom_ESS_OPEX'   ][y] = (1 + e)**(y - 1) *       Econ['OPEX_ESS'   ] * Data['Rated_power']
        if y in Data['ess_investment_years']:
            Financ['Nom_ESS_repl'   ][y] = CRFx[y] * (Econ['Repl_ESS'] * Data['Rated_power']) * (1 + d)**(-y)  # TODO: Econ['Repl_ESS'] * Econ['CAPEX_ESS']???
        Financ['Nom_revenues'   ][y] = Liqu[y]['Total_revenue']
    
    for y in range(Y + 1):
        Financ['Nom_Outflow'    ][y] = (Financ['Nom_PV_CAPEX'   ][y] +  # Eq. (103)
                                        Financ['Nom_WP_CAPEX'   ][y] +
                                        Financ['Nom_ESS_CAPEX'  ][y] +
                                        Financ['Nom_Other_costs'][y] +
                                        Financ['Nom_Guarantees' ][y] +
                                        Financ['Nom_PV_OPEX'    ][y] +
                                        Financ['Nom_WP_OPEX'    ][y] +
                                        Financ['Nom_ESS_OPEX'   ][y] +
                                        Financ['Nom_ESS_repl'   ][y] )   # Not specified in documentation
    
    # Discounted values ------------------------------------------------------------------------------------------------
    for y in range(Y + 1):
        Financ['Dis_PV_CAPEX'   ][y] = Financ['Nom_PV_CAPEX'   ][0] * (1 + d)**(-y) * CRF
        Financ['Dis_WP_CAPEX'   ][y] = Financ['Nom_WP_CAPEX'   ][0] * (1 + d)**(-y) * CRF
        Financ['Dis_ESS_CAPEX'  ][y] = Financ['Nom_ESS_CAPEX'  ][0] * (1 + d)**(-y) * CRF
        Financ['Dis_Other_costs'][y] = Financ['Dis_Other_costs'][0] * (1 + d)**(-y) * CRF  # TODO: No debería ser Nom_Other_costs ?
    for y in range(1, Y + 1):
        Financ['Dis_Guarantees' ][y] = Financ['Nom_Guarantees' ][y] * (1 + d)**(-y)
        Financ['Dis_PV_OPEX'    ][y] = Financ['Nom_PV_OPEX'    ][y] * (1 + d)**(-y)
        Financ['Dis_WP_OPEX'    ][y] = Financ['Nom_WP_OPEX'    ][y] * (1 + d)**(-y)
        Financ['Dis_ESS_OPEX'   ][y] = Financ['Nom_ESS_OPEX'   ][y] * (1 + d)**(-y)
        if y in Data['ess_investment_years']:
            Financ['Dis_ESS_repl'][y] = Econ['Repl_ESS'] * ESS_inst  # Doc IK.
            # Financ['Dis_ESS_repl'][y] = Financ['Dis_ESS_repl'][y] * (1 + d)**(-y) * CRF  # TODO: creo que debería ser este...
        Financ['Dis_revenues'   ][y] =  Financ['Nom_revenues'   ][y] * (1 + d)**(-y)  # Eq. (99)
    for y in range(Y + 1):
        Financ['Dis_Outflow'    ][y] = (Financ['Dis_PV_CAPEX'   ][y] +  # Eq. (98)
                                        Financ['Dis_WP_CAPEX'   ][y] +
                                        Financ['Dis_ESS_CAPEX'  ][y] +
                                        Financ['Dis_Other_costs'][y] +
                                        Financ['Dis_Guarantees' ][y] +
                                        Financ['Dis_PV_OPEX'    ][y] +
                                        Financ['Dis_WP_OPEX'    ][y] +
                                        Financ['Dis_ESS_OPEX'   ][y] +
                                        Financ['Dis_ESS_repl'   ][y] )  # Not specified in documentation
    for y in range(Y + 1):
        Financ['Dis_Cash_Flow'  ][y] = Financ['Dis_revenues'][y] - Financ['Dis_Outflow'][y]
        Financ['Nom_Cash_Flow'  ][y] = Financ['Nom_revenues'][y] - Financ['Nom_Outflow'][y]  # Not specified in documentation

    # LCOE
    # Financ['LCOE'] = 1e6 * (Financ['Dis_Outflow'][0] + sum(Financ['Dis_Outflow'][y]/((Liqu[y]['PV_prod'] + Liqu[y]['WP_prod']) * (1 + d)**(-y)) for y in range(1, Y + 1)))  # Doc. IK
    sum_energy = sum((Liqu[y]['PV_prod'] + Liqu[y]['WP_prod']) * (1 + d)**(-y) for y in range(1, Y + 1))
    Financ['LCOE'] = 1e6 * sum(Financ['Dis_Outflow']) / sum_energy if sum_energy > 0 else 0
    # LCOE = sum(t, (I(t), M(t), F(t))/(1+r)^t)/ sum(t, E(t)/(1+r)^t)

    # LCOS
    # Financ['LCOS'] = 1e6 * (sum(((Financ['Nom_ESS_CAPEX'][y] + Financ['Nom_ESS_OPEX'][y] + Financ['Nom_ESS_repl'][y]) / (Liqu[y]['ESS_thr'])) * (1 + d)**(-y) for y in range(1, Y + 1)))  # Doc. IK
    sum_ess_costs = sum((Financ['Nom_ESS_CAPEX'][y] + Financ['Nom_ESS_OPEX'][y] + Financ['Nom_ESS_repl'][y]) * (1 + d) ** (-y) for y in range(1, Y + 1))
    sum_ess_thr = sum(Liqu[y]['ESS_thr'] * (1 + d) ** (-y) for y in range(1, Y + 1))
    Financ['LCOS'] = 1e6 * sum_ess_costs / sum_ess_thr if sum_ess_thr > 0 else 0

    # NPV
    Financ['NPV'      ] = sum(Financ['Nom_Cash_Flow'][y] / ((1 + d)**y) for y in range(Y + 1))
    Financ['NPV_check'] = sum(Financ['Dis_Cash_Flow'])
    # TODO: 'NPV' y 'NPV_check' deberían ser iguales.
    #  No obstante, entran CRF y otros términos que los van a hacer distintos...

    # Eq. (108) TIR
    Financ['IRR'] = 100 * npf.irr(Financ['Nom_Cash_Flow'])

    log.info(financial_summary(Financ))
    log.debug('{:.3f}s. Finance module time'.format(time.time() - init_time))

    return Financ

def financial_summary(Financ):
    """"""
    s_out = (f'LCOE: {Financ["LCOE"]:.2f} Eur/MWh. ' +
             f'LCOS: {Financ["LCOS"]:.2f} Eur/MWh. ' +
             f'NPV_nom: {Financ["NPV"]:.2f} MEur ' +
             f'NPV_dis: {Financ["NPV_check"]:.2f} MEur. ' +  # IMP: remove NPV_dis?
             f'IRR: {Financ["IRR"]:.2f} %.')
    return s_out

def local_exec():
    """Independent execution of current module for quick testing and development."""
    prev_time = time.time()
    RES, Plant, ESS, Data, Econ, Simu, Liqu = syth_parameters()
    Financ = finance(RES, Plant, ESS, Data, Econ, Simu, Liqu)
    # print(Financ)
    print(financial_summary(Financ))
    
    financ_nom_cols, financ_dis_cols, financ_sum_cols = get_finance_cols_by_type()
    df_nominal = pd.DataFrame.from_dict({k: Financ[k] for k in financ_nom_cols})
    df_discoun = pd.DataFrame.from_dict({k: Financ[k] for k in financ_dis_cols})
    dt_finance = pd.DataFrame.from_dict({k: [Financ[k]] for k in financ_sum_cols}).T[0]
    
    display(df_nominal)
    display(df_discoun)
    display(dt_finance)
        
    # For debug
    # config = dict(output_dir='./', output_prefix='out', pd_out_params={'sep': ';', 'decimal': '.', 'encoding': 'cp1252', 'float_format': '%.6g'}, )
    # from src.io.write_results import write_financial_results
    # write_financial_results(config, Financ)

    print(f'Exec time {time.time() - prev_time:0.02f}.')
    print('local execution finished!!')

# %% Call to main
if __name__ == '__main__':
    # %%
    local_exec()

    # %% END
