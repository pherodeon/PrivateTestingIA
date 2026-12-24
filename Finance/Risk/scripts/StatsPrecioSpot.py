#!/usr/bin/env python
# coding: utf-8

# # Analisis del precio spot
# 
# NEXT:
# 
# Contrastar con precios de las commodities a ver si se puede entender que paso en 2009.
# 
# Aunque sean pocos, ajustar datos a distribucion de probabilidad.

# In[1]:


import numpy as np
import glob
import os
import pandas as pd
import matplotlib.pyplot as plt

# import matplotlib_defaults
import statsmodels.api as sm
plt.rc('figure', figsize=(20.0, 10.0))


# In[2]:


# %% PARAMS
DATA_PATH = os.path.expanduser('~') + '/CE/DATA/ESP/omie-files/marginalpdbc/'
PD_READ_OMIE_PARAMS = {'sep': ';', 'encoding': 'cp1252', 'skiprows': [0]}  # 'thousands': '.', 'decimal': ',',
PD_WRITE_PARAMS = {'sep': ';', 'encoding': 'cp1252', 'decimal': '.'}


# In[3]:


def percentile(n):
    def percentile_(x):
        return np.percentile(x, n)

    percentile_.__name__ = 'percentile_%s' % n
    return percentile_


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


# In[6]:


li_funs = ['mean', 'std', 'min', 'max', percentile(5), percentile(10), percentile(90), percentile(95)]
df_omie_y = df_omie.reset_index().groupby(['y'])['ES'].agg(li_funs)


# In[7]:


df_omie_y.plot();


# In[8]:


plt.plot(df_omie_y);


# In[9]:


df_omie_y.index = df_omie_y.index.astype(int)
df_omie_y_flt = df_omie_y[df_omie_y.index >=2011]


# In[10]:


df_omie_y_flt['mean'].std()


# In[24]:


df_omie_y_flt['mean']


# In[25]:


df_omie_y_flt['mean'].mean()


# In[11]:


plt.plot(df_omie_y_flt);


# # ARIMA

# ## Functions

# In[12]:


def get_trend_components(data, period, b_plot=True):
    res = sm.tsa.seasonal_decompose(data, period=period)  #
    if b_plot:
        fig = res.plot()
        fig.set_figheight(8)
        fig.set_figwidth(15)

        # TODO: plot using matplotlib instead of plot fun inside res
        # fig, (ax1, ax2, ax3, ax4) = plt.subplots(4, 1, figsize=(20, 15))
        # plt.plot(data, ax=ax1)
        # plt.plot(res.trend, ax=ax2)
        # plt.plot(res.seasonal, ax=ax3)
        # plt.plot(res.resid, ax=ax4)
        # plt.plot

    return res


def custom_autocorrelation_figure(data, **kwargs):
    data = data.dropna()
    sm.graphics.tsa.plot_acf(data.values.squeeze(), **kwargs)
    plt.title('ACF ')


def custom_partial_correlation_figure(data, **kwargs):
    data = data.dropna()
    sm.graphics.tsa.plot_pacf(data, **kwargs)
    plt.title('PACF')


def custom_acf_pacf_figure(data, **kwargs):
    # v_lags = np.arange(1, max_lags)
    data = data.dropna()
    
    # fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, 5))
    # plt.sca(ax1)
    custom_autocorrelation_figure(data, **kwargs)
    # plt.sca(ax2)
    custom_partial_correlation_figure(data, **kwargs)
    # plt.show(block=False)

def add_freq(idx, freq=None):
    """Add a frequency attribute to idx, through inference or directly.

    Returns a copy.  If `freq` is None, it is inferred.
    """

    idx = idx.copy()
    if freq is None:
        if idx.freq is None:
            freq = pd.infer_freq(idx)
        else:
            return idx
    idx.freq = pd.tseries.frequencies.to_offset(freq)
    if idx.freq is None:
        raise AttributeError('no discernible frequency found to `idx`.  Specify'
                             ' a frequency string with `freq`.')
    return idx


# ## Analysis

# In[13]:


# custom_acf_pacf_figure(df_omie['ES'], lags=20)


# In[14]:


custom_acf_pacf_figure(df_omie_y['mean'], lags=5)


# ## ARIMA

# In[15]:


from statsmodels.tsa.arima.model import ARIMA

def fit_arima(s_series, order):
    model = ARIMA(s_series, order=order)
    model_fit = model.fit()
    print(model_fit.summary())
    # line plot of residuals
    residuals = pd.DataFrame(model_fit.resid)
    residuals.plot()
    plt.show()
    # density plot of residuals
    residuals.plot(kind='kde')
    plt.show()
    # summary stats of residuals
    print(residuals.describe())
fit_arima(df_omie_y['mean'], (1,0,0))


# In[16]:


fit_arima(df_omie_y_flt['mean'], (1,0,0))


# In[17]:


# https://machinelearningmastery.com/arima-for-time-series-forecasting-with-python/
# 


# ## Seasonality

# In[18]:


df_omie_dt = df_omie.reset_index()
df_omie_dt = df_omie_dt.rename(columns=dict(y='year', m='month', d='day', h='hour'))
df_omie_dt['date'] = pd.to_datetime(df_omie_dt[['year', 'month', 'day', 'hour']], format='%Y/%m/%d h')
df_omie_dt.set_index(['date'], inplace=True)
df_omie_dt.index


# In[19]:


# df_omie_dt.index.freq = 'H'
# print(add_freq(df_omie_dt.index, freq='H'))


# In[20]:


# No hay manera de añadir frecuencia al datetimeYndex para poder usar esta funcion...
df_omie_last = df_omie.reset_index()
df_omie_last['year'] = df_omie_last['y'].astype(int)
df_omie_last = df_omie_last.loc[df_omie_last['year'].astype(int)>2018,:]
# df_omie_last
get_trend_components(df_omie_last['ES'], 1)


# In[21]:


# get_trend_components(df_omie_y['mean'], 1)


# In[22]:


# df_omie_y


# # END

# In[23]:


print('''NEXT: 
Add 2020 to data
fix get_trend_components:
https://towardsdatascience.com/time-series-decomposition-and-statsmodels-parameters-69e54d035453
https://machinelearningmastery.com/decompose-time-series-data-trend-seasonality/
''')

