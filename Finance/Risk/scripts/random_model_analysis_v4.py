# %% [markdown]
# **Random process analysis**  
#  
# Energy and Commodity Management - Fundamentales y Competencia
# Endesa S.A.

# %% Libraries
import datetime as dt
from IPython.display import display
import logging
import matplotlib.pyplot as plt
import numpy as np
import os
import pandas as pd
import seaborn as sns
import statsmodels.api as sm
import sys
import time

PY_DIR = os.path.dirname(os.path.realpath(__file__))

# Visual options ---------------------------------------------------------------

# region <Init - Log>
logging.basicConfig(stream=sys.stdout, format='[%(asctime)s] %(levelname)s: %(message)s', datefmt='%Y-%m-%dT%H:%M:%S', level=logging.INFO)
log = logging.getLogger()
# endregion

# region <Pandas>
pd.set_option('display.max_rows', 250)
pd.set_option('display.max_columns', 100)
pd.set_option('display.width', 1000)
# pd.set_option('display.float_format', lambda x: '%.2f' % x)
# pd.set_option('precision', 3)
# endregion

# region <Matplotlib>
# fig_params = dict(
#     figsize=(16,9)  # (9,6)  # 
# )
# mpl_font = {
#     'family' : 'DejaVu Sans',
#     'weight' : 'normal',  # 'bold
#     'size'   : 18}
# mpl.rc('font', **mpl_font)
# plt.style.use('ggplot')  # default fivethirtyeight ggplot
# plt.rcParams.update({
#     'font.size': 18,
#     'figure.figsize': (16, 9),  # (12, 9), # 
#     })
# plt.rc('figure', figsize=(20.0, 10.0))
# mpl.rc('font', {
#     'family' : 'DejaVu Sans',
#     'weight' : 'normal',  # 'bold
#     'size'   : 18,
#     })
FONT_SIZE = 20
FIG_SIZE = (16, 6)
sns.set_theme()  # rc={'figure.figsize': (16, 9)}
# mpl.rcParams.update({
#     'figure.figsize': (16, 9),
#     'axes.labelsize': FONT_SIZE-2,
#     'legend.fontsize': FONT_SIZE, 
#     'axes.titlesize': FONT_SIZE+2, 
#     'xtick.labelsize': FONT_SIZE-2, 
#     'ytick.labelsize': FONT_SIZE-2, })
plt.rcParams.update({
    'figure.figsize': FIG_SIZE,
    'axes.labelsize': FONT_SIZE-2,
    'legend.fontsize': FONT_SIZE, 
    'axes.titlesize': FONT_SIZE+2, 
    'xtick.labelsize': FONT_SIZE-2, 
    'ytick.labelsize': FONT_SIZE-2, })
# endregion

print(f"Import libraries {plt.rcParams['figure.figsize']}")

# %% Config, flags and synthetic price reference series (forward)
np.random.seed(20170624)    

# Flags
B_SWEEP = False
B_PLT = False

# random numbers config
config = dict(
    sigma = 5,
    num_scn = 1000,  # 2000,  # 2000 500
    num_periods_long = 30*12, # number of periods to consider
    avg_price = 50,
    NUM_SERIES = 3,  # for multi-commodity brownian motion
    SERIES_TYPE = 'linear', # constant, linear, sin_wave, ## TODO: add exponential
    )

# region <Synthetic price matrix for random processes> # -----------------------
def get_df_between_years(ini_year, end_year):
    start_date = dt.datetime(ini_year, 1, 1)
    final_date = dt.datetime(end_year, 1, 1)
    num_hours = int((final_date - start_date).days)*24

    df = pd.DataFrame(range(0, num_hours))

    df['datetime'] = df.loc[:, 0].apply(lambda x: start_date + dt.timedelta(hours=x))
    df = df.drop(columns=[0])
    # df = add_time_cols_to_df(df, 'datetime')

    return df

# ref price by year (not compatible with current code)
# ref_price = np.ones((num_periods_long, 1))*avg_price
# s_ref_price = pd.DataFrame(ref_price)
# ax = plt.plot(s_ref_price)

df_ref_price = get_df_between_years(2020, 2030)
df_ref_price['price'] = config['avg_price'] # Para este estudio todas las horas iguales
df_ref_price.set_index('datetime', inplace=True)
s_ref_price = df_ref_price['price']
display(s_ref_price)

def get_long_term_df(config):
    num_periods_long = config['num_periods_long']
    num_scn = config['num_scn']
    avg_price = config['avg_price']
    SERIES_TYPE = config['SERIES_TYPE']
    
    m_prices_y_ref = np.ones((num_periods_long, num_scn)) * avg_price
    m_prices_y = m_prices_y_ref 
    li_years = range(0, num_periods_long)
    if SERIES_TYPE.lower() == 'linear':
        for year in li_years:
            m_prices_y[year,:] = m_prices_y_ref[year, :] + year / 10 #  - 20
    elif SERIES_TYPE.lower() == 'sin_wave':
        omg = 2*np.pi/5
        sin_x = 20 * np.sin(omg*np.array(li_years))
        # plt.plot(sin_x)
        m_prices_y = np.zeros((num_periods_long, num_scn))
        for year in li_years:
            m_prices_y[year,:] = m_prices_y_ref[year,:] + sin_x[year]
    df_prices_y = pd.DataFrame(m_prices_y)
    
    return df_prices_y

df_prices_y = get_long_term_df(config)
display(df_prices_y)

print(f"before first df.plot {plt.rcParams['figure.figsize']}")
if B_PLT:
    curr_ax = df_prices_y[list(range(0,10))].plot()
print(f"after first df.plot {plt.rcParams['figure.figsize']}")
if plt.rcParams['figure.figsize'] != FIG_SIZE:
    plt.rcParams.update({'figure.figsize': FIG_SIZE})
# endregion

# %% Plotting functions
def set_legend_outside(ax):
    box = ax.get_position()
    ax.set_position([box.x0, box.y0, box.width * 0.8, box.height])
    # Put a legend to the right of the current axis
    ax.legend(loc='center left', bbox_to_anchor=(1, 0.5))

def percentile(n):
    def percentile_(x):
        return np.percentile(x, n)

    percentile_.__name__ = 'percentile_%s' % n
    return percentile_

def get_df_summary(df, percentiles = [10, 50, 90], plot_ref=False):
    df_summary = pd.DataFrame()
    for prc in percentiles:
        df_summary.loc[:, f'p{prc}'] = df.quantile(prc / 100, axis=1)
        
    if plot_ref:
        df_summary = df.iloc[:,0].to_frame().join(df_summary)
        df_summary = df_summary.rename({0: 'ref.'}, axis=1)
        
    df_summary.loc[:, 'mean'] = df.mean(axis=1)
    
    return df_summary

def plot_results_summary(df, title, plot_ref=False, **kwargs):
    df_summary = get_df_summary(df, plot_ref=plot_ref)
    
    ax = plot_scenarios(df_summary, title, plot_ref, **kwargs)
    
    return df_summary, ax

def plot_results_summary_area(df, title, plot_ref=False, color='green', **kwargs):
    # percentiles = [10, 30, 50, 70, 90]
    # # df_summary = df_out[0]
    # df_summary = pd.DataFrame()
    # for prc in percentiles:
    #     df_summary.loc[:, f'p{prc}'] = df.quantile(prc / 100, axis=1)
    #     
    # if plot_ref:
    #     df_summary = df.iloc[:,0].to_frame().join(df_summary)
    #     df_summary = df_summary.rename({0: 'ref.'}, axis=1)
    # 
    # # display(df_summary)
    # df_summary.loc[:, 'mean'] = df.mean(axis=1)
    df_summary = get_df_summary(df, percentiles=[10, 30, 50, 70, 90], plot_ref=plot_ref)
    
    # ax = plt.subplot(111)
    # ax.plot(df_summary['ref.'], linewidth=2, style='--', color='k', legend=False)
    # # ax.fill_between(df_summary.index.values, 
    # #                  df_summary['p10'].values, 
    # #                  df_summary['p90'].values, color=color, alpha=0.2)
    # ax.fill_between(df_summary['p10'], df_summary['p90'], color=color, alpha=0.2)
    # ax.set_title(title)
    # ax.legend()
    # set_legend_outside(ax)
    
    fig, ax = plt.subplots()
    plt.plot(df_summary['mean'], '-', color='r', label='mean', **kwargs)
    plt.plot(df_summary['p50'], '-.', color='g', label='p50', **kwargs)
    
    plt.plot(df_summary['ref.'], '--', color='k', label='fwd', **kwargs)
    plt.fill_between(df_summary.index.values, df_summary['p10'].values, df_summary['p90'].values, color=color, alpha=0.2)
    plt.fill_between(df_summary.index.values, df_summary['p30'].values, df_summary['p70'].values, color=color, alpha=0.2)
    plt.title(title)
    plt.legend()
    # plt.grid()
    set_legend_outside(ax)
    plt.show()
    
    return df_summary

