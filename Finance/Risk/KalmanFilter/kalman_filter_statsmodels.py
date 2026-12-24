# %% Libraries
import datetime as dt
from IPython.display import display
import pandas as pd
import numpy as np
# source https://stats.stackexchange.com/questions/401507/statsmodels-kalman-filter-simple-equivalent-to-pykalman-set-up-partly-answered
import statsmodels as sm
import statsmodels.tsa
import statsmodels.tsa.statespace
import statsmodels.tsa.statespace.mlemodel

# %% Create a hidden state to be observed -----------------------------------------
def brownian_motion(T = 1, N = 100, mu = 0.1, sigma = 0.1, S0 = 20):
    dt = float(T)/N
    t = np.linspace(0, T, N)
    W = np.random.standard_normal(size = N)
    W = np.cumsum(W)*np.sqrt(dt) # standard brownian motion
    X = (mu-0.5*sigma**2)*t + sigma*W
    S = S0*np.exp(X) # geometric brownian motion
    return S

# strftime is to get rid of the nanosecond issue between pendulum 
# and pandas (taken from Stackoverflow som
dates = pd.date_range(dt.datetime.today().strftime("%Y-%m-%d %H:%M:%S %z"), periods=365, freq='d')
T = (dates.max()-dates.min()).days / 365
N = dates.size
start_value = 100
y = pd.Series(brownian_motion(T, N, sigma=0.1, S0=start_value), index=dates)
display(y)

# %% Simulate observations with noise
nb_obs = 8
stdevs = np.arange(nb_obs)*2+2

dobs = {}
for i in range(nb_obs):
    dobs[i] = y + np.random.normal(0, stdevs[i], y.shape[0])
obs = pd.DataFrame(dobs)
# display(obs)
dbm_obs={'BM': y, 'obs': obs}
brownian_and_obs = pd.concat([y, obs], axis=1)
brownian_and_obs.columns = ['BM'] + list(map(lambda s: 'obs' + str(s), range(nb_obs)))
display(brownian_and_obs)

# %%