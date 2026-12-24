# %%
import os
import scipy.io
from IPython.display import display
from sch_smith import kalman_estimation
PY_DIR = os.path.dirname(os.path.realpath(__file__))

# %%
mat = scipy.io.loadmat(os.path.join(PY_DIR, 'all_data.mat'))

display(mat['prel_ss_psi_estimate'])
display(mat['log_L'])


# %%
mat_1 = scipy.io.loadmat(os.path.join(PY_DIR, 'kalman_first_iteration_1.mat'))
display(mat['lb'])
display(mat['ub'])



# %%
s_path = r"D:\DATA_OTROS\SchSmith\KalmanIter_v3"
dt_iter = dict()
for i_iter in range(1, 268):
    data_iter = scipy.io.loadmat(os.path.join(s_path, f'kalman_first_iteration_{i_iter}.mat'))
    dt_iter[i_iter] = data_iter
    
# %%
i_iter = 267  # uno cualquiera
for k, v in dt_iter[i_iter].items():
    print(k)  #TODO: write to file instead?

# %%

# Kalman_Estimation(y, psi, matur, dt, a0, P0, N, nobs, locked_parameters)
i_iter = 267
display(dt_iter[i_iter]['log_L'])
display(dt_iter[i_iter]['matur'])
display(dt_iter[i_iter]['psi'])
display(dt_iter[i_iter]['dt'])
display(dt_iter[i_iter]['a0'])
display(dt_iter[i_iter]['P0'])
display(dt_iter[i_iter]['N'])
display(dt_iter[i_iter]['nobs'])
display(dt_iter[i_iter]['locked_parameters'])

# y  = dt_iter[i_iter]['y']
# psi = dt_iter[i_iter]['psi']
# matur = dt_iter[i_iter]['matur']
# kalman_estimation

# %%