def plot_scenarios(df, title, plot_ref=False, plot_mean=None, **kwargs):
    
    fig, ax = plt.subplots()
    # df.iloc[:,1:].plot(ax=ax, legend=False, **kwargs)
    ax.plot(df.iloc[:,1:])
    if plot_ref:
        # df.iloc[:,0].plot(ax=ax, linewidth=2, style='--', color='k') #, legend=False)
        ax.plot(df.iloc[:,0], '--', color='k', label='ref', **kwargs)
    if plot_mean is not None:
        # df.iloc[:,0].plot(ax=ax, linewidth=2, style='.-', color='r') # , legend=False)
        ax.plot(df.iloc[:,0], '.-', color='r', label='mean', **kwargs)
    ax.set_title(title)
    ax.legend()
    set_legend_outside(ax)
    # ax.grid()    
    plt.show(block=False)
    
    return ax

def plotter(df_plot, curr_title, num_scn=10, **kwargs):
    mean_all_years = df_plot.mean(axis=0)
    print(f'Global std for all years: {mean_all_years.std()}')
    std_all_years = df_plot.std(axis=1)
    print(std_all_years) # FIXME replace by plot
    li_scn = [i for i in range(0, num_scn)]
    plot_scenarios(df_plot.iloc[:, li_scn], curr_title, True, **kwargs)
    plot_results_summary(df_plot, curr_title, True, **kwargs)
    df_summary = plot_results_summary_area(df_plot, curr_title, True, **kwargs)
    
    return df_summary

# Price series resampled
def resample_and_plotter(df_plot, s_resample, curr_title, num_scn=10):
    df_plot_r = df_plot.resample(s_resample).mean()
    plotter(df_plot_r, curr_title, num_scn)

print(f"After define plot functions {plt.rcParams['figure.figsize']}")
plt.rcParams.update({'figure.figsize': FIG_SIZE,})
print(f"After define plot functions {plt.rcParams['figure.figsize']}")

# %% Cholesky
def cholesky_transformation(target_correlation_matrix, random_matrix):

    # eigen_vals, eigen_vectors = np.linalg.eig(target_correlation_matrix)
    # if determinant of (target_correlation_matrix) < 0  # correlation matrix not valid!
    # Cholesky factorization
    lower_correlation_matrix = np.linalg.cholesky(target_correlation_matrix)
    
    # Transformation
    # TODO: try to remove .transpose() operations here
    # [comms by comms] X [comms by scenario] = [comms by scenario]
    correlated_random_matrix = np.matmul(
        lower_correlation_matrix,  # [comms by comms]
        random_matrix.transpose()  # [scenario by comms].T = [comms by scenario]
        ).transpose()  # [comms by scenario].T = [scenario by comms]

    return correlated_random_matrix

def create_correlation_mat(n_dat, outside_corr=0.5):
    target_correlation_matrix = np.identity(n_dat, dtype = float)
    for i in range(0,n_dat):
        for j in range(i+1,n_dat):
            target_correlation_matrix[i,j] = outside_corr
            target_correlation_matrix[j,i] = outside_corr
    return target_correlation_matrix

def apply_cholesky(chol, num_scn, num_periods, num_series):
    
    # TODO: intentar vectorizar
    correlated_random_matrix = np.zeros((num_periods, num_series, num_scn))
    for i in range(1, num_scn):
        random_matrix = np.random.normal(size=[num_periods, num_series])
        curr_correlated_random_matrix = np.matmul( # [comms by comms] X [comms by periods] = [comms by periods]
            chol,  # [comms by comms]
            random_matrix.transpose()  # [periods by comms].T = [comms by periods]
        ).transpose()  # [comms by periods].T = [periods by comms]
        
        correlated_random_matrix[i, :, :] = curr_correlated_random_matrix
        
    return correlated_random_matrix

# %% ###########################################################################
# %% # Problema

test_m_aleat_long = config['sigma'] * np.random.normal(0, 1, (config['num_periods_long'], config['num_scn']))
test_m_aleat_long.shape

test_m_aleat_long.std(axis=1)

test_mean_all_years = test_m_aleat_long.mean(axis=0)
test_mean_all_years.std()


# Al considerar varios años, la varianza se reduce con el tiempo. Esto tiene sentido, pero quizás habría que considerar otros modelos que incorporen algo de dinámica entre años.

# # Launch model

# ## Current long model

# %% Equivalent to from src.random_model import _random_long_term_model

def _random_long_term_model(s_ref, num_scn, sigma=5, b_geom=False):
    """Randomness is modelled annually by a random noise ~ N(0,sigma) either linear(sum) or geometric(product)"""

    s_price_long = s_ref.resample('Y').mean()
    num_periods_long = len(s_price_long)

    m_aleat_long = sigma * np.random.normal(0, 1, (num_periods_long, num_scn))
    if b_geom:
        # geom. uncertainty
        m_aleat_long = np.concatenate((np.ones((num_periods_long, 1)), 1 + m_aleat_long), axis=1)
    else:
        # linear uncertainty
        m_aleat_long = np.concatenate((np.zeros((num_periods_long, 1)), m_aleat_long), axis=1)

    m_prices_long = np.tile(s_ref.values, (num_scn + 1, 1)).transpose()

    # Trial to reduce computational burden
    # df_aleat_y = pd.DataFrame(m_aleat_long)
    # df_aleat_y['year'] = s_price_long.index.year
    # df_aleat_y = df_aleat_y.set_index('year')
    # df_prices_long = pd.DataFrame(m_prices_long).set_index(s_ref.index)
    # df_prices_long['year'] = df_prices_long.index.year
    # df_aleat_long = df_prices_long['year'].to_frame().join(df_aleat_y, how='left', on='year')
    # if b_geom:
    #     df_out = df_prices_long.multiply(df_aleat_long, axis='index')
    # else:
    #     df_out = df_prices_long.add(df_aleat_long, axis='index')
    # # Cap prices to 0
    # df_out = df_out.where(df_out > 0, 0)

    # return df_out

    for t in range(1, num_periods_long):
        idx_out = s_ref.index.year == s_price_long.index.year[t]
        if b_geom: # geom. approach
            m_prices_long[idx_out, :] = m_prices_long[idx_out, :] * m_aleat_long[t, :]  
        else: # linear approach
            m_prices_long[idx_out, :] = m_prices_long[idx_out, :] + m_aleat_long[t, :]  
    # Cap prices to 0
    m_prices_long[m_prices_long < 0] = 0
    
    return pd.DataFrame(m_prices_long).set_index(s_ref.index)


# %% Normal sampling by years

df_prices_y_curr_long_model = _random_long_term_model(s_ref_price, config['num_scn'], sigma=config['sigma'], b_geom=False)
df_prices_y_curr_long_model

curr_title = 'Normal sampling by years'
# df_prices_m = df_prices_model.resample('M').mean()
# df, ax = plot_results_summary(df_prices_m, 'Summary by month')
# plotter(df_prices_model, 'M', curr_title)
if B_PLT:
    resample_and_plotter(df_prices_y_curr_long_model, 'Y', curr_title)

# %% ## Normal by years

# correlation_matrix = create_correlation_mat(NUM_SERIES)
def manual_normal_by_y(config, df_prices_y):
    num_periods_long = config['num_periods_long']
    num_scn = config['num_scn']
    sigma = config['sigma']
    
    li_dfs = []
    df = pd.DataFrame(np.zeros((num_periods_long, 1)) * sigma)
    li_dfs.append(df)
    for i in range(1, num_scn):
        random_matrix = np.random.normal(size=[num_periods_long, 1])
        simulation = random_matrix
        simulation[0] = 0
        df = pd.DataFrame(simulation[:,0] * sigma)
        df.rename(columns={0: i}, inplace=True)
        li_dfs.append(df)
    df_full = pd.concat(li_dfs, axis=1)
    df_linear = df_full # df_full.cumsum()
    df_linear = df_linear + df_prices_y
    
    return df_linear

