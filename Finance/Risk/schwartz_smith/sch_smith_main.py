# %% Libraries
from IPython.display import display
import numpy as np
import os
import pandas as pd
import scipy.optimize as sco
import sys
import time
import matplotlib.pyplot as plt
import seaborn as sns
from sch_smith import kalman_estimation
PY_DIR = os.path.dirname(os.path.realpath(__file__))

# region <Matplotlib>
FONT_SIZE = 20
sns.set_theme(rc={'figure.figsize': (16, 9)})
plt.rcParams.update({
    'axes.labelsize': FONT_SIZE-2,
    'legend.fontsize': FONT_SIZE, 
    'axes.titlesize': FONT_SIZE+2, 
    'xtick.labelsize': FONT_SIZE-2, 
    'ytick.labelsize': FONT_SIZE-2, })
# endregion


# %% Read Data
pd_read_kwargs = dict(decimal='.', encoding='utf-8', sep=';')
s_file_in = os.path.join(PY_DIR, 'data.csv')
df = pd.read_csv(s_file_in, header=None, **pd_read_kwargs)
display(df)

# %% Params
data = df.values                           # Specify which variable that contains data for estimation (Column1 = Spot, Column2 = Future(Shortest Maturity)...) 
include_spot_in_estimation = 0             # [0 = No, 1 = Yes (Include the first column of Spot data in estimation)]
Num_Contracts = 5                          # # of future contracts in data to use
matur = [1/12, 5/12, 9/12, 13/12, 17/12]   # Maturities of included contracts
frequency = 1                              # [1 = all observations in data variables are considered, 2 = every second observation is considered, ...] (This data is weekly .. so frequency = 1 -> weekly frequency. 
dt = 7/360                                 # Time step size (Since weekly data) to get parameters on per year basis.
start_obs = 0                              # Start at first observation in data.
end_obs = 268                              # End at last observation in data.

# The standard errors are obtained from the hessian. However, since the model estimates the parameters 
# so that the one or a couple of futures contracts are matched with close to zero measurement errors, 
# leading to that the measurement error covariance matrix (usually) is positive semi-defined.
# --> Matlab error: Warning: Matrix is close to singular or badly scaled. Results may be inaccurate.
#
# To be able to invert the hessian and obtain standard errors the following
# ad hoc approach can be used:
#  - Once it is known which of the future contracts is matched with close to zero measurement errors 
# the estimation can be redone with the corresponding elements in measurement error covariance matrix 
# restricted to zero and thus excluded from the estimation. In this way measurement error covariance matrix 
# is positive defined and invertible.
locked_parameters = 4  # [ 0 = No parameter locked,
                       #   1 to ... = Forces a measurement error parameter to be Zero]
                       # OBS: This data requiers locked_parameters = 4
                                        
# SELECT INITIAL VALUES
#    NOTE: These initial values have to be changed manually in order to find a Global Maximum Log-Likelihood Score
k       = 2
sigmax  = 0.2
lambdax = 0.2
mu      = 0.02
sigmae  = 0.2
rnmu    = 0.02
pxe     = 0.2
s_guess = 0.01
initial_statevector = [0, 3.1307]           # Initial state vector m(t)=E[xtet] 
initial_dist = np.array([[0.01, 0.01], [0.01, 0.01]])   # Initial covariance matrix for the state variables C(t)=cov[xt,et]


# %% Prepar data

# ADJUSTING DATA ACCORDING TO INPUTS %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
data_SelectedPeriod = data[start_obs:end_obs, :]
(num_obs, num_series) = data_SelectedPeriod.shape  # size(data_SelectedPeriod, 1)
if frequency != 1:
    new_num_obs = int(np.floor((num_obs-1)/frequency))
    data_SelectedPeriod_SelectedFrequency = np.zeros((new_num_obs, num_series))
    data_SelectedPeriod_SelectedFrequency[0, :] = data_SelectedPeriod[0, :]
    for t in range(0, new_num_obs+1):
        data_SelectedPeriod_SelectedFrequency[t+1, :] = data_SelectedPeriod[(t*frequency)+1, :]
else:
    data_SelectedPeriod_SelectedFrequency = data_SelectedPeriod

St = data_SelectedPeriod_SelectedFrequency[:, 0]
if include_spot_in_estimation == 1:
    y  = data_SelectedPeriod_SelectedFrequency[:, 0:Num_Contracts]
else:
    y  = data_SelectedPeriod_SelectedFrequency[:, 1:Num_Contracts+1]

# y is a {nobs x N} Matrix, N = number of future contracts, nobs = number of observations
n_obs, N = y.shape

# FIXME no tiene sentido shape(int). 
# !Parece que en versiones previas locked_parameters era un vector
num_locked_parameters = 1  # locked_parameters.shape[0]


