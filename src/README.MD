Para executar rodar no terminal

venv

venv\Scripts\activate

pip install -r requirements.txt

pip install pyinstaller

venv\Scripts\activate

pyinstaller --noconfirm --clean --onefile --console --paths . --collect-submodules src --name "CG_TP1_debug" --distpath dist\windows --workpath build\windows --specpath build\windows main.py

.\dist\windows\CG_TP1_debug.exe
