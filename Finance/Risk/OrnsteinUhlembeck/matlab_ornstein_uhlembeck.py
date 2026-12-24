"""
Daniel Charlebois - January 2011 - MATLAB v7.11 (R2010b)
Exact numerical solution and plots of the Ornstein-Uhlenbeck (OU) process
and its time integral - calculation and plotting of the probability
density function (pdf) of the OU process is also performed.

mod by arosso
"""
import matplotlib.pyplot as plt
import numpy as np
# import pandas as pd

# %% parameters
t_start = 0          # simulation start time
t_end = 400          # simuation end time
dt = 0.01            # time step
tau = 0.1            # relaxation time
c = 1                # diffusion constant
x0 = 0               # initial value for stochastic variable x
mu = 0               # mean of stochatic process x
y0 = 0               # initial value for integral x 
start_dist = -2.0    # start of OU pdf 
end_dist = 2.0       # end of OU pdf

T = range(t_start, t_end+1, dt) # time

# %% compute x and y
x = np.zeros((len(T),1))
y = np.zeros((len(T),1))
i = 0
x[0] = x0 
y[0] = y0
for t in range(t_start+dt, t_end, dt):
   i = i + 1 
   r1 = np.randn(1)
   r2 = np.randn(1)
   x[i] = x[i-1] * np.exp(-dt / tau) + np.sqrt((c*tau*0.5)*(1-(np.exp(-dt/tau))^2))*r1
   y[i] = (y[i-1] + x[i-1] * tau * (1 - np.exp(-dt/tau)) 
            + np.sqrt((c*tau^3*(dt/tau-2*(1-np.exp(-dt/tau)) + 0.5*(1-np.exp(-2*dt/tau))))-((0.5*c*tau^2)*(1-np.exp(-dt/tau))^2)^2/((c*tau/2)*(1-np.exp(-2*dt/tau)))) 
                * r2+((0.5*c*tau^2)*(1-np.exp(-dt/tau))^2)
                / (np.sqrt((c*tau/2)*(1-(np.exp(-dt/tau))^2)))*r1)


# %% pdf for OU process
# k = 0 j = start_dist:dt:end_dist
# for l=start_dist:dt:end_dist
#     k = k + 1
#     p(k) = sqrt((1/tau)/(pi*c))*exp(-(1/tau)*(l-mu)^2/(c)) 
# end
# 
# # plots
# figure
# subplot(3,1,1)
# plot(T,x,'k-')
# xlabel('time')
# ylabel('x')
# subplot(3,1,2)
# plot(T,y,'k-')
# xlabel('time')
# ylabel('y')
# subplot(3,1,3)
# hold on
# histnorm(x,60)
# plot(j,p,'r-')
# xlabel('x')
# ylabel('probability')
# hold off