df_prices_y_normal_by_y = manual_normal_by_y(config, df_prices_y)
if B_PLT:
    plotter(df_prices_y_normal_by_y, 'normal motion by years')
print(df_prices_y_normal_by_y.std().mean())


# %% ## Mov. Browniano - lineal

# %% brown_motion. El browniano se abre demasiado
# correlation_matrix = create_correlation_mat(NUM_SERIES)
def get_manual_linear_brown_motion(config):
    num_periods_long = config['num_periods_long']
    num_scn = config['num_scn']
    sigma = config['sigma']
    li_dfs = []
    df = pd.DataFrame(np.zeros((num_periods_long, 1)) * sigma)
    li_dfs.append(df)
    for i in range(1, num_scn):
        random_matrix = np.random.normal(size=[num_periods_long, 1])
        simulation = random_matrix
        simulation[0] = 0
        df = pd.DataFrame(simulation[:,0] * sigma)
        df.rename(columns={0: i}, inplace=True)
        li_dfs.append(df)
    df_full = pd.concat(li_dfs, axis=1)
    df_brown = df_full.cumsum()
    df_brown = df_brown + df_prices_y
    return df_brown

df_prices_y_brown_motion = get_manual_linear_brown_motion(config)
if B_PLT:
    plotter(df_prices_y_brown_motion, 'brown_motion')
print(df_prices_y_brown_motion.std().mean())


# %% ## Mov. Browniano - lineal - multi-comm

# %% Browniano + cholesky  # Como era de esperar, con cholesky sale lo mismo
def multi_comm_sim(config):
    num_periods_long = config['num_periods_long']
    num_scn = config['num_scn']
    sigma = config['sigma']
    NUM_SERIES = config['NUM_SERIES']
    
    correlation_matrix = create_correlation_mat(NUM_SERIES)
    li_dfs = []
    df = pd.DataFrame(np.zeros((num_periods_long, 1)) * sigma)
    li_dfs.append(df)
    for i in range(1, num_scn):
        random_matrix = np.random.normal(size=[num_periods_long, NUM_SERIES])
        simulation = cholesky_transformation(correlation_matrix, random_matrix)
        simulation[0, :] = 0
        df = pd.DataFrame(simulation[:,0] * sigma)
        df.rename(columns={0: i}, inplace=True)
        li_dfs.append(df)
    df_full = pd.concat(li_dfs, axis=1)
    df_brown = df_full.cumsum()
    df_brown = df_brown + df_prices_y
    
    return df_brown

df_prices_y_brown_multi_comm = multi_comm_sim(config)
if B_PLT:
    plotter(df_prices_y_brown_multi_comm, 'brown_motion with internal multi-comm sim')
print(df_prices_y_brown_multi_comm.std().mean())

# %% ## Mov. Browniano Geometrico

# %% Mov. Browniano Geometrico
def brown_log_norm_process(config, df, sigma_log):    
    # sigma_log = np.log(sigma) / 50
    m_prices_ref = df.values.copy()
    (num_periods, num_scn) = m_prices_ref.shape

    # 1) Drift
    drift = np.ones((num_periods, num_scn))
    for t in range(1, num_periods):
        idx = (m_prices_ref[t - 1, :] != 0) & (m_prices_ref[t, :] != 0)
        drift[t, idx] = m_prices_ref[t, idx] / m_prices_ref[t - 1, idx]
    drift = np.log(drift)

    # 2) Price simulation
    # loop starts in t=1. First value of series is without randomness
    # first scenario is not "touched"
    m_prices = np.zeros((num_periods, num_scn))
    m_prices[0, :] = m_prices_ref[0, :] # first period is left untouched
    m_prices[:, 0] = m_prices_ref[:, 0] # first series is left untouched
    rand_matrix = np.random.normal(0, 1, (num_periods, num_scn - 1))
    for t in range(1, num_periods):
        m_prices[t, 1:] = \
            m_prices[t - 1, 1:] \
            * np.exp(drift[t, 1:]
                     + sigma_log * rand_matrix[t, :]
                     - 0.5 * sigma_log ** 2  # Why this term?
                     )

    m_prices[m_prices < 0] = 0  # Prices, for the moment, cannot be below zero
    df_log_norm_process = pd.DataFrame(m_prices).set_index(df.index)

    return df_log_norm_process

sigma_log = np.log(config['sigma'])/config['avg_price']
df_prices_y_log_brown_motion = brown_log_norm_process(config, df_prices_y, sigma_log)
if B_PLT:
    plotter(df_prices_y_log_brown_motion, 'new code brown motion log-normal')


# %% Mov. Browniano Geometrico - Variante 
def log_brown_motion(s_obj, num_scn, sigma_log):
    # Parameter Assignments
    So = s_obj.iloc[0]
    n_of_wkdays = s_obj.index

    scn_rng = range(1, num_scn + 1)

    T = n_of_wkdays  # days  # User input -> follows from pred_end_date
    N = len(T) - 1 # T / dt
    t = np.arange(1, int(N) + 1)

    # DRIFT
    time_steps = len(s_obj)
    drift = np.zeros((len(s_obj), num_scn))
    for scn in range(0, num_scn):
        for t in range(1, time_steps):
            if s_obj.iloc[t] != 0 or s_obj.iloc[t-1] != 0:
                drift[t, scn] = np.log(s_obj.iloc[t]/s_obj.iloc[t-1])  # / days_month

    # Prices
    m_prices_y = np.zeros((len(s_obj), num_scn+1))
    rand_matrix = np.random.normal(0, 1, (time_steps, num_scn-1))
    
    # First series = ref
    for t in range(0, time_steps):
        m_prices_y[t, 0] = s_obj[t]

    for scn in range(1, num_scn):
        s_aux = s_obj.copy()
        m_prices_y[0, scn] = s_obj.iloc[0] # First price = prices curve

        for t in range(1, time_steps):
            mult_coef = np.exp(drift[t, scn-1] + sigma_log * rand_matrix[t, scn-1] - 0.5 * sigma_log ** 2)
            
            m_prices_y[t, scn] = m_prices_y[t-1, scn] * mult_coef
            
    m_prices_y[m_prices_y < 0] = 0  # Prices, for the moment, cannot be below zero

    df_log_brown_motion = pd.DataFrame(m_prices_y).set_index(s_obj.index)
    
    return df_log_brown_motion

sigma_log = np.log(config['sigma'])/config['avg_price']
df_prices_y_log_brown_motion_old = log_brown_motion(df_prices_y[0].copy(), config['num_scn'], sigma_log)
if B_PLT:
    plotter(df_prices_y_log_brown_motion_old, 'current brown motion log-normal')

# %% [markdown]

# Ornstein-Uhlembeck
#
# $ p(t+1) = p(t) + rand(t) + \alpha (\overline{p(t)} - p(t)) $
#
# $ rand(t) = N(0, \sigma) $
#
# $ p(t+1) = (1-\alpha)p(t) + rand(t) + \alpha (\overline{p(t)}) $
#
# Para alpha=0 se comporta como un movimiento browniano:
#
# $ \alpha=0 \rightarrow p(t+1) = p(t) + rand(t) $
#
# Para alpha=1 se comporta como tendencia + num. aleatorio:
#
# $ \alpha=1 \rightarrow p(t+1) = rand(t) + \overline{p(t)}$
#


# %% ## ornstein_uhlembeck_process ---------------------------------------------
def ornstein_uhlembeck_process(df_in, sigma, alpha):
    """
    Recieves a dataframe of series of prices and applies an ornstein uhlembeck motion to the array
    """
    m_prices_ref = df_in.values
    (num_periods, num_scn) = m_prices_ref.shape


    # 1) Drift
    drift = np.zeros((num_periods, num_scn-1))
    for t in range(1, num_periods):
        drift[t, :] = m_prices_ref[t, 1:] - m_prices_ref[t - 1, 1:]

    # 2) Price simulation
    m_prices = np.zeros((num_periods, num_scn))
    m_prices[0, :] = m_prices_ref[0, :] # first period is left untouched
    m_prices[:, 0] = m_prices_ref[:, 0] # first series is left untouched
    m_aleat = np.random.normal(0, 1, (num_periods, num_scn - 1))
    for t in range(1, num_periods):
        m_prices[t, 1:] = (
            m_prices[t - 1, 1:]
            + drift[t, :]
            + sigma * m_aleat[t, :]
            + alpha * (m_prices_ref[t - 1, 1:] - m_prices[t - 1, 1:])
        )
    
    df_out = pd.DataFrame(m_prices).set_index(df_in.index)
    
    return df_out

