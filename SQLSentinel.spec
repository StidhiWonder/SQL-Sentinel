from PyInstaller.utils.hooks import collect_all

# Συμπεριλαμβάνονται τα θέματα, οι γραμματοσειρές και οι πόροι του CustomTkinter.
datas, binaries, hiddenimports = collect_all('customtkinter')
a = Analysis(['launcher.py'], pathex=[], binaries=binaries, datas=datas + [('sql_sentinel/assets', 'sql_sentinel/assets')],
             hiddenimports=hiddenimports + ['pyodbc'], hookspath=[], excludes=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='SQLSentinel', console=True, icon='sql_sentinel/assets/logo.ico')
coll = COLLECT(exe, a.binaries, a.datas, name='SQLSentinel')
