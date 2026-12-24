#!/usr/bin/env python
# coding: utf-8

# TODO: NEXT
# 1) Check if ornstein-uhlembeck is correct
# 2) Try to fit a schwartz smith to historic data?
# Cambiar granularidad? + volatilidad por meses / dia semana / horas

# # Init

# In[1]:


import datetime as dt
import glob
import matplotlib.pyplot as plt
import numpy as np
import os
import pandas as pd


# In[2]:


plt.rc('figure', figsize=(20.0, 10.0))

# random numbers config
sigma = 5
num_scn = 2000
num_periods_long = 10 # years to consider
avg_price = 50
np.random.seed(20170624)
NUM_SERIES = 3  # for multi-commodity brownian motion

# OMIE precio spot params
DATA_PATH = os.path.expanduser('~') + '/CE/DATA/ESP/omie-files/marginalpdbc/'

PD_READ_OMIE_PARAMS = {'sep': ';', 'encoding': 'cp1252', 'skiprows': [0]}  # 'thousands': '.', 'decimal': ',',
PD_WRITE_PARAMS = {'sep': ';', 'encoding': 'cp1252', 'decimal': '.'}


# ## Local functions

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
df_ref_price['price'] = avg_price # Para este estudio todas las horas iguales
df_ref_price.set_index('datetime', inplace=True)
s_ref_price = df_ref_price['price']
s_ref_price


# ## Read omie

# In[4]:


def read_omie_market_file(s_file):
    li_cols = 'y,m,d,h,ES,PT'.split(',')
    dt_cols = {i: li_cols[i] for i in range(len(li_cols))}

    df = pd.read_csv(s_file, **PD_READ_OMIE_PARAMS, header=None, usecols=list(range(len(dt_cols))))
    df = df.rename(columns=dt_cols)
    # df = df.drop([6])
    # print(df.head())
    df = df[df['y'] != '*']
    df = df.set_index('y,m,d,h'.split(','))
    
    return df

read_omie_market_file(DATA_PATH + 'marginalpdbc_19990101.1')


# In[5]:


li_dfs = list()
li_fail = list()
li_files = glob.glob(DATA_PATH + 'marginalpdbc_*.1')
for i_file in li_files:
    try:
        curr_df = read_omie_market_file(i_file)
        li_dfs.append(curr_df)
    except:
        li_fail.append(i_file)
# TODO:
print(li_fail)
df_omie = pd.concat(li_dfs, axis=0)


# ## Correlated random numbers

# In[6]:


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




# ## Random processes

# In[7]:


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
        if b_geom:
            m_prices_long[idx_out, :] = m_prices_long[idx_out, :] * m_aleat_long[t, :]  # geom. approach
        else:
            m_prices_long[idx_out, :] = m_prices_long[idx_out, :] + m_aleat_long[t, :]  # linear approach
    # Cap prices to 0
    m_prices_long[m_prices_long < 0] = 0
    return pd.DataFrame(m_prices_long).set_index(s_ref.index)


# In[8]:


def _random_short_term_model(df_ref_price, sigma=0.2, alpha=0.5, b_geom=False):
    """Randomness is modelled hourly by a Ornstein-Uhlembeck process.

    A random walk ~N(0,sigma) with reversion to mean (alpha).
    
    if b_geom=True use sigma=0.2
    """
    m_prices_long = df_ref_price.values

    s_ref_price = df_ref_price.iloc[:, 0]
    m_ref_price = s_ref_price.values
    (num_periods, num_scn) = m_prices_long.shape

    m_aleat_short = np.random.normal(0, 1, (num_periods, num_scn - 1))

    m_prices = np.zeros((num_periods, num_scn))
    m_prices[:, 0] = m_ref_price  # First path = reference path
    m_prices[0, :] = m_ref_price[0]  # First value of series is without randomness
    for t in range(1, num_periods):
        if b_geom:
            motion = sigma * m_aleat_short[t, :] * m_prices[t - 1, 1:]
        else:
            motion = sigma * m_aleat_short[t, :]
        m_prices[t, 1:] = m_prices[t - 1, 1:] + motion \
                          + alpha * (m_prices_long[t - 1, 1:] - m_prices[t - 1, 1:])

    m_prices[m_prices < 0] = 0  # Prices, for the moment, cannot be below zero

    return pd.DataFrame(m_prices).set_index(s_ref_price.index)


# ## plotting functions

# In[9]:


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
    li_scn = [i for i in range(0, num_scn)]
    plot_scenarios(df_plot.iloc[:,li_scn], curr_title, True)
    plot_results_summary(df_plot, curr_title, True)
    plot_results_summary_area(df_plot, curr_title, True)
    mean_all_years = df_plot.mean(axis=0)
    print(f'Global std for all years: {mean_all_years.std()}')
    std_all_years = df_plot.std(axis=1)
    print(std_all_years)

