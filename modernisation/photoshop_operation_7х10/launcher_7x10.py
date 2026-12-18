# -*- coding: utf-8 -*-
import subprocess
import sys
import os
import time
import shutil
import tempfile
from pathlib import Path

# ==== НАСТРОЙКИ ====
BASE_FOLDER   = r"X:\Съёмки проект\Зима\83\by_columns"
SUBFOLDER_7X10 = "7х10"
ROTATE_ANGLE  = 90
PS_PATH       = r"E:\creative clode\Adobe Photoshop 2026\Photoshop.exe"
JSX_PATH      = r"D:\Projects\зима\coding\photoshop_operation_7х10\retouch_7x10.jsx"
PROJECT_DIR   = r"D:\Projects\зима\coding\photoshop_operation_7х10"

# ==== ПРОВЕРКИ ====
for name, path in [("Photoshop", PS_PATH), ("JSX", JSX_PATH),
                   ("Базовая папка", BASE_FOLDER)]:
    if not os.path.exists(path):
        print(f"Нет {name}: {path}")
        sys.exit(1)

folder_7x10 = os.path.join(BASE_FOLDER, SUBFOLDER_7X10)
if not os.path.exists(folder_7x10):
    print(f"Нет папки 7x10: {folder_7x10}")
    sys.exit(1)

# Мягкая проверка Photoshop (только предупреждение)
try:
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq Photoshop.exe", "/FO", "CSV", "/NH"],
        capture_output=True, text=True
    )
    if "Photoshop.exe" in (result.stdout or ""):
        print("Photoshop уже запущен - скрипт выполнится в нём.")
except Exception as e:
    print(f"Не удалось проверить Photoshop: {e}")

# ==== ПИШЕМ КОНФИГ В %TEMP% ====
temp_dir = tempfile.gettempdir()
config_file = Path(temp_dir) / "config_7x10.txt"
config_file.write_text(
    f"{folder_7x10}\n{ROTATE_ANGLE}",
    encoding="utf-8"
)

# ==== КОПИРУЕМ JSX ВО ВРЕМЕННЫЙ ФАЙЛ ====
temp_jsx = Path(temp_dir) / "retouch_7x10_temp.jsx"
shutil.copy2(JSX_PATH, temp_jsx)

print(f"Папка 7x10:       {folder_7x10}")
print(f"Поворот:          {ROTATE_ANGLE}")
print(f"Конфиг:           {config_file}")
print(f"JSX копия:        {temp_jsx}")

# ==== ЧИСТИМ СТАРЫЕ МАРКЕРЫ ====
done_file = Path(PROJECT_DIR) / "_batch_done_7x10.txt"
log_file  = Path(PROJECT_DIR) / "retouch_7x10.log"
for f in [done_file, log_file]:
    if f.exists():
        f.unlink()

# ==== ЗАПУСКАЕМ PHOTOSHOP ====
print("Запускаю Photoshop...")
try:
    process = subprocess.Popen(
        [PS_PATH, "-r", str(temp_jsx)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    )
except Exception as e:
    print(f"Не удалось запустить Photoshop: {e}")
    sys.exit(1)

# ==== ЖДЁМ МАРКЕР ЗАВЕРШЕНИЯ ====
print("Ожидаю завершения обработки...")
timeout = 30 * 60
start_time = time.time()

while True:
    if done_file.exists():
        status = done_file.read_text(encoding="utf-8").strip()
        print(f"\nСтатус: {status}")
        if log_file.exists():
            print("\n--- Лог ---")
            print(log_file.read_text(encoding="utf-8"))
        if status.startswith("DONE"):
            print("\nПакет завершён успешно!")
        else:
            print("\nПакет завершён с ошибками - см. retouch_7x10.log")
        try:
            config_file.unlink(missing_ok=True)
            temp_jsx.unlink(missing_ok=True)
        except Exception:
            pass
        sys.exit(0)

    if time.time() - start_time > timeout:
        print("\nТаймаут: Photoshop не сообщил о завершении за 30 минут.")
        try:
            process.kill()
        except Exception:
            pass
        sys.exit(1)

    time.sleep(1)