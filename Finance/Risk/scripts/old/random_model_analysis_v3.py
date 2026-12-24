#!/usr/bin/env python
# coding: utf-8

# # Init

# In[1]:


import datetime as dt
import glob
import matplotlib.pyplot as plt
import numpy as np
import os
import pandas as pd
import seaborn as sns
import statsmodels.api as sm


# In[2]:


np.random.seed(20170624)
plt.rc('figure', figsize=(20.0, 10.0))

# random numbers config
config = dict(
    sigma = 5,
    num_scn = 2000,  # 2000 500
    num_periods_long = 10, # years to consider
    avg_price = 50,
    NUM_SERIES = 3,  # for multi-commodity brownian motion
    SERIES_TYPE = 'constant', # constant, linear, sin_wave
)


# ## Synthetic series

# In[3]:


# Generate synthetic df of price for testing
# TODO: replace by a real price scenario!!!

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
s_ref_price


# ## Synthetic matrix for random processes

# In[4]:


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
            m_prices_y[year,:] = m_prices_y_ref[year,:] + 10 * year - 20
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
df_prices_y


# In[5]:


curr_ax = df_prices_y[list(range(0,10))].plot()


# ## plotting functions

# In[6]:


def percentile(n):
    def percentile_(x):
        return np.percentile(x, n)

    percentile_.__name__ = 'percentile_%s' % n
    return percentile_

def plot_results_summary(df, title, plot_ref=False):
    percentiles = [10, 50, 90]
    # df_summary = df_out[0]
    df_summary = pd.DataFrame()
    for prc in percentiles:
        df_summary.loc[:, f'p{prc}'] = df.quantile(prc / 100, axis=1)
        
    if plot_ref:
        df_summary = df.iloc[:,0].to_frame().join(df_summary)
        df_summary = df_summary.rename({0: 'ref.'}, axis=1)
        
    ax = plot_scenarios(df_summary, title, plot_ref)
    
    return df_summary, ax

def plot_results_summary_area(df, title, plot_ref=False, color='green'):
    percentiles = [10, 30, 50, 70, 90]
    # df_summary = df_out[0]
    df_summary = pd.DataFrame()
    for prc in percentiles:
        df_summary.loc[:, f'p{prc}'] = df.quantile(prc / 100, axis=1)
        
    if plot_ref:
        df_summary = df.iloc[:,0].to_frame().join(df_summary)
        df_summary = df_summary.rename({0: 'ref.'}, axis=1)
    
    # ax = plt.subplot(111)
    # ax.plot(df_summary['ref.'], linewidth=2, style='--', color='k', legend=False)
    # # ax.fill_between(df_summary.index.values, 
    # #                  df_summary['p10'].values, 
    # #                  df_summary['p90'].values, color=color, alpha=0.2)
    # ax.fill_between(df_summary['p10'], df_summary['p90'], color=color, alpha=0.2)
    # ax.set_title(title)
    # ax.legend()
    # ax.grid()
    plt.plot(df_summary['ref.'], '--', linewidth=2, color='k')
    plt.fill_between(df_summary.index.values, df_summary['p10'].values, df_summary['p90'].values, color=color, alpha=0.2)
    plt.fill_between(df_summary.index.values, df_summary['p30'].values, df_summary['p70'].values, color=color, alpha=0.2)
    plt.title(title)
    # plt.legend()
    plt.grid()
    return df_summary

def plot_scenarios(df, title, plot_ref=False):
    fig, ax = plt.subplots()
    df.iloc[:,1:].plot(ax=ax, legend=False)
    if plot_ref:
        df.iloc[:,0].plot(ax=ax, linewidth=2, style='--', color='k', legend=False)
    ax.set_title(title)
    ax.legend()
    ax.grid()    
    plt.show(block=False)
    
    return ax

def plotter(df_plot, curr_title, num_scn=10):
    mean_all_years = df_plot.mean(axis=0)
    print(f'Global std for all years: {mean_all_years.std()}')
    std_all_years = df_plot.std(axis=1)
    print(std_all_years)
    li_scn = [i for i in range(0, num_scn)]
    plot_scenarios(df_plot.iloc[:, li_scn], curr_title, True)
    plot_results_summary(df_plot, curr_title, True)
    plot_results_summary_area(df_plot, curr_title, True)

# Price series resampled
def resample_and_plotter(df_plot, s_resample, curr_title, num_scn=10):
    df_plot_r = df_plot.resample(s_resample).mean()
    plotter(df_plot_r, curr_title, num_scn)


