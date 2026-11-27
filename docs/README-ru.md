
<div align="center">
  <h1>Flarepick</h1>
</div>

**Flarepick** — инструмент для удобной организации фотографий в красивые галереи.

<img src="https://img.shields.io/badge/Python-3.14-blue">
<img src="https://img.shields.io/badge/PyQt6-GUI-green">

## ✨ Возможности

- 📂 **Просмотр папок** — открывайте папки с JPEG и PNG, просматривайте миниатюры и крупные превью, выделяйте несколько кадров.
- 🗂️ **Коллекции** — создавайте, переименовывайте и удаляйте коллекции, добавляйте и исключайте фотографии с сохранением оригиналов.
- 🏷️ **EXIF-метаданные** — просматривайте производителя и модель камеры, ISO, выдержку, диафрагму, фокусное расстояние и дату съёмки.
- 🚩 **Отбор и отклонение** — ставьте или снимайте отметки и фильтруйте фотографии в коллекции по статусу.
- 🖥️ **Десктопный интерфейс** — управляйте фотографиями через приложение на PyQt6.

## ⚙️ Технические характеристики

<p align="left">
  <img src="https://img.shields.io/badge/Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white">
  <img src="https://img.shields.io/badge/macOS-000000?style=for-the-badge&logo=apple&logoColor=white">
  <img src="https://img.shields.io/badge/Linux-FCC624?style=for-the-badge&logo=linux&logoColor=black">
</p>

### Установка

Для запуска *Flarepick* из исходного кода понадобится Python 3.14.

1. Клонируйте репозиторий.
2. Создайте виртуальное окружение и установите зависимости.
   ```bash
   python3.14 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

3. Запустите приложение.
   ```bash
   .venv/bin/python main.py
   ```

### Работа с фотографиями

Нажмите **Open Folder**, выделите один или несколько кадров и добавьте их через **Add to Collection**. В открытой коллекции можно добавить файлы кнопкой **Add Photos**. Кнопки **Previous** и **Next** переключают кадры. Клавиши **P**, **X** и **U** в рабочей области соответствуют **Pick**, **Reject** и **Unmark**.

### Хранение данных

Фотографии остаются в исходных папках. *Flarepick* сохраняет ссылки на файлы.

SQLite хранит коллекции, пути ко всем добавленным фотографиям и статус каждого кадра в коллекции. Если база `userdata/flarepick.sqlite3` уже есть, приложение продолжит её использовать. При новой установке база создаётся в каталоге данных приложения.

### Библиотеки

- PyQt6 — графический интерфейс.
- sqlite3 — база данных.
- Pillow — чтение EXIF.

### Тесты

```bash
.venv/bin/python -m pytest
```

### Сборка для macOS

```bash
.venv/bin/python -m pip install PyInstaller==6.22.3
.venv/bin/python -m PyInstaller --windowed --onedir --name Flarepick \
  --osx-bundle-identifier org.flarepick \
  --specpath build/macos --workpath build/macos --distpath dist/macos main.py
open dist/macos/Flarepick.app
```
