#!/usr/bin/env python
# coding: utf-8

# In[7]:


import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# In[9]:


pd_read_params = dict(encoding='cp1252', sep=';', decimal='.')
S_DIR = r'C:/Users/AngelRossoMateo/CE/_GIT/modelo-evappa/'


# In[1]:


fig = plt.figure()
ax1 = fig.add_subplot(111)
ax2 = ax1.twiny()

X = np.linspace(0,1,1000)
Y = np.cos(X*20)

ax1.plot(X,Y)
ax1.set_xlabel(r"Original x-axis: $X$")

new_tick_locations = np.array([.2, .5, .9])

def tick_function(X):
    V = 1/(1+X)
    return ["%.3f" % z for z in V]

ax2.set_xlim(ax1.get_xlim())
ax2.set_xticks(new_tick_locations)
ax2.set_xticklabels(tick_function(new_tick_locations))
ax2.set_xlabel(r"Modified x-axis: $1/(1+X)$")
plt.show()


# In[23]:


def calculate_margin(x):
    energia_total = 88974
    ingreso_total = 75.80
    coste_coberturas = 50.2
    vol_cobertura = 26280 # MWh = 3 * 8760
    vol_abierto = energia_total - vol_cobertura
    
    margin = (energia_total * ingreso_total 
             - coste_coberturas * vol_cobertura 
             - x * vol_abierto)
    
    net_margin = margin / energia_total
    
    return net_margin


# In[11]:


df = pd.read_csv(S_DIR + '1 - perfil_2021_p_2018 - Año 2021 capt_merchant_filter.csv', **pd_read_params)
df


# In[37]:


fig = plt.figure(figsize=(10,6)) # 
ax1 = fig.add_subplot(111)
ax2 = ax1.twiny()

ax1.plot(df['x'],df['y'])
ax1.set_xlabel(r"Precio [€/MWh]")

x_ticks = ax1.get_xticks()

ax1.set_xlim((min(x_ticks), max(x_ticks)))
# lim = ax1.get_xlim()
# ax2_lim = (calculate_margin(lim[1]), calculate_margin(lim[0]))

ax2.set_xlim(ax1.get_xlim())
ax2.set_xticks(new_tick_locations)
tick_values = ['{:4.2f}'.format(i) for i in calculate_margin(new_tick_locations)]
ax2.set_xticklabels(tick_values)
ax2.set_xlabel(r"Margen [€/MWh]")
plt.grid()
plt.show()


# In[16]:


ax1.get_xticks()


# In[22]:


calculate_margin(new_tick_locations)


# In[28]:


'{:4.2f}'.format(20.1)


# In[33]:


lim = ax1.get_xlim()
(calculate_margin(lim[1]), calculate_margin(lim[0]))