# # Problema

# In[7]:


test_m_aleat_long = config['sigma'] * np.random.normal(0, 1, (config['num_periods_long'], config['num_scn']))
test_m_aleat_long.shape


# In[8]:


test_m_aleat_long.std(axis=1)


# In[9]:


test_mean_all_years = test_m_aleat_long.mean(axis=0)
test_mean_all_years.std()


# Al considerar varios años, la varianza se reduce con el tiempo. Esto tiene sentido, pero quizás habría que considerar otros modelos que incorporen algo de dinámica entre años.

# # Launch model

# ## Current long model

# In[10]:


# Equivalent to from src.random_model import _random_long_term_model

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


# In[11]:


df_prices_y_curr_long_model = _random_long_term_model(s_ref_price, config['num_scn'], sigma=config['sigma'], b_geom=False)
df_prices_y_curr_long_model


# In[12]:


curr_title = 'Normal sampling by years'
# df_prices_m = df_prices_model.resample('M').mean()
# df, ax = plot_results_summary(df_prices_m, 'Summary by month')
# plotter(df_prices_model, 'M', curr_title)
resample_and_plotter(df_prices_y_curr_long_model, 'Y', curr_title)


# ## Normal by years

# In[13]:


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
plotter(df_prices_y_normal_by_y, 'motion by years')
print(df_prices_y_normal_by_y.std().mean())


# ## Mov. Browniano - lineal

# In[15]:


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
plotter(df_prices_y_brown_motion, 'brown_motion')
print(df_prices_y_brown_motion.std().mean())


# El browniano se abre demasiado

# ## Mov. Browniano - lineal - multi-comm

# In[16]:


def cholesky_transformation(target_correlation_matrix, random_matrix):

    # eigen_vals, eigen_vectors = np.linalg.eig(target_correlation_matrix)
    # if determinant of (target_correlation_matrix) < 0 #correlation matrix not valid!
    # Cholesky factorization
    lower_correlation_matrix = np.linalg.cholesky(target_correlation_matrix)
    
    # Transformation
    correlated_random_matrix = np.matmul(lower_correlation_matrix, random_matrix.transpose()).transpose()

    return correlated_random_matrix

def create_correlation_mat(n_dat, outside_corr=0.5):
    target_correlation_matrix = np.identity(n_dat, dtype = float)
    for i in range(0,n_dat):
        for j in range(i+1,n_dat):
            target_correlation_matrix[i,j] = outside_corr
            target_correlation_matrix[j,i] = outside_corr
    return target_correlation_matrix




# In[17]:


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
        simulation[0,:]=0
        df = pd.DataFrame(simulation[:,0] * sigma)
        df.rename(columns={0: i}, inplace=True)
        li_dfs.append(df)
    df_full = pd.concat(li_dfs, axis=1)
    df_brown = df_full.cumsum()
    df_brown = df_brown + df_prices_y
    
    return df_brown

df_prices_y_brown_multi_comm = multi_comm_sim(config)
plotter(df_prices_y_brown_multi_comm, 'brown_motion with internal multi-comm sim')
print(df_prices_y_brown_multi_comm.std().mean())


# Como era de esperar, sale lo mismo

# ## Mov. Browniano - log-normal

# In[18]:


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
plotter(df_prices_y_log_brown_motion, 'new code brown motion log-normal')


# In[19]:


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
plotter(df_prices_y_log_brown_motion_old, 'current brown motion log-normal')


# ## Ornstein uhlembeck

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

# In[20]:


df_prices_y


# In[21]:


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

# For debug:
curr_alpha = 1
df_test = ornstein_uhlembeck_process(df_prices_y, config['sigma'], curr_alpha)
plotter(df_test, f'Ornstein-uhlembeck motion alpha={curr_alpha}')


# In[ ]:


# def _prev_short_term_model(df_ref_price, sigma=0.2, alpha=0.5, b_geom=False, b_drift=True):
# def _random_short_term_model(df_ref_price, sigma=0.2, alpha=0.5, b_geom=False, b_drift=True):
#     """Randomness is modelled hourly by a Ornstein-Uhlembeck process.
# 
#     A random walk ~N(0,sigma) with reversion to mean (alpha).
#     
#     if b_geom=True use sigma=0.2
#     """
#     print(alpha)
#     m_prices_long = df_ref_price.values
#     (num_periods, num_scn) = m_prices_long.shape
#     
#     s_ref_price = df_ref_price.iloc[:, 0]
#     m_ref_price = s_ref_price.values
# 
#     m_aleat_short = np.random.normal(0, 1, (num_periods, num_scn - 1))
#     
#     drift = np.zeros((num_periods, 1))
#     if b_drift:
#         for t in range(1, num_periods):
#             drift[t] = m_ref_price[t]-m_ref_price[t-1]
#     
#     m_prices = np.zeros((num_periods, num_scn))
#     m_prices[:, 0] = m_ref_price  # First path = reference path
#     m_prices[0, :] = m_ref_price[0]  # First value of series is without randomness
#     for t in range(1, num_periods):
#         if b_geom:
#             motion = sigma * m_aleat_short[t, :] * m_prices[t - 1, 1:]
#         else:
#             motion = sigma * m_aleat_short[t, :]
#         m_prices[t, 1:] = \
#             m_prices[t - 1, 1:] \


# In[ ]:


#         
# 
#     m_prices[m_prices < 0] = 0  # Prices, for the moment, cannot be below zero
#     df_out = pd.DataFrame(m_prices).set_index(s_ref_price.index)
#     # print(m_prices)
#     return df_out


# In[ ]:


# directo desde el nb antiguo
# def _random_short_term_model(df_ref_price, sigma=0.2, alpha=0.5, b_geom=False):
#     """Randomness is modelled hourly by a Ornstein-Uhlembeck process.
# 
#     A random walk ~N(0,sigma) with reversion to mean (alpha).
#     
#     if b_geom=True use sigma=0.2
#     """
#     m_prices_long = df_ref_price.values
# 
#     s_ref_price = df_ref_price.iloc[:, 0]
#     m_ref_price = s_ref_price.values
#     (num_periods, num_scn) = m_prices_long.shape
# 
#     m_aleat_short = np.random.normal(0, 1, (num_periods, num_scn - 1))
# 
#     m_prices = np.zeros((num_periods, num_scn))
#     m_prices[:, 0] = m_ref_price  # First path = reference path
#     m_prices[0, :] = m_ref_price[0]  # First value of series is without randomness
#     for t in range(1, num_periods):
#         if b_geom:
#             motion = sigma * m_aleat_short[t, :] * m_prices[t - 1, 1:]
#         else:
#             motion = sigma * m_aleat_short[t, :]
#         m_prices[t, 1:] = m_prices[t - 1, 1:] + motion \
#                           + alpha * (m_prices_long[t - 1, 1:] - m_prices[t - 1, 1:])
# 
#     m_prices[m_prices < 0] = 0  # Prices, for the moment, cannot be below zero
# 
#     return pd.DataFrame(m_prices).set_index(s_ref_price.index)


# In[23]:


def _random_short_term_model(df_in, sigma=0.2, alpha=0.5):
    # df_out = _prev_short_term_model(df_in, sigma=sigma, alpha=alpha)
    df_out = ornstein_uhlembeck_process(df_in, sigma, alpha)
    
    return df_out

# For debug:
# curr_alpha = 1
df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=1)
plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={1}')


# ### Caso base Alpha = 0.5

# In[24]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=0.5)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion alpha=0.5')


# ### Sensibilidades: alpha = 1

# In[25]:


curr_alpha = 1
df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')


# ### Sensibilidades: alpha = 0.7

# In[26]:


curr_alpha = 0.7
df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')


# ### Sensibilidades: alpha = 0.5

# In[27]:


curr_alpha = 0.5
df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')


# ### Sensibilidades: alpha = 0.3

# In[29]:


curr_alpha = 0.3
df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')


# ### Sensibilidades: alpha = 0.15

# In[30]:


curr_alpha = 0.15
df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=curr_alpha)
plotter(df_orstein_y, f'Ornstein-uhlembeck motion. alpha={curr_alpha}')


# ### Sensibilidades: alpha = 0.1

# In[31]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=0.1)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion. alpha=0.1')


# ### Sensibilidades: alpha = 0

# In[32]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=config['sigma'], alpha=0)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion. alpha=0')


# In[33]:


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
df_sweep_or_uh = sweep_ornstein_uhlbembeck_alpha(config)
df_sweep_or_uh.style.background_gradient(cmap='viridis') # , axis=1
#df_results


# # END

# TODO: NEXT  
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
# 
