import subprocess
import sys
import os
import time
from pathlib import Path

# ==== НАСТРОЙКИ (меняешь только это) ====
BASE_FOLDER   = r"X:\Съёмки проект\Зима\83\by_columns"   # базовая папка (в ней лежит папка cup)
SUBFOLDER     = "cup"                                             # подпапка с папками-цветами
TEMPLATE_PATH = r"D:\Projects\зима\маршмеллоу\cup.psd"            # шаблон кружки со слоями left/right и текстом "НОМЕР САДА"
PS_PATH       = r"E:\creative clode\Adobe Photoshop 2026\Photoshop.exe"
JSX_PATH      = r"D:\Projects\зима\coding\photoshop_operation\cup_retouch.jsx"
PROJECT_DIR   = r"D:\Projects\зима\coding\photoshop_operation"    # папка проекта (где лежит этот launcher)

# ==== ПРОВЕРКИ ====
if not os.path.exists(PS_PATH):
    print(f"❌ Нет Photoshop: {PS_PATH}")
    sys.exit(1)
if not os.path.exists(JSX_PATH):
    print(f"❌ Нет JSX: {JSX_PATH}")
    sys.exit(1)
if not os.path.exists(BASE_FOLDER):
    print(f"❌ Нет базовой папки: {BASE_FOLDER}")
    sys.exit(1)
if not os.path.exists(TEMPLATE_PATH):
    print(f"❌ Нет шаблона: {TEMPLATE_PATH}")
    sys.exit(1)

cup_folder = os.path.join(BASE_FOLDER, SUBFOLDER)
if not os.path.exists(cup_folder):
    print(f"❌ Нет папки cup: {cup_folder}")
    sys.exit(1)

# Проверяем, что Photoshop не запущен (иначе -r уйдёт в существующий экземпляр)
try:
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq Photoshop.exe", "/FO", "CSV", "/NH"],
        capture_output=True, text=True
    )
    if "Photoshop.exe" in (result.stdout or ""):
        print("❌ Photoshop уже запущен. Закройте его и повторите.")
        sys.exit(1)
except Exception as e:
    print(f"⚠️ Не удалось проверить запуск Photoshop: {e}")

# ==== ИЗВЛЕКАЕМ НАЗВАНИЕ ЭКСПЕРИМЕНТА (папка перед by_columns) ====
path_parts = Path(BASE_FOLDER).parts
experiment_name = ""
for i, part in enumerate(path_parts):
    if part.lower() == "by_columns" and i > 0:
        experiment_name = path_parts[i - 1]
        break
if not experiment_name:
    print(f"⚠️ Не удалось извлечь название эксперимента из пути: {BASE_FOLDER}")
    experiment_name = "experiment"

# ==== ПИШЕМ КОНФИГ (JSX прочитает его) ====
config_file = Path(PROJECT_DIR) / "cup_config.txt"
config_file.write_text(f"{cup_folder}\n{TEMPLATE_PATH}\n{experiment_name}", encoding="utf-8")

print(f"📁 Папка cup:        {cup_folder}")
print(f"🎨 Шаблон:           {TEMPLATE_PATH}")
print(f"📝 Текст в шаблоне:  {experiment_name}")
print(f"📝 Конфиг записан:   {config_file}")

# ==== ЧИСТИМ СТАРЫЕ МАРКЕРЫ ====
done_file = Path(PROJECT_DIR) / "_cup_batch_done.txt"
log_file  = Path(PROJECT_DIR) / "cup_retouch.log"
for f in [done_file, log_file]:
    if f.exists():
        f.unlink()

# ==== ЗАПУСКАЕМ PHOTOSHOP ====
print(f"🚀 Запускаю Photoshop с скриптом: {JSX_PATH}")
try:
    process = subprocess.Popen(
        [PS_PATH, "-r", JSX_PATH],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    )
except Exception as e:
    print(f"❌ Не удалось запустить Photoshop: {e}")
    sys.exit(1)

# ==== ЖДЁМ МАРКЕР ЗАВЕРШЕНИЯ ====
print("⏳ Ожидаю завершения обработки...")
timeout = 30 * 60  # 30 минут (кружек может быть много)
start_time = time.time()

while True:
    if done_file.exists():
        status = done_file.read_text(encoding="utf-8").strip()
        print(f"\n✅ Статус: {status}")
        if log_file.exists():
            print("\n--- Лог ---")
            print(log_file.read_text(encoding="utf-8"))
        if status.startswith("DONE"):
            print("\n🎉 Пакет завершён успешно!")
        else:
            print("\n⚠️ Пакет завершён с ошибками — см. cup_retouch.log")
        config_file.unlink(missing_ok=True)
        sys.exit(0)

    if time.time() - start_time > timeout:
        print("\n⏰ Таймаут: Photoshop не сообщил о завершении за 30 минут.")
        process.kill()
        sys.exit(1)

    time.sleep(1)