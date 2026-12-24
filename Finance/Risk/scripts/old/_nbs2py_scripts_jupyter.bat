@echo off
set dir_bat=%~dp0

set py_dir="%USERPROFILE%\Miniconda3\Scripts\"
:: set py_dir="C:\ProgramData\Anaconda3\Scripts\"
:: set py_dir="%USERPROFILE%\Anaconda3\Scripts\"
:: set py_dir="%SystemDrive%%HOMEPATH%\Anaconda3\Scripts\"
cd %py_dir%

:: for %%I in ("%dir_bat%*.ipynb") do echo %%I
:: for %%I in ("%dir_bat%*.ipynb") do call ipython3.exe nbconvert --to script %dir_bat%%%I.ipynb

:: call ipython3.exe nbconvert --to script "%dir_bat%*.ipynb"
call jupyter.exe nbconvert --to script "%dir_bat%*.ipynb"

pause