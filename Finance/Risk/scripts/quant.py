
# %% Libraries
import numpy as np
import pandas as pd

# %% pandas.api.typing.ExponentialMovingWindow

df = pd.DataFrame(np.random.randn(10,1))
ewm_df = df.ewm(com=0.5).mean()
ewm_df

# %%
help(df.ewm)

# %% Moving average
sma = df.rolling(3).mean()
sma

# %% NO FUNCIONA
# pip install --trusted-host pypi.org --trusted-host pypi.python.org --trusted-host files.pythonhosted.org pykalman
from pykalman import KalmanFilter

kf = KalmanFilter(
    transition_matrices=[[1, 1],[0, 1]],
    observation_matrices=[[0.1, 0.5], [-0.3, 0.0]],   
)
measurements = np.asarray([[1, 1], [0, 0], [0, 1]])
kf = kf.em(measurements, n_iter=5)
filtered_state_means, filtered_state_covariances = kf.filter(measurements)
filtered_state_means

# %%
from scipy.signal import butter, freqs
b, a = butter(4, 100, 'low', analog=True)
w, h = freqs(b, a)


# %% gaussian filter
from scipy.ndimage import gaussian_filter
import numpy as np

a = np.arange(50, step=2).reshape((5,5))
gf = gaussian_filter(a, sigma=1)
gf


# %%  median filter
from scipy.signal import medfilt
fit = medfilt([2,6,5,4,0,3,5,7,9,2,0,1], 5)
fit

# %%
help(medfilt)

# %%
# import pywt
# cA, cD = pywt.dwt([1,2,3,4], 'db1')

# %% savgol_filter 
from scipy.signal import savgol_filter

x = np.array([2,2,5,2,1,0,1,4,9])
filtered = savgol_filter(x, 5, 2)
filtered

# %%
help(savgol_filter)

# %% fft
from scipy.fft import fft, ifft

x = np.array([1.0,2.0,1.0,-1.0, 1.5])
y = fft(x)
y

# %%
