


# %% Libraries
import numpy as np
import pandas as pd
import logging
log = logging.getLogger()

# %% Models
def kalman_estimation(y, psi_in, matur, dt, a0, P0, N, n_obs, locked_parameters, dt_save):

    psi = np.atleast_2d(psi_in).T  # sco manda como input un vector fila
    # % Extracting initial parameter values from initial psi ###################
    k       = psi[1-1, 0]
    sigmax  = psi[2-1, 0]
    lambdax = psi[3-1, 0]
    mu      = psi[4-1, 0]
    sigmae  = psi[5-1, 0]
    rnmu    = psi[6-1, 0]
    pxe     = psi[7-1, 0]

    n_lock = 1  # ! len(locked_parameters)
    n_psi = len(psi)  # number of params + addendums
    
    # if sum(locked_parameters) == 0:
    #     k       = psi[1-1, 0]
    #     sigmax  = psi[2-1, 0]
    #     lambdax = psi[3-1, 0]
    #     mu      = psi[4-1, 0]
    #     sigmae  = psi[5-1, 0]
    #     rnmu    = psi[6-1, 0]
    #     pxe     = psi[7-1, 0]
    #     
    #     s = np.zeros((1, n_psi - 7))
    #     for i in range(len(s)):
    #         s[0, i] = psi[i+7]
    # else:
    s_rows = n_psi - 7 + n_lock
    s = np.zeros((1, s_rows))
    j = 1
    for i in range(s_rows):
        if abs(i+1-locked_parameters) != 0:
            s[0, i] = psi[6 + j]
            j += 1

    # Problem sizes
    m = len(a0)  # a0.shape[0] # Number of state variables (number of rows in a0)
    # N: number of contracts
    # n_obs: number of observations
    
    ####################################################################################################################
    # THE TRANSITION EQUATION ##########################################################################################
    ####################################################################################################################
    # S&S NOTATION: x(t)=c+G*x(t-1)+w(t)        w~N(0,W)    Equation (14)
    # NEW NOTATION: a(t)=c+T*a(t-1)+R(t)*n(t)   n~N(0,Q)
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

    ############################################################################
    # THE MEASUREMENT EQUATION #################################################
    ############################################################################
    # S&S NOTATION: y(t)=d(t)+F(t)'x(t)+v(t)    v~N(0,V) Equation (15)
    # NEW NOTATION: y(t)=d(t)+Z(t)a(t)+e(t)     e~N(0,H)
    # "new" = "old"
    #     Z = F'
    #     a = x
    
    # d is a {N x 1} Vector
    # Z is a {N x m} Matrix
    d = np.zeros((N, 1))
    Z = np.zeros((N, m))
    for i in range(N):
        p1 = (1 - np.exp(-2 * k * matur[i])) * (sigmax**2)/(2*k)
        p2 = (sigmae**2) * matur[i]
        p3 = 2 * (1 - np.exp(-k *  matur[i])) * pxe * sigmax * sigmae / k
        d[i, 1-1] = rnmu * matur[i] - (1-np.exp(-k * matur[i])) * lambdax / k + 0.5 * (p1 + p2 + p3)
        Z[i, 1-1] = np.exp(-k * matur[i])
        Z[i, 2-1] = 1

    # Measurment errors Var-Cov Matrix: Cov[e(t)] = H
    H = np.diagflat(s)

    # RUNNING THE KALMAN FILTER ###############################################
    dt_save_aux = dict()
    if dt_save is not None:
        dt_save['save_ytt_1']      = np.zeros((n_obs, N))
        dt_save['save_vtt']        = np.zeros((n_obs, N))
        dt_save['save_vt']         = np.zeros((n_obs, N))
        dt_save['save_att_1']      = np.zeros((n_obs, m))
        dt_save['save_att']        = np.zeros((n_obs, m))
        dt_save['save_dFtt_1']     = np.zeros((n_obs, 1))
        dt_save['save_vFv']        = np.zeros((n_obs, 1))
        dt_save['save_log_Lt']     = np.zeros((n_obs, 1))
        dt_save['save_Ptt_1']      = np.zeros((n_obs, m*m))
        dt_save['save_Ptt']        = np.zeros((n_obs, m*m))
        dt_save['save_Ftt_1']      = np.zeros((n_obs, N*N))
    # Required for LogL calculation
    dt_save_aux['save_dFtt_1'] = np.zeros((n_obs, 1))
    dt_save_aux['save_vFv']    = np.zeros((n_obs, 1))
    
    Ptt = P0
    att = np.atleast_2d(a0).T

    # Running the kalman filter for t = 1,...,nobs
    for t in range(n_obs):
        Ptt_1   = np.matmul(np.matmul(T, Ptt), T.T) + np.matmul(np.matmul(R, Q), R.T)
        Ftt_1   = np.matmul(np.matmul(Z, Ptt_1), Z.T) + H
        dFtt_1  = np.linalg.det(Ftt_1)
        
        # Ptt_1_test = [Ptt_1(1,1) 0; 0 Ptt_1(2,2)];
        # Ftt_1_test   = Z*Ptt_1_test*Z'+H;
        # dFtt_1_test  = det(Ftt_1_test);

        att_1   = np.matmul(T, att) + c
        yt      = np.atleast_2d(y[t, :]).T
        ytt_1   = np.matmul(Z, att_1) + d
        vt      = yt - ytt_1
        # vt      = np.atleast_2d(vt).T

        try:
            Ftt_1_inv = np.linalg.inv(Ftt_1)
        except Exception:
            print('wait here')  # ! Ftt-1 Becomes not-invertible for t=1... <<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<
        
        # att = att_1 + Ptt_1 * Z.T * np.linalg.inv(Ftt_1) * vt
        # Ptt = Ptt_1 - Ptt_1 * Z.T * np.linalg.inv(Ftt_1) * Z * Ptt_1
        aux_mat = np.matmul(np.matmul(Ptt_1, Z.T),  Ftt_1_inv)
        att = att_1 + np.matmul(aux_mat, vt)
        Ptt = Ptt_1 - np.matmul(np.matmul(aux_mat, Z), Ptt_1)

        # ytt = Z * att_2 + d
        ytt = np.matmul(Z, att) + d
        vtt = yt - ytt

        # 
        dt_save_aux['save_dFtt_1'][t, :] = dFtt_1
        dt_save_aux['save_vFv'][t, :] = np.matmul(np.matmul(vt.T, np.linalg.inv(Ftt_1)), vt)
        if dt_save is not None:
            # dt_save['save_ytt_1'  ][t, :] = ytt_1.T
            dt_save['save_vtt'      ][t, :] = vtt.T
            dt_save['save_vt'       ][t, :] = vt.T
            # dt_save['save_att_1'  ][t, :] = att_1.T
            dt_save['save_att'      ][t, :] = att.T
            dt_save['save_Ptt_1'    ][t, :] = [Ptt_1[0, 0], Ptt_1[0, 1], Ptt_1[1, 0], Ptt_1[1, 1]]
            dt_save['save_Ptt'      ][t, :] =   [Ptt[0, 0],   Ptt[0, 1],   Ptt[1, 0],   Ptt[1, 1]]
            # dt_save['save_Ftt_1'  ][t,:] = [Ftt_1(1,1), Ftt_1(1,2), Ftt_1(1,3), Ftt_1(1,4), Ftt_1(1,5), Ftt_1(2,1), Ftt_1(2,2), Ftt_1(2,3), Ftt_1(2,4), Ftt_1(2,5), Ftt_1(3,1), Ftt_1(3,2), Ftt_1(3,3), Ftt_1(3,4), Ftt_1(3,5), Ftt_1(4,1), Ftt_1(4,2), Ftt_1(4,3), Ftt_1(4,4), Ftt_1(5,5), Ftt_1(5,1), Ftt_1(5,2), Ftt_1(5,3), Ftt_1(5,4), Ftt_1(5,5)];
            # dt_save['save_dFtt_1' ][t,:] = dFtt_1_test;
            # dt_save['save_vFv'    ][t,:] = vt'*inv(Ftt_1_test)*vt;
            dt_save['save_dFtt_1'   ][t, :] = dFtt_1
            # dt_save['save_vFv'    ][t, :] = vt.T * np.linalg.inv(Ftt_1) * vt
            dt_save['save_vFv'      ][t, :] = dt_save_aux['save_vFv'][t, :]
        
        # print('I need a breakpoint here')
                
    logL = (-(N * n_obs / 2) * np.log(2 * np.pi) 
            - 0.5 * np.sum(np.log(dt_save_aux['save_dFtt_1'])) 
            - 0.5 * sum(dt_save_aux['save_vFv']))
    # logL = -(N*nobs/2)*log(2*pi)-0.5*sum(save_vFv);
    # logL = sum(diag(save_vt'*save_vt));
    log_L = -logL

    return log_L

