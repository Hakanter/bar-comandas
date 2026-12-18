@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Iniciando o sistema de mesas e comandas...
echo No computador: http://localhost:8080
echo Nos celulares dos garcons: use o IP deste computador (rode ipconfig) na porta 8080
echo Para encerrar, feche esta janela ou aperte Ctrl+C.
echo.
python app.py
if errorlevel 1 (
  echo.
  echo O comando "python" nao funcionou. Tentando "py"...
  py app.py
)
echo.
echo O sistema parou. Se apareceu algum erro acima, tire uma foto e envie.
pause
