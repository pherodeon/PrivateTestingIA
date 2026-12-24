#!/usr/bin/env python
# coding: utf-8

# In[1]:


import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# In[6]:


plt.rc('figure', figsize=(20.0, 10.0))

# random numbers config
np.random.seed(20170624)
config = dict(
    sigma = 5,
    num_scn = 2000,  # 2000 500
    num_periods_long = 10, # years to consider
    avg_price = 50,
    NUM_SERIES = 3, # for multi-commodity brownian motion
    SERIES_TYPE = 'constant', # constant, linear, sin_wave
)


# In[10]:


def get_price_series(config):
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
    
df_prices_y = get_price_series(config)
df_prices_y


# In[11]:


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


# In[13]:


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