def _random_short_term_model(df_in, sigma=0.2, alpha=0.5):
    # df_out = _prev_short_term_model(df_in, sigma=sigma, alpha=alpha)
    df_out = ornstein_uhlembeck_process(df_in, sigma, alpha)
    
    return df_out

# For debug:
# curr_alpha = 1
df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=1)
if B_PLT:
    plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={1}')

# For debug:
curr_alpha = 1
df_test = ornstein_uhlembeck_process(df_prices_y, config['sigma'], curr_alpha)
if B_PLT:
    plotter(df_test, f'Ornstein-uhlembeck motion alpha={curr_alpha}')

# %% Barrido Ornstein-uhlembeck con diferentes alpha
def sweep_ornstein_uhlbembeck_alpha(config):
    li_alphas = [i/10 for i in range(0,10+1)]
    dict_results=dict()
    for alpha in li_alphas:
        df = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=alpha)
        dict_results[alpha] = df.std()
        mean_all_years = df.mean(axis=0)
        dict_curr = df.std(axis=1).to_dict()
        dict_curr['all_y'] = mean_all_years.std()
        dict_curr.pop(0)

        dict_results[alpha] = dict_curr
    df_results = pd.DataFrame.from_dict(dict_results)
    return df_results

if B_SWEEP:
    # ### Caso base Alpha = 0.5

    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=0.5)
    plotter(df_orstein_y, 'Ornstein-uhlembeck motion alpha=0.5')

    # ### Sensibilidades: alpha = 1
    curr_alpha = 1
    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
    plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')

    # ### Sensibilidades: alpha = 0.7

    curr_alpha = 0.7
    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
    plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')

    # ### Sensibilidades: alpha = 0.5

    curr_alpha = 0.5
    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
    plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')

    # ### Sensibilidades: alpha = 0.3

    curr_alpha = 0.3
    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
    plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')

    # ### Sensibilidades: alpha = 0.15

    curr_alpha = 0.15
    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
    plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')

    # ### Sensibilidades: alpha = 0.1

    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=0.1)
    plotter(df_orstein_y, 'Ornstein-uhlembeck motion. alpha=0.1')

    # ### Sensibilidades: alpha = 0

    df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=0)
    plotter(df_orstein_y, 'Ornstein-uhlembeck motion. alpha=0')

    df_sweep_or_uh = sweep_ornstein_uhlbembeck_alpha(config)
    df_sweep_or_uh.style.background_gradient(cmap='viridis') # , axis=1
    #df_results

# %% Schwartz Smith - Params
psi = dict()

# # params paper pre calibracion
# psi['k']       = 2
# psi['sigmax']  = 0.2
# psi['lambdax'] = 0.2
# psi['mu']      = 0.02
# psi['sigmae']  = 0.2
# psi['rnmu']    = 0.02
# psi['pxe']     = 0.2
# psi['dt']      = 7/360
# psi['e0']      = 0  # 'CHI0'        
# psi['x0']      = 0  # 'XI0'     
# # params paper
# psi['k']       = 1.49
# psi['sigmax']  = 0.286
# psi['lambdax'] = 0.157
# psi['mu']      = -1.25/100
# psi['sigmae']  = 0.145
# psi['rnmu']    = 0.02  # Que es este parámetro???
# psi['pxe']     = 0.3
# psi['dt']      = 7/360
# psi['e0']      = 0
# psi['x0']      = 0

# API2 Codex
psi['k']       = 5.929535408  # 'KAPPA'       
psi['sigmax']  = 0.289394491  # 'SIGMA_CHI'   
psi['lambdax'] = 0.316170485  # 'LAMBDA_CHI'  
psi['sigmae']  = 0.157859057  # 'SIGMA_XI'
psi['mu_x_e']  = 0.01         # 'MU_X_XI'            # para qué es este parámetro????
psi['pxe']     = 0.9999       # 'RHO_CHIXI'   
psi['mu']      = 3.8147E-06   # 'MU_XI'
psi['dt']      = 0.083333333  # 'DT1'         
psi['dt2']     = 0.083333333  # 'DT2'         
psi['x0']      = -0.076636023  # 'CHI0'
psi['e0']      = 3.928273115  # 'XI0'
psi['rnmu']    = 0.02         # Que es este parámetro???

# # API2 Expande
# psi['k']       = 5.929535408  # Kappa	
# psi['sigmax']  = 0.289394491  # Sigma (X)	
# psi['lambdax'] = 0.316170485  # Lambda(X)	
# psi['sigmae']  = 0.157859057  # Sigma (Psi)	
# psi['mu_x_e']  = 0.01         # Mu*(Psi)	# para qué es este parámetro????
# psi['pxe']     = -0.9999      # Rho (XPsi)	
# psi['mu']      = 3.8147E-06   # Mu(Psi)	
# psi['dt']      = 0.083333333  # dT	
# psi['dt2']     = 0.083333333  # dt	
# psi['x0']      = 0.076636023  # X0 	-
# psi['e0']      = 3.928273115  # Psi0 	


# %% Cholesky: Set cholesky matrix, and evaluate

# region <Cholesky - IIT>
# IID_N: 
# CorreladosParametros(0, ciNumeroParametros, IID_N, Correlados_N, cdCholesky)
# Sub CorreladosParametros(media As Double, _
#                          numeroaleat As Integer, _
#                          VectorInput() As Double, _
#                          VectorOutput() As Double, _
#                          Cholesky() As Double)
#     '    Calcular "numeroaleat" números aleatorios IID N(media, varianza) correlados por
#     '    la matriz de Cholesky
#     ' --------------------------------------------------------
#     Dim sum As Double       ' Variable auximilar que suma los valores de cholesky
#     Dim iNum As Integer     ' Contados de número de números IID que queremos generar
#     Dim iNum2 As Integer    ' Contados de número de números IID que queremos generar
#         
#     For iNum = 1 To numeroaleat
#       sum = 0
#       
#       For iNum2 = 1 To iNum
#         sum = sum + Cholesky(iNum, iNum2) * VectorInput(iNum2)
#       Next iNum2
#       VectorOutput(iNum) = media + sum
#       'Debug.Print VectorInput(iNum), VectorOutput(iNum)
#     Next iNum
#     
# End Sub
# endregion

a = 0.75
b = 0.6614
lower_corr_matrix = np.array([
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0],  # API2.RANDOMCHI
    [0, 1, 0, 0, 0, 0, 0, 0, 0, 0],  # API2.RANDOMXI
    [a, 0, b, 0, 0, 0, 0, 0, 0, 0],  # API4.RANDOMCHI
    [0, a, 0, b, 0, 0, 0, 0, 0, 0],  # API4.RANDOMXI
    [0, 0, 0, 0, 1, 0, 0, 0, 0, 0],  # CAPESIZE.RANDOMXI
    [0, 0, 0, 0, 0, 1, 0, 0, 0, 0],  # CAPESIZE.RANDOMCHI
    [0, 0, 0, 0, 0, 0, 1, 0, 0, 0],  # TTF.RANDOMCHI
    [0, 0, 0, 0, 0, 0, 0, 1, 0, 0],  # TTF.RANDOMXI
    [0, 0, 0, 0, 0, 0, 0, 0, 1, 0],  # EURUSD.RANDOM
    [0, 0, 0, 0, 0, 0, 0, 0, 0, 1]]  # EUA.RANDOM
    )

m_prices_ref = df_prices_y.values.copy()
(num_periods, num_scn) = m_prices_ref.shape
num_aleat = lower_corr_matrix.shape[0]
rand_matrix_e = np.zeros((num_periods, num_scn - 1))
rand_matrix_x = np.zeros((num_periods, num_scn - 1))
m_aleat = np.random.normal(0, 1, (num_periods, num_scn - 1, num_aleat))
for t in range(num_periods):
    m_aleat_t = np.zeros((num_scn-1, num_aleat))
    m_aleat_t[:, :] = m_aleat[t, :, :]
    
    # [movs by movs] x [movs by scn] = [movs by scn]
    m_aleat_corr_t = np.matmul( 
        lower_corr_matrix,  # [movs by movs]
        m_aleat_t.transpose()  # [scn by movs].T = [movs by scn]
    ).transpose()  # [movs by scn].T = [scn by movs]
                    
    rand_matrix_x[t, :] = m_aleat_corr_t[:, 0]
    rand_matrix_e[t, :] = m_aleat_corr_t[:, 1]

m_cov = lower_corr_matrix * lower_corr_matrix.T
df_cov = pd.DataFrame(m_cov)

display(df_cov.style.background_gradient(cmap='viridis')) # , axis=1

rand_cov = np.cov([
    rand_matrix_x[t, :],
    rand_matrix_e[t, :],
])
display(rand_cov)

# %% Schwartz Smith ARM + IIT equation
prev_time = time.time()
# $ Grandes dudas
# $ Los randoms no multiplican al valor actual de la serie, pese a que se trata de una serie geométrica.
# $ Cholesky es constante pese a que la matrix de covarianzas es funcion de t
# $ termninos en dt (np.sqrt(dt), t * dt) no reflejan las ecuaciones

# * Remember
# * standard_deviation = np.sqrt(variance)
# * por esto, la matriz de covarianzas tiene terminos de sigma^2. sigma~std

def sim_sch_smith(psi, lower_corr_matrix, df: pd.DataFrame, b_use_chol=True):  #  -> pd.DataFrame, Dict[str, np.array]
    """Simulacion del proceso de Schwartz-Smith
    
    X (Xi)  : efecto aleatorio de corto plazo: Ornstein-Uhlembeck
    E (Psi) : efecto aleatorio de largo plazo: Browniano geometrico
    """

    # region <Read SchSm params>
    k       = psi['k']
    sigmax  = psi['sigmax']
    lambdax = psi['lambdax']
    mu      = psi['mu']
    sigmae  = psi['sigmae']
    rnmu    = psi['rnmu']  # FIXME parameter not used
    pxe     = psi['pxe']
    dt      = psi['dt']
    e0      = psi['e0']
    x0      = psi['x0']
    m_prices_ref = df.values.copy()
    (num_periods, num_scn) = m_prices_ref.shape
    num_aleat = lower_corr_matrix.shape[0]
    # endregion
    
    # region <prealloc>
    # loop starts in t=1. First value of series is without randomness. First scenario is not "randomized"
    m_prices   = np.zeros((num_periods, num_scn))
    m_prices_e = np.zeros((num_periods, num_scn))
    m_prices_x = np.zeros((num_periods, num_scn))
    m_prices[0, :] = m_prices_ref[0, :]  # first period is left untouched
    m_prices[:, 0] = m_prices_ref[:, 0]  # first series is left untouched
    m_prices_e[0, 1:] = e0  # First series is left untouched
    m_prices_x[0, 1:] = x0  # First series is left untouched
    # endregion
    
    # region <randoms>
    rand_matrix_e = np.zeros((num_periods, num_scn - 1))  # For debug, to remove randoms
    rand_matrix_x = np.zeros((num_periods, num_scn - 1))  # For debug, to remove randoms
    
    if lower_corr_matrix is not None:
        m_aleat = np.random.normal(0, 1, (num_periods, num_scn - 1, num_aleat))
    
    raw_rand_matrix_e = np.random.normal(0, 1, (num_periods, num_scn - 1))
    raw_rand_matrix_x = np.random.normal(0, 1, (num_periods, num_scn - 1))
    # endregion
    
    # region <Drift - IIT>
    # Esp = Exp(-cdKappa(iSerie) * t * cddtT(iSerie)) * cdXInicial(iSerie) 
    #           + cdPsiInicial(iSerie) + cdMuPsi(iSerie) * t * cddtT(iSerie)
    # Var = (1 - Exp(-2 * cdKappa(iSerie) * t * cddtT(iSerie))) * cdSigmaX(iSerie) ^ 2 / (2 * cdKappa(iSerie)) _
    #     + cdSigmaPsi(iSerie) ^ 2 * t * cddtT(iSerie) _
    #     + 2 * (1 - Exp(-cdKappa(iSerie) * t * cddtT(iSerie))) * (cdRhoXPsi(iSerie) * cdSigmaX(iSerie) * cdSigmaPsi(iSerie)) / cdKappa(iSerie)
    # cdEsperanzaSeries(iSerie, iAno, iMes) = Exp(Esp + 0.5 * Var)
    # endregion
    # region <Drift>
    esp_st_t = np.zeros((num_periods, num_scn))
    cov_t = np.zeros((num_periods, 2, 2))   # ? FOR DEBUG, to save cov matrix in each t
    
    b_warn_flag = True
    drift  = np.zeros((num_periods, num_scn))
    # drift[0, :] = m_prices_ref[0, :] - (x0 + e0)
    for t in range(0, num_periods):
        
        xx = (1 - np.exp(-2 * k * t * dt)) * (sigmax**2) / (2 * k) 
        ee = t * dt * sigmae**2
        xe = (1 - np.exp(-k * t * dt)) * (pxe * sigmax * sigmae) / k
        
        esp_log_st_t = np.exp((-k * t * dt)) * x0 + e0 + (mu * t * dt)
        var_log_st_t = (xx + ee + 2 * xe)
        
        if b_use_chol:  # Cholesky!!!!!
            if lower_corr_matrix is not None:
                # Cholesky using stated matrix
                m_aleat_t = np.zeros((num_scn-1, num_aleat))
                m_aleat_t[:, :] = m_aleat[t, :, :]
                m_aleat_corr_t = np.matmul( 
                    lower_corr_matrix,  # [movs by movs]
                    m_aleat_t.transpose()  # [scn by movs].T = [movs by scn]
                ).transpose()  # [movs by scn].T = [scn by movs]
                
                i_x = 0
                i_e = 1
                if b_warn_flag:
                    log.warning('# FIXME cuidado con índices a fuego!!!!')
                    b_warn_flag = False
                rand_matrix_x[t, :] = m_aleat_corr_t[:, i_x]
                rand_matrix_e[t, :] = m_aleat_corr_t[:, i_e]
                
            else:  # Cholesky from theoretical matrix
                cov_xe = [[xx, xe], [xe, ee]]  # con este parece que estamos metiendo sigma_x/e dos veces
                # cov_xe = [[1, xy], [xy, 1]]  # 
                # cov_xe = [[sigmae, pxe], [pxe, sigmax]]  # Este tiene det negativo, no tiene cholesky
                # cov_xe = [[np.sqrt(sigmae), pxe], [pxe, np.sqrt(sigmax)]]  # Este tiene det negativo, no tiene cholesky
                # cov_xe = [[sigmae**2, pxe], [pxe, sigmax**2]]  # Este tiene det negativo, no tiene cholesky
                # cov_xe = [[sigmae**2, sigmae*sigmax*pxe**2], [sigmae*sigmax*pxe**2, sigmax**2]]  # $ pendiente probar
                cov_t[t, :, :] = cov_xe
                
                
                try:
                    random_matrix = np.zeros((num_scn-1, 2))
                    random_matrix[:, 0] = raw_rand_matrix_x[t, :]
                    random_matrix[:, 1] = raw_rand_matrix_e[t, :]
                    lower_corr_matrix = np.linalg.cholesky(cov_xe)
                    # [movs by movs] x [movs by scn] = [movs by scn]
                    corr_random_matrix = np.matmul( 
                        lower_corr_matrix,  # [movs by movs]
                        random_matrix.transpose()  # [scn by movs].T = [movs by scn]
                    ).transpose()  # [movs by scn].T = [scn by movs]
                    
                    rand_matrix_e[t, :] = corr_random_matrix[:, 0]
                    rand_matrix_x[t, :] = corr_random_matrix[:, 1]
                
                except Exception:
                    log.exception(f'Problem in cholesky in {t=}. {cov_xe=}')
                    rand_matrix_e[t, :] = raw_rand_matrix_e[t, :]
                    rand_matrix_x[t, :] = raw_rand_matrix_x[t, :]
        else:
            rand_matrix_e[t, :] = raw_rand_matrix_e[t, :]
            rand_matrix_x[t, :] = raw_rand_matrix_x[t, :]
        
        esp_st_t[t, 1:] = np.exp(esp_log_st_t + 0.5 * var_log_st_t)
        drift[t, :] = (m_prices_ref[t, :] - esp_st_t[t, :])
    # endregion
    
    # region <price simulation - IIT equations>
    # ' ---------- API2 por Meses ----------
    # dXAPI2m(iMes) = -cdKappa(ciAPI2) * XAPI2m(iMes - 1) * cddtT(ciAPI2) + cdSigmaX(ciAPI2) * Correlados_N(iXAPI2) * Sqr(cddtT(ciAPI2))
    # dPsiAPI2m(iMes) = cdMuPsi(ciAPI2) * cddtT(ciAPI2) + cdSigmaPsi(ciAPI2) * Correlados_N(iPsiAPI2) * Sqr(cddtT(ciAPI2))
    # XAPI2m(iMes) = XAPI2m(iMes - 1) + dXAPI2m(iMes)
    # PsiAPI2m(iMes) = PsiAPI2m(iMes - 1) + dPsiAPI2m(iMes)
    #             
    # UltimoXAPI2m = XAPI2m(iMes)
    # UltimoPsiAPI2m = PsiAPI2m(iMes)
    # 
    # If cbUsarCorrecionForward = True Then
    #   Suma_MesAPI2(iAnos) = Suma_MesAPI2(iAnos) + _
    #                         Exp(XAPI2m(iMes) + PsiAPI2m(iMes)) + _
    #                         (cdForward(ciAPI2, iAnos, iMes) - cdEsperanzaSeries(ciAPI2, iAnos, iMes))
    # Else
    #   Suma_MesAPI2(iAnos) = Suma_MesAPI2(iAnos) + Exp(XAPI2m(iMes) + PsiAPI2m(iMes))
    # End If
    # endregion
    # region <price simulation>
    sqrt_dt = np.sqrt(dt)
    for t in range(1, num_periods):
        # Quizás se usar m_prices_x[t - 1, :] e inicializar primera columna a 0: rand_matrix_x[:,0]=0
        # o evaluar 
        
        # ? FOR DEBUG
        # ? aleat_x = 0.791725554801202
        # ? aleat_e = -0.565
        # ? for s in range(1, num_scn):
        # ?     # Movimiento de corto plazo (ornstein uhlembeck)
        # ?     d_x = ((- k * m_prices_x[t - 1, s]
        # ?         # - lambdax
        # ?         ) * dt
        # ?         + sigmax * aleat_x * sqrt_dt)
        # ?     m_prices_x[t, s] = (m_prices_x[t - 1, s] + d_x)
        # ?     # Movimiento de largo plazo (browniano)
        # ?     d_e = + mu * dt + sigmae * aleat_e * sqrt_dt
        # ?     m_prices_e[t, s] = (m_prices_e[t - 1, s] + d_e)
        # Movimiento de corto plazo (ornstein uhlembeck)
        m_prices_x[t, 1:] = (m_prices_x[t - 1, 1:]
            + (- k * m_prices_x[t - 1, 1:]
               # - lambdax
               ) * dt
            + sigmax * rand_matrix_x[t, :] * sqrt_dt)
        # Movimiento de largo plazo (browniano)
        m_prices_e[t, 1:] = (m_prices_e[t - 1, 1:]
            + mu * dt + sigmae * rand_matrix_e[t, :] * sqrt_dt)
        
        # Movimiento combinado
        m_prices[t, 1:] = (
            + drift[t, 1:]
            + np.exp(m_prices_e[t, 1:] + m_prices_x[t, 1:]))
        
    # endregion
    
    # region <output>
    dt_debug = dict(
        cov_t=cov_t,
        raw_rand_matrix_x=raw_rand_matrix_x,
        raw_rand_matrix_e=raw_rand_matrix_e,
        rand_matrix_x=rand_matrix_x,
        rand_matrix_e=rand_matrix_e,
        m_prices_x=m_prices_x, 
        m_prices_e=m_prices_e, 
        e_st_t=esp_st_t, 
        drift=drift)
    
    # m_prices[m_prices < 0] = 0  # Prices cannot be below zero.
    df_out = pd.DataFrame(m_prices)
    df_out.index = df.index
    # endregion
    
    return df_out, dt_debug

df_sch_sm_y, dt_debug = sim_sch_smith(psi, lower_corr_matrix, df_prices_y)
print(f'Elapsed time: {(time.time() - prev_time):0.02f}')
df_summary = plotter(df_sch_sm_y, 'Schwartz Smith motion.')
# display(df_summary)

# df_sch_sm_y, dt_debug = sim_sch_smith(psi, lower_corr_matrix, df_prices_y, b_use_chol=False)
# df_summary = plotter(df_sch_sm_y, 'Schwartz Smith motion. - No cholesky')
# display(df_summary)

# ? dt_debug['rand_matrix_x'  ][0:5, 1:5]
# ? dt_debug['rand_matrix_e'  ][0:5, 1:5]
# ? dt_debug['m_prices_e'     ][0:5, 1:5]
# ? dt_debug['m_prices_x'     ][0:5, 1:5]
# ? dt_debug['e_st_t'         ][0:5, 1:5]
# ? dt_debug['drift'          ][0:5, 0:5]

# TODO: 
# $ Revisar correlacion mov de largo y de corto
# $ Simular todas las commodities
# $ Simular 2023-2050 por meses con eje x en fechas

# %% check cholesky
t = 1
cov_xe = dt_debug['cov_t'][t, :, :]
det_cov_xe = np.linalg.det(cov_xe)
if det_cov_xe > 0:
    lower_corr_matrix = np.linalg.cholesky(cov_xe)
    lower_corr_matrix
    display(cov_xe)

rand_cov = np.cov([
    dt_debug['rand_matrix_x'  ][t, :],
    dt_debug['rand_matrix_e'  ][t, :],
])
display(rand_cov)
plt.hist(dt_debug['rand_matrix_x'  ][t, :])

# %% Schwartz Smith V2

# # API2 Codex
# psi['k']       = 5.929535408  # 'KAPPA'       
# psi['sigmax']  = 0.289394491  # 'SIGMA_CHI'   
# psi['lambdax'] = 0.316170485  # 'LAMBDA_CHI'  
# psi['sigmae']  = 0.157859057  # 'SIGMA_XI'
# psi['mu_x_e']  = 0.01         # 'MU_X_XI'            # para qué es este parámetro????
# psi['pxe']     = 0.9999       # 'RHO_CHIXI'   
# psi['mu']      = 3.8147E-06   # 'MU_XI'
# psi['dt']      = 0.083333333  # 'DT1'         
# psi['dt2']     = 0.083333333  # 'DT2'         
# psi['x0']      = -0.076636023  # 'CHI0'
# psi['e0']      = 3.928273115  # 'XI0'
# psi['rnmu']    = 0.02         # Que es este parámetro???

# # API2 Expande
psi['k']       = 5.929535408  # Kappa	
psi['sigmax']  = 0.289394491  # Sigma (X)	
psi['lambdax'] = 0.316170485  # Lambda(X)	
psi['sigmae']  = 0.157859057  # Sigma (Psi)	
psi['mu_x_e']  = 0.01         # Mu*(Psi)	# para qué es este parámetro????
psi['pxe']     = -0.9999      # Rho (XPsi)	
psi['mu']      = 3.8147E-06   # Mu(Psi)	
psi['dt']      = 0.083333333  # dT	
psi['dt2']     = 0.083333333  # dt	
psi['x0']      = -0.076636023  # X0 	-
psi['e0']      = 3.928273115  # Psi0 	

prev_time = time.time()
# $ Grandes dudas
# $ Los randoms no multiplican al valor actual de la serie, pese a que se trata de una serie geométrica.
# $ Cholesky es constante pese a que la matrix de covarianzas es funcion de t
# $ termninos en dt (np.sqrt(dt), t * dt) no reflejan las ecuaciones

# * Remember
# * standard_deviation = np.sqrt(variance)
# * por esto, la matriz de covarianzas tiene terminos de sigma^2. sigma~std