# %% Optimizing the parameters with the Kalman filter & MLE  # ! <<<<<<<<<<<<<<<
prev_time = time.time()

dt_save = dict()

# Placeholders & Variable def.
# global save_att save_vtt save_vt  save_dFtt_1 save_vFv save_Ptt_1 save_Ftt_1 save_Ptt
lnL_scores = np.zeros((3, 1))
boundary = np.inf  # Inf


# Running the estimation for The S&S 2 factor model and two benchmark
# models (The GBM model and the Ornstein-Uhlenbeck model).
for model in [1]:  # range(1, 3+1):  # [1 = The S&S 2 factor model, 2 = The GBM modell, 3 = The Ornstein-Uhlenbeck model.]
    # if model == 1:  # The S&S 2 factor model
    if num_locked_parameters == 0:

        psi = np.zeros((7 + N, 1))
        psi[0:7, 0] = [k, sigmax, lambdax, mu, sigmae, rnmu, pxe]  #'
        psi[7:, 0] = s_guess

        lb = np.zeros((7 + N, 1))
        lb[0:7, 0] = [0, 0, -boundary, -boundary, 0, -boundary, -1]  # '
        lb[7:, 0] = 0.0000001

        ub = np.zeros((7 + N, 1))
        ub[0:7, 0] = [boundary, boundary, boundary, boundary, boundary, boundary, 1]  #'
        ub[7:, 0] = boundary
    else:
        psi = np.zeros((7 + N-num_locked_parameters, 1))
        psi[0:7, 0] = [k, sigmax, lambdax, mu, sigmae, rnmu, pxe]  # ';
        psi[7:, 0] = s_guess

        lb = np.zeros((7 + N-num_locked_parameters, 1))
        lb[0:7, 0] = [0, 0, -boundary, -boundary, 0, -boundary, -1]  # ';
        lb[7:, 0] = 0.0000001

        ub = np.zeros((7 + N - num_locked_parameters, 1))
        ub[0:7, 0] = [boundary, boundary, boundary, boundary, boundary, boundary, 1]  # ';
        ub[7:, 0] = boundary

    a0 = initial_statevector
    P0 = initial_dist
    
    # if model == 2:  # The GBM model
    #     locked_parameters[1:, 0] = 0
    #
    #     psi = np.zeros((7 + N, 1))
    #     psi[0:7, 0]  = [k, sigmax, lambdax, mu, sigmae, rnmu, pxe]  # '
    #     psi[7:, 0] = s_guess
    #
    #     psi = np.zeros((7 + N, 1))
    #     lb[0:7, 0] = [0, 0, 0, -boundary, 0, -boundary, -1]  # '
    #     lb[7:, 0] = 0
    #
    #     ub = np.zeros((7 + N, 1))
    #     ub[0:7, 0] = [0.0001, 0, 0, boundary, boundary, boundary, 1]  # '
    #     ub[7:, 0] = boundary
    #
    #     a0 = [0, initial_statevector[0] + initial_statevector[1]] # '
    #     P0 = [[0, 0], [0, initial_dist[1, 1]]]
    
    # if model == 3: # The Ornstein-Uhlenbeck model:
    #     locked_parameters[1:, 0] = 0
    #     
    #     psi = np.zeros((7 + N, 1))
    #     psi[0:7, 0] = [k, sigmax, lambdax, mu, sigmae, rnmu, pxe]  # ';
    #     psi[7:, 0] = s_guess
    #     
    #     lb = np.zeros((7 + N, 1))
    #     lb[0:7, 0] = [0, 0, -boundary, 0, 0, 0, -1]  # ';
    #     lb[7:, 0] = 0
    #         
    #     ub = np.zeros((7 + N, 1))
    #     ub[0:7, 0] = [5, boundary, boundary, 0, 0, 0, 1]  # ';
    #     ub[7:, 0] = boundary
    #     
    #     a0 = [initial_statevector[1, 1], np.mean(ss_att[0:, 0])] # '
    #     P0 = [[initial_dist(1, 1), 0], [0, 0]]
        
    # # Running estimation #####################################################
    # options = optimset('Algorithm', 'interior-point', 'Display', 'off')  # interior-point active-set
    # MaxlnL_Kalman = @(psi) Kalman_Estimation(y, psi, matur, dt, a0, P0, N, nobs, locked_parameters);
    # MaxlnL_Kalman = lambda x: kalman_estimation(y, x, matur, dt, a0, P0, N, nobs, locked_parameters)
    
    # [psi_optimized, log_L, exitflag, output, lambda, grad, hessian] = ...
    #     fmincon(MaxlnL_Kalman, psi, [], [],[], [], lb, ub, [], options);
    
    # C
    x0 = psi.T  # sco manda como input un vector fila
    bounds = list(zip(list(lb), list(ub)))  # bounds = list(zip(lb.tolist(), ub.tolist()))
    start_point = kalman_estimation(y, x0, matur, dt, a0, P0, N, n_obs, locked_parameters, None)
    print(start_point)
    
  
    x1 = x0
    # x1[0, 0:11] = [
    #     1.5,    # k
    #     0.3216, # sigmax
    #     0.3398, # lambdax        
    #     0.0277, # mu
    #     0.1631, # sigmae
    #     0.0087, # rnmu
    #     0.4301, # pxe
    #     0.0018, 0, 0, 0]
    x1 = np.array([
       [1.50195620e+00], # k
       [3.21576011e-01], # sigmax
       [3.39842864e-01], # lambdax
       [2.76824166e-02], # mu
       [1.63084609e-01], # sigmae
       [8.68306608e-03], # rnmu
       [4.30056674e-01], # pxe
       [1.82831165e-03], 
       [2.87758624e-05],
       [1.07572680e-05],
       # [0.00000000e+00],
       [1.53439021e-05]]).T
    ref_point = kalman_estimation(y, x1, matur, dt, a0, P0, N, n_obs, locked_parameters, None)
    print(ref_point)  # -4038.8494 vs -3218.45156353
    # sth is still not correct.....
    
    # https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html#scipy.optimize.minimize
    # Como no se ha especificado metodo, parece que por defecto usa el L_BFGS
    # https://en.wikipedia.org/wiki/Limited-memory_BFGS
    li_methods = [
        # 'Nelder-Mead',
        # 'Powell',
        # 'CG',
        # 'BFGS',
        'Newton-CG',
        # 'L-BFGS-B',
        # 'TNC', 
        # 'COBYLA', 
        # 'SLSQP', 
        # 'trust-constr',
        # 'dogleg', 
        # 'trust-ncg',
        # 'trust-exact',
        # 'trust-krylov',
    ]
    dt_res = dict()
    for method in li_methods:
        res = sco.minimize(
            lambda x: kalman_estimation(y, x, matur, dt, a0, P0, N, n_obs, locked_parameters, dt_save),
            x0, bounds=bounds)
        print(res)
        dt_res[method] = res
    psi_optimized = res['x']
    log_L = res['fun']
    grad = res['jac']  # grad 
    inv_hess = res['hess_inv'].todense()
    # inv_hess.shape
    # hessian = np.linalg.inv(inv_hess)  # esto es computacionalmente costoso
    
    
    '''
    Optimo de referencia: [-4038.84946485]
        # 1.5, 0.3216, 0.3398, 0.0277, 0.1631, 0.0087, 0.4301, 0.0018, 0, 0, 0
    
    L-BFGS-B (~45s)
        fun: -3962.6235238381023
        x: array([1.94605570e+00, 3.83318714e-01, 2.29766831e-01, 1.72804461e-02,
                  1.64064332e-01, 1.56199856e-03, 2.10093474e-01, 1.84213133e-03,
                  1.00000000e-07, 1.55979937e-05, 2.37226473e-05])
    # Newton-CG (48.51s)
        fun: -3962.6235238381023
        x: array([1.94605570e+00, 3.83318714e-01, 2.29766831e-01, 1.72804461e-02,
                  1.64064332e-01, 1.56199856e-03, 2.10093474e-01, 1.84213133e-03,
                  1.00000000e-07, 1.55979937e-05, 2.37226473e-05])
    '''
    
    # # Saving estimation output
    # lnL_scores(model, 1) = -log_L;
    #
    # if model == 1:
    ss_att    = dt_save['save_att']
    ss_vtt    = dt_save['save_vtt']
    ss_vt     = dt_save['save_vt']
    ss_dFtt_1 = dt_save['save_dFtt_1']
    ss_vFv    = dt_save['save_vFv']
    ss_Ptt_1  = dt_save['save_Ptt_1']
    ss_Ftt_1  = dt_save['save_Ftt_1']
    ss_Ptt    = dt_save['save_Ptt']
    #
    #     if sum(locked_parameters) == 0
    #          ss_psi_estimate = [psi_optimized(1:7,1);sqrt(psi_optimized(8:end,1))];
    #          ss_SE = np.sqrt(diag(inv(hessian)));
    #     else
    #         prel_SE = np.sqrt(diag(inv(hessian)));
    #         prel_ss_psi_estimate = zeros(size(psi,1)+size(locked_parameters,1),1);
    #         ss_SE = np.zeros(size(psi,1)+size(locked_parameters,1),1);
    #         j = 1
    #         for i = 1:size(prel_ss_psi_estimate,1)
    #              if all(abs(i-(locked_parameters+7))) == 1
    #                  prel_ss_psi_estimate(i,1) = psi_optimized(j,1);
    #                  ss_SE(i,1) = prel_SE(j,1);
    #                  j = j+1;
    #              else:
    #                  prel_ss_psi_estimate(i,1) = 0;
    #                  ss_SE(i,1) = 0;
    #
    #
    #         ss_psi_estimate = [prel_ss_psi_estimate(1:7,1);sqrt(prel_ss_psi_estimate(8:end,1))];
    #
    # if model == 2:
    #     gbm_att = save_att
    #     gbm_vtt = save_vtt
    #     gbm_psi_estimate = [psi_optimized(1:7,1);sqrt(psi_optimized(8:end,1))];
    #
    # if model == 3:
    #     ou_att = save_att
    #     ou_vtt = save_vtt
    #     ou_psi_estimate = [psi_optimized(1:7,1);sqrt(psi_optimized(8:end,1))];