# Price series resampled
def resample_and_plotter(df_plot, s_resample, curr_title, num_scn=10):
    df_plot = df_plot.resample(s_resample).mean()
    plotter(df_plot, curr_title, num_scn)


# ## Historic data

# In[10]:


df_omie_y = df_omie.reset_index().groupby(['y'])['ES'].agg(
    ['mean', 'std', 'min', 'max', percentile(5), percentile(10), percentile(90), percentile(95)])
ax = df_omie_y.plot()


# In[11]:


df_omie_y.index = df_omie_y.index.astype(int)
df_omie_y_flt = df_omie_y[df_omie_y.index >=2011]
ax = df_omie_y_flt.plot()


# In[12]:


df_omie_y_flt['mean'].std()


# In[13]:


df_omie_y_flt


# # Problema

# In[14]:


sigma = 5
num_periods_long = 10

m_aleat_long = sigma * np.random.normal(0, 1, (num_periods_long, num_scn))
m_aleat_long.shape


# In[15]:


m_aleat_long.std(axis=1)


# In[16]:


mean_all_years = m_aleat_long.mean(axis=0)
mean_all_years.std()


# Al considerar varios años, la varianza se reduce con el tiempo. Esto tiene sentido, pero quizás habría que considerar otros modelos que incorporen algo de dinámica entre años.

# # Launch model

# In[17]:


df_prices_model = _random_long_term_model(s_ref_price, num_scn, sigma=5, b_geom=False)
df_prices_model


# In[18]:


curr_title = 'Normal sampling by years'
# df_prices_m = df_prices_model.resample('M').mean()
# df, ax = plot_results_summary(df_prices_m, 'Summary by month')
# plotter(df_prices_model, 'M', curr_title)
resample_and_plotter(df_prices_model, 'Y', curr_title)


# ## Solucion "estandar" Mov. Browniano

# In[19]:


correlation_matrix = create_correlation_mat(NUM_SERIES)
li_dfs = []
df = pd.DataFrame(np.zeros((num_periods_long, 1)) * sigma)
li_dfs.append(df)
for i in range(1, num_scn):
    random_matrix = np.random.normal(size=[num_periods_long, 1])
    simulation = random_matrix
    df = pd.DataFrame(simulation[:,0] * sigma)
    df.rename(columns={0: i}, inplace=True)
    li_dfs.append(df)
df_full = pd.concat(li_dfs, axis=1)
df_brown = df_full.cumsum()
df_brown = df_brown + avg_price
plotter(df_brown, 'brown_motion')
print(df_brown.std().mean())


# El browniano se abre demasiado

# ## Mov. Browniano con varias comms???

# In[20]:


correlation_matrix = create_correlation_mat(NUM_SERIES)
li_dfs = []
df = pd.DataFrame(np.zeros((num_periods_long, 1)) * sigma)
li_dfs.append(df)
for i in range(1, num_scn):
    random_matrix = np.random.normal(size=[num_periods_long, NUM_SERIES])
    simulation = cholesky_transformation(correlation_matrix, random_matrix)
    df = pd.DataFrame(simulation[:,0] * sigma)
    df.rename(columns={0: i}, inplace=True)
    li_dfs.append(df)
df_full = pd.concat(li_dfs, axis=1)
df_brown = df_full.cumsum()
df_brown = df_brown + avg_price
plotter(df_brown, 'brown_motion with internal multi-comm sim')
print(df_brown.std().mean())


# Como era de esperar, sale lo mismo

# ## Ornstein uhlembeck

# In[21]:


# Short-term function expects a full table of prices
# m_prices_ref = np.tile(s_ref_price.values, (num_scn + 1, 1)).transpose()
# df_prices_ref = pd.DataFrame(m_prices_long)
# df_prices_ref


# In[22]:


# df_orstein = _random_short_term_model(df_prices_long, sigma=0.2, alpha=0.5)
# plotter(df_orstein, 'brown_motion with internal multi-comm sim')


# In[23]:


m_prices_y = np.ones((num_periods_long, num_scn)) * avg_price
# m_prices_y.shape
df_prices_y = pd.DataFrame(np.ones((num_periods_long, num_scn)) * avg_price)
df_prices_y


# In[24]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=sigma, alpha=0.5)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion')


# In[25]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=sigma, alpha=0.7)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion')


# In[26]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=sigma, alpha=0.3)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion')


# In[27]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=sigma, alpha=0)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion')


# In[28]:


df_orstein_y = _random_short_term_model(df_prices_y, sigma=sigma, alpha=1)
plotter(df_orstein_y, 'Ornstein-uhlembeck motion')


# In[ ]:





# In[ ]:





# In[ ]:




