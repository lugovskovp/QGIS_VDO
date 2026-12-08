Данный проект является расширением для QGIS 3.40+ на Python 3.12+, среда настроена на использование C:\OSGeo4W\bin\python.exe.
Пути плагинов и модулей - в ./vscode/settings.json и @qgis.pth

При редактировании файлов настроек, старые строки не удаляй, а комментируй их.

# Ask mode (строго)
- Никогда не вызывай edit, write, bash
- Никогда не используй инструменты для изменения/записи файлов (edit, write, bash)


# Commit rules (обязательно)
- Перед отправкой ОБЯЗАТЕЛЬНО показать черновик для подтверждения
- Описание коммитов строго на русском языке
- Глаголы прошедшего времени и совершенного вида (добавил, изменил, перенёс)
- Префиксы: Angular Commit Message Conventions (feat, refactor, fix, test, docs)


# python
- вместо ```from PyQt5.``` использовать ```from qgis.PyQt.```

# Запуск тестов

## Окружение
- Использовать интерпретатор: `C:\OSGeo4W\bin\python3.exe` (у него есть PyQt5/qgis)
- Переменные из `.env`: `PYTHONPATH=C:\OSGeo4W\apps\qgis-ltr\python`, `PYTHONHOME=C:\OSGeo4W\apps\Python312`

## Команды

### PowerShell 5.1
```powershell
$env:PYTHONPATH="C:\OSGeo4W\apps\qgis-ltr\python"
$env:PYTHONHOME="C:\OSGeo4W\apps\Python312"
C:\OSGeo4W\bin\python.exe -m pytest -v tests/
```

### CMD
```cmd
set PYTHONPATH=C:\OSGeo4W\apps\qgis-ltr\python
set PYTHONHOME=C:\OSGeo4W\apps\Python312
C:\OSGeo4W\bin\python.exe -m pytest -v tests/
```

### VSCode
- Запуск через Test Explorer или команду `Python: Run pytest` — переменные подхватятся из `.env` автоматически.

## Конфигурация pytest
- `cachedir`: `.pytest_cache`
- `rootdir`: `c:\Work\QGIS_VDO`
- `configfile`: `pyproject.toml`