class SchSmithMdl:
    def __init__(self, psi, chol) -> None:
        self.k       = psi['k']
        self.sigmax  = psi['sigmax']
        self.lambdax = psi['lambdax']
        self.mu      = psi['mu']
        self.sigmae  = psi['sigmae']
        self.rnmu    = psi['rnmu']
        self.pxe     = psi['pxe']
        self.dt      = psi['dt']
        self.chol    = chol
        
    def simulate(self, df: pd.DataFrame, e0: float, x0: float) -> pd.DataFrame:
        # region <SchSm params>
        k       = self.k
        sigmax  = self.sigmax
        lambdax = self.lambdax
        mu      = self.mu
        sigmae  = self.sigmae
        rnmu    = self.rnmu
        pxe     = self.pxe
        dt      = self.dt
        
        m_prices_ref = df.values.copy()
        (num_periods, num_scn) = m_prices_ref.shape
        # endregion
        
        # region <prealloc>
        # loop starts in t=1. First value of series is without randomness. First scenario is not "randomized"
        m_prices    = np.zeros((num_periods, num_scn))
        m_prices_e  = np.zeros((num_periods, num_scn))
        m_prices_x  = np.zeros((num_periods, num_scn))
        m_prices[0, :] = m_prices_ref[0, :]  # first period is left untouched
        m_prices[:, 0] = m_prices_ref[:, 0]  # first series is left untouched
        m_prices_e[0, :] = e0
        m_prices_x[0, :] = x0
        # endregion
        
        # region <Drift>
        drift       = np.zeros((num_periods, num_scn))
        # drift       = np.ones((num_periods, num_scn))
        # for t in range(1, num_periods):
        #     idx = (m_prices_ref[t - 1, :] != 0) & (m_prices_ref[t, :] != 0)
        #     drift[t, idx] = m_prices_ref[t, idx] / m_prices_ref[t - 1, idx]
        # drift = np.log(drift)
        for t in range(1, num_periods):
            e_ln = np.exp((-k * t) * x0 + e0 + mu * t)
            var_st = ((1 - np.exp(2*k*t))*(sigmax**2)/(2*k) 
                      + t*sigmae**2 
                      + 2*(1-np.exp(-k*t))*((pxe*sigmax*sigmae)/(k)))
            e_st = np.exp(e_ln) + 0.5 * var_st
            drift[t, :] = m_prices_ref[t, :] + e_st[t]
        # endregion
        
        # region <cholesky> # FIXME: apply cholesky_transformation to [rand_matrix_chi, rand_matrix_xi]
        # ! chol    = self.chol
        rand_matrix_e = np.random.normal(0, 1, (num_periods, num_scn - 1))
        rand_matrix_x = np.random.normal(0, 1, (num_periods, num_scn - 1))
        # endregion
        
        # region <price simulation>
        for t in range(1, num_periods):
            
            m_prices_x[t, 1:] = (
                m_prices_x[t - 1, 1:] 
                + (- k * m_prices_x[t - 1, 1:] -lambdax) * dt
                + sigmax * rand_matrix_x[t, :] * np.sqrt(dt))
            
            m_prices_e[t, 1:] = (
                m_prices_e[t - 1, 1:] 
                + mu * dt
                + sigmae * rand_matrix_e[t, :] * np.sqrt(dt))
            
            
            m_prices[t, 1:] = (np.exp(m_prices_e[t, 1:] + m_prices_x[t, 1:]) + drift[t, :]) 
        # endregion
        
        # m_prices[m_prices < 0] = 0  # Prices cannot be below zero.
        df_out = pd.DataFrame(m_prices).set_index(df.index)

        return df_out

def cholesky_transformation(target_correlation_matrix, random_matrix):

    # eigen_vals, eigen_vectors = np.linalg.eig(target_correlation_matrix)
    # if determinant of (target_correlation_matrix) < 0  # correlation matrix not valid!
    # Cholesky factorization
    lower_correlation_matrix = np.linalg.cholesky(target_correlation_matrix)
    
    # Transformation
    # TODO: try to remove .transpose() operations here
    correlated_random_matrix = np.matmul( # [comms by comms] X [comms by scenario] = [comms by scenario]
        lower_correlation_matrix,  # [comms by comms]
        random_matrix.transpose()  # [scenario by comms].T = [comms by scenario]
        ).transpose()  # [comms by scenario].T = [scenario by comms]

    return correlated_random_matrix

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


# %%
if __name__ == '__main__':
    np.random.seed(20170624)

    # random numbers config
    config = dict(
        sigma = 5,
        num_scn = 2000,  # 2000 500
        num_periods_long = 10, # years to consider
        avg_price = 50,
        NUM_SERIES = 3,  # for multi-commodity brownian motion
        SERIES_TYPE = 'constant', # constant, linear, sin_wave
    )
    sigma_log = np.log(config['sigma'])/config['avg_price']