elapsed_time = time.time() - prev_time
print(f'Schwartz smith calibration elapsed time: {elapsed_time:0.02f}')

# %%

# %%
import scipy.io
s_path = r"D:\DATA_OTROS\SchSmith\KalmanIter_v3"
dt_iter = dict()
for i_iter in range(1, 769):
    data_iter = scipy.io.loadmat(os.path.join(s_path, f'kalman_first_iteration_{i_iter}.mat'))
    dt_iter[i_iter] = data_iter

# %%
li_check = np.random.choice(a=769, size=12, replace=False)
for i_iter in li_check:
    x1 = np.atleast_2d(dt_iter[i_iter]['psi']).T
    ref_point = kalman_estimation(y, x1, matur, dt, a0, P0, N, n_obs, locked_parameters, None)
    display(ref_point)  # -4038.8494 vs -3218.45156353
    display(dt_iter[i_iter]['log_L'])


# %% Calculating/outputing key statistics
#  
# % Output
# ss_psi_estimate
# ss_SE
# gbm_psi_estimate
# ou_psi_estimate
# 
# % S&S Model fit 
# ss_Mean_Error = mean(ss_vtt)'
# ss_Std_of_Error = std(ss_vtt)'
# ss_MAE = mean(abs(ss_vtt))'
# 
# % GBM Model fit 
# GBM_Mean_Error = mean(gbm_vtt)'
# GBM_Std_of_Error = std(gbm_vtt)'
# GBM_MAE = mean(abs(gbm_vtt))'
# 
# % OU Model fit 
# OU_Mean_Error = mean(ou_vtt)'
# OU_Std_of_Error = std(ou_vtt)'
# OU_MAE = mean(abs(ou_vtt))'
# 
# % Performance
# lnL_scores
# 
# LR_SSvsGBM = -2*(lnL_scores(2,1)-lnL_scores(1,1))
# p_value_SSvsGBM = 1-chi2cdf(LR_SSvsGBM, 2) %(Value, DF)
# 
# LR_SSvsOU = -2*(lnL_scores(3,1)-lnL_scores(1,1))
# p_value_OU = 1-chi2cdf(LR_SSvsOU, 3) %(Value, DF)