def sim_sch_smith_v2(psi, lower_corr_matrix, df: pd.DataFrame, b_use_chol=True):  #  -> pd.DataFrame, Dict[str, np.array]
    """Simulacion del proceso de Schwartz-Smith
    
    X (Xi)  : efecto aleatorio de corto plazo: Ornstein-Uhlembeck
    E (Psi) : efecto aleatorio de largo plazo: Browniano geometrico
    """

    # region <Read SchSm params>
    k       = psi['k']
    sigmax  = psi['sigmax']
    lambdax = psi['lambdax']
    mu      = psi['mu']
    sigmae  = psi['sigmae']
    rnmu    = psi['rnmu']  # FIXME parameter not used
    pxe     = psi['pxe']
    dt      = psi['dt']
    e0      = psi['e0']
    x0      = psi['x0']
    m_prices_ref = df.values.copy()
    (num_periods, num_scn) = m_prices_ref.shape
    num_aleat = lower_corr_matrix.shape[0]
    # endregion
    
    # region <prealloc>
    # loop starts in t=1. First value of series is without randomness. First scenario is not "randomized"
    m_prices   = np.zeros((num_periods, num_scn))
    m_prices_e = np.zeros((num_periods, num_scn))
    m_prices_x = np.zeros((num_periods, num_scn))
    m_prices[0, :] = m_prices_ref[0, :]  # first period is left untouched
    m_prices[:, 0] = m_prices_ref[:, 0]  # first series is left untouched
    m_prices_e[0, 1:] = e0  # First series is left untouched
    m_prices_x[0, 1:] = x0  # First series is left untouched
    # endregion
    
    # region <randoms>
    rand_matrix_e = np.zeros((num_periods, num_scn - 1))  # For debug, to remove randoms
    rand_matrix_x = np.zeros((num_periods, num_scn - 1))  # For debug, to remove randoms
    
    if lower_corr_matrix is not None:
        m_aleat = np.random.normal(0, 1, (num_periods, num_scn - 1, num_aleat))
    
    raw_rand_matrix_e = np.random.normal(0, 1, (num_periods, num_scn - 1))
    raw_rand_matrix_x = np.random.normal(0, 1, (num_periods, num_scn - 1))
    # endregion
    
    # region <Drift - IIT>
    # Esp = Exp(-cdKappa(iSerie) * t * cddtT(iSerie)) * cdXInicial(iSerie) 
    #           + cdPsiInicial(iSerie) + cdMuPsi(iSerie) * t * cddtT(iSerie)
    # Var = (1 - Exp(-2 * cdKappa(iSerie) * t * cddtT(iSerie))) * cdSigmaX(iSerie) ^ 2 / (2 * cdKappa(iSerie)) _
    #     + cdSigmaPsi(iSerie) ^ 2 * t * cddtT(iSerie) _
    #     + 2 * (1 - Exp(-cdKappa(iSerie) * t * cddtT(iSerie))) * (cdRhoXPsi(iSerie) * cdSigmaX(iSerie) * cdSigmaPsi(iSerie)) / cdKappa(iSerie)
    # cdEsperanzaSeries(iSerie, iAno, iMes) = Exp(Esp + 0.5 * Var)
    # endregion
    # region <Drift>
    esp_st_t = np.zeros((num_periods, num_scn))
    cov_t = np.zeros((num_periods, 2, 2))   # ? FOR DEBUG, to save cov matrix in each t
    
    b_warn_flag = True
    drift  = np.zeros((num_periods, num_scn))
    # drift[0, :] = m_prices_ref[0, :] - (x0 + e0)
    for t in range(0, num_periods):
        
        xx = (1 - np.exp(-2 * k * t * dt)) * (sigmax**2) / (2 * k) 
        ee = t * dt * sigmae**2
        xe = (1 - np.exp(-k * t * dt)) * (pxe * sigmax * sigmae) / k
        
        esp_log_st_t = np.exp((-k * t * dt)) * x0 + e0 + (mu * t * dt)
        var_log_st_t = (xx + ee + 2 * xe)
        
        if b_use_chol:  # Cholesky!!!!!
            if lower_corr_matrix is not None:
                # Cholesky using stated matrix
                m_aleat_t = np.zeros((num_scn-1, num_aleat))
                m_aleat_t[:, :] = m_aleat[t, :, :]
                m_aleat_corr_t = np.matmul( 
                    lower_corr_matrix,  # [movs by movs]
                    m_aleat_t.transpose()  # [scn by movs].T = [movs by scn]
                ).transpose()  # [movs by scn].T = [scn by movs]
                
                i_x = 0
                i_e = 1
                if b_warn_flag:
                    log.warning('# FIXME cuidado con índices a fuego!!!!')
                    b_warn_flag = False
                rand_matrix_x[t, :] = m_aleat_corr_t[:, i_x]
                rand_matrix_e[t, :] = m_aleat_corr_t[:, i_e]
                
            else:  # Cholesky from theoretical matrix
                cov_xe = [[xx, xe], [xe, ee]]  # con este parece que estamos metiendo sigma_x/e dos veces
                # cov_xe = [[1, xy], [xy, 1]]  # 
                # cov_xe = [[sigmae, pxe], [pxe, sigmax]]  # Este tiene det negativo, no tiene cholesky
                # cov_xe = [[np.sqrt(sigmae), pxe], [pxe, np.sqrt(sigmax)]]  # Este tiene det negativo, no tiene cholesky
                # cov_xe = [[sigmae**2, pxe], [pxe, sigmax**2]]  # Este tiene det negativo, no tiene cholesky
                # cov_xe = [[sigmae**2, sigmae*sigmax*pxe**2], [sigmae*sigmax*pxe**2, sigmax**2]]  # $ pendiente probar
                cov_t[t, :, :] = cov_xe
                
                
                try:
                    random_matrix = np.zeros((num_scn-1, 2))
                    random_matrix[:, 0] = raw_rand_matrix_x[t, :]
                    random_matrix[:, 1] = raw_rand_matrix_e[t, :]
                    lower_corr_matrix = np.linalg.cholesky(cov_xe)
                    # [movs by movs] x [movs by scn] = [movs by scn]
                    corr_random_matrix = np.matmul( 
                        lower_corr_matrix,  # [movs by movs]
                        random_matrix.transpose()  # [scn by movs].T = [movs by scn]
                    ).transpose()  # [movs by scn].T = [scn by movs]
                    
                    rand_matrix_e[t, :] = corr_random_matrix[:, 0]
                    rand_matrix_x[t, :] = corr_random_matrix[:, 1]
                
                except Exception:
                    log.exception(f'Problem in cholesky in {t=}. {cov_xe=}')
                    rand_matrix_e[t, :] = raw_rand_matrix_e[t, :]
                    rand_matrix_x[t, :] = raw_rand_matrix_x[t, :]
        else:
            rand_matrix_e[t, :] = raw_rand_matrix_e[t, :]
            rand_matrix_x[t, :] = raw_rand_matrix_x[t, :]
        
        esp_st_t[t, 1:] = np.exp(esp_log_st_t + 0.5 * var_log_st_t)
        drift[t, :] = (m_prices_ref[t, :] - esp_st_t[t, :])
    # endregion
    
    # region <price simulation - IIT equations>
    # ' ---------- API2 por Meses ----------
    # dXAPI2m(iMes) = -cdKappa(ciAPI2) * XAPI2m(iMes - 1) * cddtT(ciAPI2) + cdSigmaX(ciAPI2) * Correlados_N(iXAPI2) * Sqr(cddtT(ciAPI2))
    # dPsiAPI2m(iMes) = cdMuPsi(ciAPI2) * cddtT(ciAPI2) + cdSigmaPsi(ciAPI2) * Correlados_N(iPsiAPI2) * Sqr(cddtT(ciAPI2))
    # XAPI2m(iMes) = XAPI2m(iMes - 1) + dXAPI2m(iMes)
    # PsiAPI2m(iMes) = PsiAPI2m(iMes - 1) + dPsiAPI2m(iMes)
    #             
    # UltimoXAPI2m = XAPI2m(iMes)
    # UltimoPsiAPI2m = PsiAPI2m(iMes)
    # 
    # If cbUsarCorrecionForward = True Then
    #   Suma_MesAPI2(iAnos) = Suma_MesAPI2(iAnos) + _
    #                         Exp(XAPI2m(iMes) + PsiAPI2m(iMes)) + _
    #                         (cdForward(ciAPI2, iAnos, iMes) - cdEsperanzaSeries(ciAPI2, iAnos, iMes))
    # Else
    #   Suma_MesAPI2(iAnos) = Suma_MesAPI2(iAnos) + Exp(XAPI2m(iMes) + PsiAPI2m(iMes))
    # End If
    # endregion
    # region <price simulation>
    sqrt_dt = np.sqrt(dt)
    for t in range(1, num_periods):
        # Quizás se usar m_prices_x[t - 1, :] e inicializar primera columna a 0: rand_matrix_x[:,0]=0
        # o evaluar 
        
        # ? FOR DEBUG
        # ? aleat_x = 0.791725554801202
        # ? aleat_e = -0.565
        # ? for s in range(1, num_scn):
        # ?     # Movimiento de corto plazo (ornstein uhlembeck)
        # ?     d_x = ((- k * m_prices_x[t - 1, s]
        # ?         # - lambdax
        # ?         ) * dt
        # ?         + sigmax * aleat_x * sqrt_dt)
        # ?     m_prices_x[t, s] = (m_prices_x[t - 1, s] + d_x)
        # ?     # Movimiento de largo plazo (browniano)
        # ?     d_e = + mu * dt + sigmae * aleat_e * sqrt_dt
        # ?     m_prices_e[t, s] = (m_prices_e[t - 1, s] + d_e)
        # Movimiento de corto plazo (ornstein uhlembeck)
        m_prices_x[t, 1:] = (m_prices_x[t - 1, 1:]
            + (- k * m_prices_x[t - 1, 1:]
               # - lambdax
               ) * dt
            + sigmax * rand_matrix_x[t, :] * sqrt_dt)
        # Movimiento de largo plazo (browniano)
        m_prices_e[t, 1:] = (m_prices_e[t - 1, 1:]
            + mu * dt + sigmae * rand_matrix_e[t, :] * sqrt_dt)
        
        # Movimiento combinado
        m_prices[t, 1:] = (
            + drift[t, 1:]
            + np.exp(m_prices_e[t, 1:] + m_prices_x[t, 1:]))
        
    # endregion
    
    # region <output>
    dt_debug = dict(
        cov_t=cov_t,
        raw_rand_matrix_x=raw_rand_matrix_x,
        raw_rand_matrix_e=raw_rand_matrix_e,
        rand_matrix_x=rand_matrix_x,
        rand_matrix_e=rand_matrix_e,
        m_prices_x=m_prices_x, 
        m_prices_e=m_prices_e, 
        e_st_t=esp_st_t, 
        drift=drift)
    
    # m_prices[m_prices < 0] = 0  # Prices cannot be below zero.
    df_out = pd.DataFrame(m_prices)
    df_out.index = df.index
    # endregion
    
    return df_out, dt_debug

