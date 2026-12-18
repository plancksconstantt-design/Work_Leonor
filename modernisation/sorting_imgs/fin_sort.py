import re
import math
import shutil
from pathlib import Path
from openpyxl import load_workbook

# ============================================================
# НАСТРОЙКИ ПУТЕЙ
# ============================================================
XLSX = Path(r"X:\Съёмки проект\Зима\83\photo_numbers.xlsx")
BASE = Path(r"X:\Съёмки проект\Зима\83")
FIRST = BASE / "first_sort"
BY_COL = BASE / "by_columns"

BY_COL.mkdir(parents=True, exist_ok=True)

PACK_HEADERS = [
    "1", "2", "3", "4", "5-cup", "6", "7", "8", "9",
    "10-h", "11-h", "12-h", "13-h", "14-e", "15-e",
]

SINGLE_COLUMN_PACKS = {"5-cup", "14-e", "15-e"}

FIXED_FOLDER_PACKS = {
    "6":    "открытка 10х15",
    "8":    "календарь 20х30",
    "10-h": "20х30-h",
    "11-h": "30х40-h",
    "12-h": "40х60-h",
    "13-h": "50х70-h",
}

ELECTRONIC_PACKS = {"14-e", "15-e"}

# Пакеты, в которых из ячейки берётся ТОЛЬКО первый номер
FIRST_ONLY_PACKS = {"14-e"}

COLOR = {
    "r": "red",
    "y": "yellow",
    "g": "green",
    "w": "white",
}

# ============================================================
# ЦЕНЫ
# ============================================================
PRICES = {
    "1":     (34, True),
    "2":     (34, True),
    "3":     (34, False),
    "4":     (34, True),
    "5-cup": (34, False),
    "6":     (34, False),
    "7":     (44, True),
    "8":     (34, False),
    "9":     (44, True),
    "10-h":  (59, False),
    "11-h":  (69, False),
    "12-h":  (89, False),
    "13-h":  (99, False),
    "14-e":  (34, False),
    "15-e":  (44, False),
}

MULTIPLY_PACKS = {"3", "4", "5-cup", "6", "8"}

PHOTOS_PER_PACK = {
    "3":     1,
    "4":     2,
    "5-cup": 1,
    "6":     1,
    "8":     1,
}

EXTRA_FOR_DIFFERENT = 3
CUP_THRESHOLD = 100
CUP_BONUS_SUFFIX = "-w"

DOPY_COL = 25
BLOCK_SIZE = 4
NAME_COL = 0

# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================
def parse_position(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    m = re.match(r"^(\d+)(?:-([a-zA-Z]))?(?:-(\d+))?$", s)
    if not m:
        m2 = re.match(r"^(\d+)", s)
        if m2:
            return (str(int(m2.group(1))), None, 1)
        return None
    num = str(int(m.group(1)))
    color = m.group(2).lower() if m.group(2) else None
    copies = int(m.group(3)) if m.group(3) else 1
    return (num, color, copies)

def normalize_size(s):
    if s is None:
        return None
    s = str(s).strip()
    s = s.replace("x", "х").replace("X", "х")
    return s

def clean_dopy_size(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    m = re.match(r"^(.*?)\s*-", s)
    if m:
        s = m.group(1)
    return normalize_size(s)

def split_numbers(value):
    if value is None:
        return []
    s = str(value).strip()
    if not s:
        return []
    return [p.strip() for p in re.split(r"[,.]", s) if p.strip()]

def unique_dst(target_dir, stem, ext):
    dst = target_dir / f"{stem}{ext}"
    if not dst.exists():
        return dst
    i = 1
    while True:
        dst = target_dir / f"{stem}_{i}{ext}"
        if not dst.exists():
            return dst
        i += 1

def safe_folder_name(name):
    if not name:
        return "unknown"
    s = str(name).strip()
    s = re.sub(r'[\\/:*?"<>|]', "_", s)
    return s or "unknown"

def calc_person_sum(ws, pack_cols, row_from, row_to):
    """
    Считает сумму по человеку. Полностью совпадает с culc_code.py.
    """
    total = 0
    first_num = None

    for pack, (col_size, col_num) in pack_cols.items():
        base_price, needs_extra = PRICES.get(pack, (0, False))

        positions = []
        for r in range(row_from, row_to + 1):
            cell_val = ws.cell(row=r, column=col_num + 1).value
            for part in split_numbers(cell_val):
                parsed = parse_position(part)
                if parsed:
                    positions.append(parsed)
                    if first_num is None:
                        first_num = parsed[0]

        if not positions:
            continue

        if pack in MULTIPLY_PACKS:
            total_units = sum(copies for _, _, copies in positions)
            per_pack = PHOTOS_PER_PACK.get(pack, 1)
            n_packs = math.ceil(total_units / per_pack)
            total += n_packs * base_price
        else:
            total += base_price
            base_nums = {p[0] for p in positions}
            if needs_extra and len(base_nums) > 1:
                total += EXTRA_FOR_DIFFERENT

    return total, first_num

# ============================================================
# ЧИТАЕМ EXCEL
# ============================================================
wb = load_workbook(XLSX, data_only=True)
ws = wb.active

headers = [str(c.value).strip() if c.value else None for c in ws[1]]

pack_cols = {}
for idx, h in enumerate(headers):
    if h is None or h == "number":
        continue
    if h not in PACK_HEADERS:
        continue
    if h in SINGLE_COLUMN_PACKS:
        pack_cols[h] = (None, idx)
    else:
        pack_cols[h] = (idx, idx + 1)

print("Найдены комплекты:", list(pack_cols.keys()))

# ============================================================
# ИНДЕКСИРУЕМ first_sort
# ============================================================
src_index = {}
for f in FIRST.iterdir():
    if not f.is_file():
        continue
    nums = re.findall(r"\d+", f.stem)
    if not nums:
        continue
    key = str(int(nums[0]))
    if key not in src_index:
        src_index[key] = f

print(f"Файлов в first_sort: {len(src_index)}")

# ============================================================
# РАСКЛАДКА ПО ПАПКАМ
# ============================================================
missing = []
layout_done = 0
bonus_cups = []

data_start_row = 2
max_row = ws.max_row
n_blocks = (max_row - data_start_row + 1 + BLOCK_SIZE - 1) // BLOCK_SIZE

for b in range(n_blocks):
    row_from = data_start_row + b * BLOCK_SIZE
    row_to = min(row_from + BLOCK_SIZE - 1, max_row)

    person = None
    for r in range(row_from, row_to + 1):
        v = ws.cell(row=r, column=NAME_COL + 1).value
        if v is not None and str(v).strip():
            person = str(v).strip()
            break
    person_folder = safe_folder_name(person) if person else None

    # ---- Раскладка обычных пакетов ----
    for pack, (col_size, col_num) in pack_cols.items():
        for r in range(row_from, row_to + 1):
            raw_num = ws.cell(row=r, column=col_num + 1).value
            if raw_num is None:
                continue

            size = None
            if col_size is not None:
                raw_size = ws.cell(row=r, column=col_size + 1).value
                size = normalize_size(raw_size)

            for part in split_numbers(raw_num):
                parsed = parse_position(part)
                if not parsed:
                    continue
                num, color_letter, copies = parsed
                color = COLOR.get(color_letter) if color_letter else None

                src = src_index.get(num)
                if src is None:
                    missing.append((pack, part))
                    continue

                # Выбор папки
                if pack == "5-cup":
                    if color:
                        target_dir = BY_COL / "cup" / color
                    else:
                        target_dir = BY_COL / "cup"
                elif pack in ELECTRONIC_PACKS:
                    if person_folder:
                        target_dir = BY_COL / "electronic" / person_folder
                    else:
                        target_dir = BY_COL / "electronic" / "unknown"
                elif pack in FIXED_FOLDER_PACKS:
                    target_dir = BY_COL / FIXED_FOLDER_PACKS[pack]
                elif size:
                    target_dir = BY_COL / size
                else:
                    target_dir = BY_COL / pack

                target_dir.mkdir(parents=True, exist_ok=True)

                ext = src.suffix
                stem = src.stem

                # 14-e: только первый номер из ячейки (один кадр)
                # 15-e: все номера из списка
                # остальные: все номера, copies раз
                if pack in FIRST_ONLY_PACKS:
                    dst = unique_dst(target_dir, stem, ext)
                    shutil.copy2(src, dst)
                    layout_done += 1
                    break  # выходим из цикла по part — берём только первый
                else:
                    for _ in range(copies):
                        dst = unique_dst(target_dir, stem, ext)
                        shutil.copy2(src, dst)
                        layout_done += 1

    # ---- Бонусная кружка ----
    person_sum, first_num = calc_person_sum(ws, pack_cols, row_from, row_to)

    if person_sum >= CUP_THRESHOLD and first_num is not None:
        src = src_index.get(first_num)
        bonus_code = f"{first_num}{CUP_BONUS_SUFFIX}"
        if src is None:
            missing.append(("cup-bonus", bonus_code))
        else:
            target_dir = BY_COL / "cup" / "white"
            target_dir.mkdir(parents=True, exist_ok=True)
            dst = unique_dst(target_dir, src.stem, src.suffix)
            shutil.copy2(src, dst)
            layout_done += 1
            bonus_cups.append((person or f"Блок {b + 1}", bonus_code, person_sum))

# --- Допы ---
if headers[DOPY_COL - 1] == "допы":
    print("Найден блок 'допы' — раскидываем по папкам")
    r = 2
    while r <= ws.max_row:
        size_val = ws.cell(row=r, column=DOPY_COL).value
        if size_val is None or str(size_val).strip() == "":
            break

        size_name = clean_dopy_size(size_val)
        num_val = ws.cell(row=r, column=DOPY_COL + 2).value

        if size_name:
            target_dir = BY_COL / size_name
            for part in split_numbers(num_val):
                parsed = parse_position(part)
                if not parsed:
                    continue
                num, color_letter, copies = parsed
                color = COLOR.get(color_letter) if color_letter else None

                src = src_index.get(num)
                if src is None:
                    missing.append(("допы", part))
                    continue

                target_dir.mkdir(parents=True, exist_ok=True)
                for _ in range(copies):
                    dst = unique_dst(target_dir, src.stem, src.suffix)
                    shutil.copy2(src, dst)
                    layout_done += 1

        r += 1
else:
    print("⚠️ Блок 'допы' не найден (Y1 не содержит 'допы')")

# ============================================================
# ОТЧЁТ
# ============================================================
print(f"\nРазложено файлов: {layout_done}")

if bonus_cups:
    print(f"\n🎁 Бонусные кружки (сумма ≥ {CUP_THRESHOLD}): {len(bonus_cups)} шт.")
    for person, code, total in bonus_cups:
        print(f"   {person}: {code}  (сумма {total} руб) -> cup/white/")
else:
    print("\nБонусных кружек нет.")

if missing:
    print(f"\n❌ НЕ НАЙДЕНО в first_sort ({len(missing)} шт.):")
    for pack, val in missing:
        print(f"   [{pack}] {val}")
else:
    print("\n✅ Все номера найдены.")