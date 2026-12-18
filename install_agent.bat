@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ===== تثبيت برنامج جهاز القارئ - EduFlow =====

set "PY=py -3"
%PY% --version >nul 2>nul || set "PY=python"
%PY% --version >nul 2>nul || (
  echo بايثون غير مثبت. نزّله من python.org وفعّل خيار Add Python to PATH ثم أعد التشغيل.
  pause
  exit /b 1
)

echo - تثبيت المكتبات...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo فشل تثبيت المكتبات. تأكد من الإنترنت.
  pause
  exit /b 1
)

if not exist agent.env (
  copy agent.env.example agent.env >nul
  echo - عدّل الإعدادات: SERVER_URL و DEVICE_KEY و READER_KEY ثم احفظ وأغلق الملف.
  notepad agent.env
)

echo - إضافة التشغيل التلقائي عند تسجيل الدخول إلى ويندوز...
schtasks /Create /TN "EduFlowReaderAgent" /TR "\"%~dp0run_agent.bat\"" /SC ONLOGON /F >nul
if errorlevel 1 (
  echo تعذّر إنشاء المهمة. شغّل هذا الملف بخيار "Run as administrator".
) else (
  echo تم. سيعمل البرنامج تلقائياً في المرة القادمة.
)

echo.
echo للتجربة الآن بنافذة ظاهرة تعرض كل مسحة:  %PY% reader_agent.py
pause
