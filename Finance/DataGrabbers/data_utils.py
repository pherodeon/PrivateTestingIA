
# %% Libraries
import os
import pandas as pd

# %% Classes
class OutDataManager:
    
    def __init__(self, # data_dir: str, temp_dir: str, 
                 bOverwrite: bool = True, 
                 pd_write_kwargs: dict[str,str]=None):
        # self.data_dir = data_dir
        # self.temp_dir = temp_dir
        self.bOverwrite = bOverwrite
        if pd_write_kwargs is None:
            pd_write_kwargs = dict(decimal='.', encoding='cp1252', sep=';')
        self.pd_write_kwargs = pd_write_kwargs
    
    def write_csv(self, s_file_out: str, df: pd.DataFrame):
        if not os.path.isfile(s_file_out):
            df.to_csv(s_file_out, **self.pd_write_kwargs)
    
    # def check_time(self, s_file_out)
    