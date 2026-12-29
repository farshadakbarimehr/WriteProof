@echo off
set "ROOT_DIR=%~dp0.."
pushd "%ROOT_DIR%"
python -m venv --clear "%ROOT_DIR%\.venv-build"
call "%ROOT_DIR%\.venv-build\Scripts\activate.bat"
pip install -r "%ROOT_DIR%\requirements.txt"
pyinstaller --noconfirm --clean "%ROOT_DIR%\packaging\windows.spec"
popd
echo Output: dist\WriteProof.exe

