@echo off
cd /d C:\Users\Saro\Documents\secshot-python
git init -b main
git remote remove origin 2>nul
git remote add origin https://github.com/CyberSaroel/secshot-python.git
git add -A
git -c user.name=CyberSaroel -c user.email=sarobagmanyan@gmail.com commit -m "SecShot Python: adaptive UI without scrollbars, MIT license, PyInstaller spec"
git --no-pager log --oneline -2
git --no-pager status --short
