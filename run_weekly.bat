@echo off
cd /d "%~dp0"
echo ===== %date% %time% ===== >> reports\run_log.txt
python run_report.py >> reports\run_log.txt 2>&1