df_sch_sm_y, dt_debug = sim_sch_smith(psi, lower_corr_matrix, df_prices_y)
print(f'Elapsed time: {(time.time() - prev_time):0.02f}')
df_summary = plotter(df_sch_sm_y, 'Schwartz Smith motion.', linewidth=2)
# display(df_summary)

# df_sch_sm_y, dt_debug = sim_sch_smith(psi, lower_corr_matrix, df_prices_y, b_use_chol=False)
# df_summary = plotter(df_sch_sm_y, 'Schwartz Smith motion. - No cholesky')
# display(df_summary)

# ? dt_debug['rand_matrix_x'  ][0:5, 1:5]
# ? dt_debug['rand_matrix_e'  ][0:5, 1:5]
# ? dt_debug['m_prices_e'     ][0:5, 1:5]
# ? dt_debug['m_prices_x'     ][0:5, 1:5]
# ? dt_debug['e_st_t'         ][0:5, 1:5]
# ? dt_debug['drift'          ][0:5, 0:5]

# TODO: 
# $ Revisar correlacion mov de largo y de corto
# $ Simular todas las commodities
# $ Simular 2023-2050 por meses con eje x en fechas

# %% plot dt_debug

_ = plot_results_summary_area(pd.DataFrame(dt_debug['m_prices_e' ]), 'm_prices_e'  + ' - Schwartz Smith motion.', True)
_ = plot_results_summary_area(pd.DataFrame(dt_debug['m_prices_x' ]), 'm_prices_x'  + ' - Schwartz Smith motion.', True)
_ = plot_results_summary_area(pd.DataFrame(np.exp(dt_debug['m_prices_e' ])), 'exp(m_prices_e)'  + ' - Schwartz Smith motion.', True)
_ = plot_results_summary_area(pd.DataFrame(np.exp(dt_debug['m_prices_x' ])), 'exp(m_prices_x)'  + ' - Schwartz Smith motion.', True)
_ = plot_results_summary_area(pd.DataFrame(dt_debug['e_st_t'     ]), 'e_st_t'      + ' - Schwartz Smith motion.', True)
# _ = plot_results_summary_area(pd.DataFrame(dt_debug['drift'      ]), 'drift'       + ' - Schwartz Smith motion.', True)


# %% Sch-Smith Matrix Sim using matrix state representation
'''
def sim_sch_smith_mat(psi, chol, df: pd.DataFrame, b_log=False, b_use_rands=True):
    """
    X ~ efecto aleatorio de corto plazo: Ornstein-Uhlembeck
    E ~ efecto aleatorio de largo plazo: Browniano geometrico
    """
    
    # region <Read SchSm params>
    k       = psi['k']
    # Mov. corto plazo
    sigmax  = psi['sigmax']
    lambdax = psi['lambdax']
    # Mov. largo plazo
    mu      = psi['mu']
    sigmae  = psi['sigmae']
    rnmu    = psi['rnmu']  # FIXME parameter not used
    pxe     = psi['pxe']
    dt      = psi['dt']
    e0      = psi['e0']
    x0      = psi['x0']
    m_prices_ref = df.values.copy()
    (num_periods, num_scn) = m_prices_ref.shape
    # endregion
    
    # THE TRANSITION EQUATION ##################################################
    # S&S NOTATION: x(t) = c + G*x(t-1) + w(t)        w~N(0,W)    Equation (14)
    # NEW NOTATION: a(t) = c + T*a(t-1) + R(t)*n(t)   n~N(0,Q)
    # "new" = "old"
    #     T = G
    #     a = x
    #  w(t) = R(t) * n(t)
    
    # c is a {m x 1} Vector
    # T is a {m x m} Matrix
    # c = np.array([[0], [mu*dt]])
    c = np.atleast_2d(np.array([0, mu * dt])).T
    T = np.array([[np.exp(-k * dt), 0], [0, 1]])

    # Defining Q = var[n(t)] and R
    xx = (1 - np.exp(-2 * k * dt)) * (sigmax**2) / (2 * k)
    xy = (1 - np.exp(   - k * dt)) * pxe * sigmax * sigmae / k
    yx = (1 - np.exp(   - k * dt)) * pxe * sigmax * sigmae / k
    yy = (sigmae**2) * dt
    Q = np.array([[xx, xy], [yx, yy]])
    R = np.eye(2)

'''
print(f"Import libraries {plt.rcParams['figure.figsize']}")

# %% # TODO: NEXT  
# + Ornstein-uhlembeck debería coincidir con el SchSmith con parametrizacion oportuna
# + Idealmente que Schwartz-Smith llame al movimiento browniano y al Ornstein-uhlembeck

# Mathematical way to set number for alpha.  
# Entender paper fit schwartz-smith.  
#  - Meta
#  - Arimas?
#
# Plot all models together (rand - alphas - brownian mov.)
#  - Distribution plots
#  - Conic temporal plots
#
# Advanced:
# Cambiar granularidad? + volatilidad por meses / dia semana / horas

pd_read_params = dict(sep=',', encoding='cp1252', decimal='.',
                      skiprows=2, header=[0], index_col=[0], )

df_rand_mdls   = pd.read_csv(os.path.join(PY_DIR,'data/mst_SCG1.csv'), **pd_read_params).fillna(0)
df_rand_params = pd.read_csv(os.path.join(PY_DIR,'data/mst_SCG2.csv'), **pd_read_params).fillna(0)
df_chol        = pd.read_csv(os.path.join(PY_DIR,'data/mst_SCG3.csv'), **pd_read_params).fillna(0)
display(df_rand_mdls  )
display(df_rand_params)
display(df_chol       )


# %% END