# %% Outputing Graph

# %%
# fig, (ax1, ax2, ax3) = plt.subplots(nrows=3, ncols=1)
fig, ax1 = plt.subplots(nrows=1, ncols=1)

ax1.plot(np.exp(St), 'k', label='Observed Price')  # ,'linewidth',1)
ax1.plot(np.exp(ss_att[:, 0] + ss_att[:, 1]), label='Estimated Price') # ,'r','linewidth',1)
ax1.plot(np.exp(ss_att[:, 1]), label='Equilibrium Price')  # ,'b','linewidth',1
ax1.legend()
ax1.set_title('Schwartz-Smith 2-factor model')

# ax2.plot(np.exp(St), 'k', label='Observed Price')  # ,'linewidth',1)
# ax2.plot(np.exp(gbm_att(:,1) + gbm_att(:,2)), '--r', label='Estimated Price')  #, 'linewidth',1)
# ax2.plot(np.exp(gbm_att(:,2)), 'b', label=)'Equilibrium Price'  #,'linewidth',1)
# ax2.legend()
# ax2.set_title('geometric Brownian motion')

# ax3.plot(np.exp(St), 'k', label='Observed Price')  # ,'linewidth',1);
# ax3.plot(np.exp(ou_att(:,1) + ou_att(:,2)), label='Estimated Price')  #,'r','linewidth',1); 
# ax3.plot(np.exp(ou_att(:,2)), label='Equilibrium Price')  #,'b','linewidth',1);
# ax3.legend()
# ax3.set_title('Ornstein-Uhlenbeck')

# %% # TODO:
# + arreglar gestion de 'locked-params'
# + Entender por qué usa parametros adicionales a los que configuran el Schwartz-smith
# + Entender maturities y como combina varios precios
# + aislar algoritmo de calibracion para utilizar con otros precios
# + intentar usar el mismo algoritmo de optimizacion que matlab

# * IMP: hacer funcionar tambien la parte Ornstein Uhlembeck y browniano

# %% END

