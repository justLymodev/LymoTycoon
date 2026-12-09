# LYMO: From Room to Moon — Made by Lymo

## Структура
```
main.py              точка входа (ПК, .exe, Android)
Lymo_Tycoon.py       сама игра
assets/brand/        логотип КОМПАНИИ Lymo (lymo_logo.png — исходник; карточка на сером градиенте создаётся скриптом)
assets/icon/         иконка ИГРЫ (пиксель-арт ракета над Луной, рисуется кодом в tools/make_icons.py)
tools/make_icons.py  пересоздаёт все иконки и карточку логотипа
pc/                  сборка под Windows / Linux / macOS (PyInstaller)
android/res/         иконки и заставка для Android
buildozer.spec       сборка APK (Android)
```
Логотип компании: заменить `assets/brand/lymo_logo.png` (прозрачный PNG) и запустить `python tools/make_icons.py`.
Иконка игры: правится в функции `game_art()` в `tools/make_icons.py`, либо положите свои `game_icon_256.png` / `game_icon.ico`.

## Запуск из исходников (ПК)
```
pip install pygame-ce
python main.py
```
Горячие клавиши: Esc/P пауза, F11 полный экран, 1-6 выбор гаджета, C код, E в инвентарь, B ускорить, R починить, G гости, T команда, M звук.

## Сборка под ПК
- **Windows:** двойной клик по `pc\build_windows.bat` → `dist\LymoTycoon.exe` (один файл, иконка игры).
- **Linux / macOS:** `./pc/build_linux_mac.sh` → `dist/LymoTycoon`.
Сборка делается на той же ОС, под которую нужен файл (кросс-сборки у PyInstaller нет).
Из .exe сохранения лежат в `%APPDATA%\LymoTycoon` (Linux: `~/.local/share/LymoTycoon`, macOS: `~/Library/Application Support/LymoTycoon`).

## Сборка под Android (заготовка)
Нужен **Linux или WSL2**. Версии важны, pygame на Android капризный:
```
sudo apt install -y openjdk-17-jdk git zip unzip autoconf libtool pkg-config zlib1g-dev libffi-dev libssl-dev
python3.11 -m venv venv && source venv/bin/activate    # именно Python 3.11
pip install buildozer "cython<3"
buildozer android debug                                  # APK появится в папке bin/
```
Первый запуск качает SDK/NDK и идёт долго. Если APK падает при старте: `adb logcat | grep -i python`.
В игре уже учтено для Android: полноэкранный режим, 30 FPS, кнопка «Назад» = пауза, автопауза и сохранение при сворачивании, ввод имени через экранную клавиатуру, сохранения в приватной папке приложения.
Если сборка pygame не пойдёт, запасные пути: `pygame-ce` + buildozer или Kivy/веб-версия через `pygbag`.
