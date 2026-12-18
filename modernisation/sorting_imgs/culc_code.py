import re
import math
import shutil
from pathlib import Path
from openpyxl import load_workbook

# ============================================================
# НАСТРОЙКИ ПУТЕЙ
# ============================================================
XLSX = Path(r"X:\Съёмки проект\Зима\512\photo_numbers.xlsx")
BASE    = Path(r"X:\Съёмки проект\Зима\512")
SRC_DIR = BASE / "фотки"
FIRST   = BASE / "first_sort"

FIRST.mkdir(parents=True, exist_ok=True)

# ============================================================
# ЦЕНЫ И ПРАВИЛА ПО КОМПЛЕКТАМ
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

SINGLE_COLUMN_PACKS = {"5-cup", "14-e", "15-e"}

# Только эти колонки умножаются на количество комплектов.
# 14-e и 15-e НЕ умножаются: 14-e = 34 руб всегда, 15-e = 44 руб всегда.
MULTIPLY_PACKS = {"3", "4", "5-cup", "6", "8"}

# Сколько фото в одном комплекте (для MULTIPLY_PACKS)
PHOTOS_PER_PACK = {
    "3":     1,
    "4":     2,
    "5-cup": 1,
    "6":     1,
    "8":     1,
}

EXTRA_FOR_DIFFERENT = 3
CUP_THRESHOLD = 100
CUP_SUFFIX = "-w"

DOPY_COL = 25
BLOCK_SIZE = 4
NAME_COL = 0

# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================
def base_number(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    m = re.match(r"\s*(\d+)", s)
    return str(int(m.group(1))) if m else None

def split_numbers(value):
    """Разбивает строку на позиции по запятой/точке."""
    if value is None:
        return []
    s = str(value).strip()
    if not s:
        return []
    return [p.strip() for p in re.split(r"[,.]", s) if p.strip()]

def parse_position(value):
    """
    Парсит позицию вида '6789', '6789-w', '6789-w-2', '6789-2'.
    Возвращает (base_num, color, copies) или None.
    """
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

# ============================================================
# ЧАСТЬ 1. КОПИРОВАНИЕ УНИКАЛЬНЫХ КАДРОВ В first_sort
# ============================================================
print("=" * 60)
print("ЧАСТЬ 1. Копирование уникальных кадров в first_sort")
print("=" * 60)

wb = load_workbook(XLSX, data_only=True)
ws = wb.active

headers = [str(c.value).strip() if c.value else None for c in ws[1]]

number_cols = []
for idx, h in enumerate(headers):
    if h is None or h == "number":
        continue
    if h in PRICES:
        if h in SINGLE_COLUMN_PACKS:
            number_cols.append(idx)
        else:
            number_cols.append(idx + 1)

print(f"Колонок с номерами: {len(number_cols)}")

numbers = set()
for r in range(2, ws.max_row + 1):
    for col_idx in number_cols:
        cell = ws.cell(row=r, column=col_idx + 1).value
        for part in split_numbers(cell):
            n = base_number(part)
            if n:
                numbers.add(n)

# --- Блок "допы" ---
dopy_numbers = set()
dopy_rows = 0

if headers[DOPY_COL - 1] == "допы":
    print("Найден блок 'допы' в колонке Y")
    r = 2
    while r <= ws.max_row:
        size_val = ws.cell(row=r, column=DOPY_COL).value
        if size_val is None or str(size_val).strip() == "":
            break
        dopy_rows += 1
        num_val = ws.cell(row=r, column=DOPY_COL + 2).value
        for part in split_numbers(num_val):
            n = base_number(part)
            if n:
                dopy_numbers.add(n)
        r += 1
    print(f"Строк в 'допы': {dopy_rows}, номеров: {len(dopy_numbers)}")
else:
    print("⚠️ Блок 'допы' не найден (Y1 не содержит 'допы')")

all_numbers = numbers | dopy_numbers
print(f"Всего уникальных номеров (основная + допы): {len(all_numbers)}")

found = {}
for f in SRC_DIR.iterdir():
    if not f.is_file():
        continue
    nums = re.findall(r"\d+", f.stem)
    if not nums:
        continue
    key = str(int(nums[0]))
    if key in all_numbers and key not in found:
        found[key] = f

print(f"Найдено файлов для копирования: {len(found)}")

copied = 0
for key, src in found.items():
    dst = FIRST / src.name
    if dst.exists():
        continue
    shutil.copy2(src, dst)
    copied += 1

print(f"Скопировано в first_sort: {copied}")

not_found = sorted(all_numbers - set(found.keys()), key=lambda x: int(x))
if not_found:
    print(f"\n❌ НЕ НАЙДЕНО ({len(not_found)} шт.):")
    for n in not_found:
        print(f"   - {n}")
else:
    print("✅ Все номера найдены.")

# ============================================================
# ЧАСТЬ 2. РАСЧЁТ СТОИМОСТИ ПО КАЖДОМУ ЧЕЛОВЕКУ
# ============================================================
print()
print("=" * 60)
print("ЧАСТЬ 2. Расчёт стоимости по людям")
print("=" * 60)

pack_cols = {}
for idx, h in enumerate(headers):
    if h is None or h == "number":
        continue
    if h in PRICES:
        if h in SINGLE_COLUMN_PACKS:
            pack_cols[h] = idx
        else:
            pack_cols[h] = idx + 1

data_start_row = 2
max_row = ws.max_row
n_blocks = (max_row - data_start_row + 1 + BLOCK_SIZE - 1) // BLOCK_SIZE

grand_total = 0
person_reports = []

for b in range(n_blocks):
    row_from = data_start_row + b * BLOCK_SIZE
    row_to = min(row_from + BLOCK_SIZE - 1, max_row)

    person = None
    for r in range(row_from, row_to + 1):
        v = ws.cell(row=r, column=NAME_COL + 1).value
        if v is not None and str(v).strip():
            person = str(v).strip()
            break
    if person is None:
        person = f"Блок {b + 1}"

    person_sum = 0
    person_details = []
    first_photo_number = None

    for pack, col_num in pack_cols.items():
        base_price, needs_extra = PRICES[pack]

        positions = []  # (num, color, copies)
        for r in range(row_from, row_to + 1):
            cell_val = ws.cell(row=r, column=col_num + 1).value
            for part in split_numbers(cell_val):
                parsed = parse_position(part)
                if parsed:
                    positions.append(parsed)
                    if first_photo_number is None:
                        first_photo_number = parsed[0]

        if not positions:
            continue

        if pack in MULTIPLY_PACKS:
            total_units = sum(copies for _, _, copies in positions)
            per_pack = PHOTOS_PER_PACK.get(pack, 1)
            n_packs = math.ceil(total_units / per_pack)
            pos_sum = n_packs * base_price
            extra = 0
        else:
            # Один пакет за фиксированную цену
            # (1, 2, 7, 9, 10-h..13-h, 14-e, 15-e)
            pos_sum = base_price
            extra = 0
            base_nums = {p[0] for p in positions}
            if needs_extra and len(base_nums) > 1:
                extra = EXTRA_FOR_DIFFERENT
                pos_sum += extra

        person_sum += pos_sum
        person_details.append((pack, positions, pos_sum, extra))

    # ---- Бонусная кружка ----
    cup_added = False
    cup_code = None
    if person_sum >= CUP_THRESHOLD and first_photo_number is not None:
        cup_code = f"{first_photo_number}{CUP_SUFFIX}"
        cup_added = True

    grand_total += person_sum
    person_reports.append({
        "person": person,
        "details": person_details,
        "sum": person_sum,
        "cup": cup_added,
        "cup_code": cup_code,
    })

# --- Допы ---
dopy_sum = 0
dopy_details = []

if headers[DOPY_COL - 1] == "допы":
    r = 2
    while r <= ws.max_row:
        size_val = ws.cell(row=r, column=DOPY_COL).value
        if size_val is None or str(size_val).strip() == "":
            break
        price_val = ws.cell(row=r, column=DOPY_COL + 1).value
        num_val   = ws.cell(row=r, column=DOPY_COL + 2).value

        has_number = any(base_number(p) for p in split_numbers(num_val))
        if has_number:
            try:
                price = float(price_val) if price_val is not None else 0
            except (ValueError, TypeError):
                price = 0
            dopy_sum += price
            dopy_details.append((str(size_val).strip(), price, str(num_val).strip()))
        r += 1

# ============================================================
# ОТЧЁТ
# ============================================================
print()
print("=" * 60)
print("ДЕТАЛИЗАЦИЯ ПО ЛЮДЯМ")
print("=" * 60)

for rep in person_reports:
    if not rep["details"] and not rep["cup"]:
        continue
    print(f"\n👤 {rep['person']}")
    for pack, positions, pos_sum, extra in rep["details"]:
        pos_str = ", ".join(
            f"{num}{'-' + color if color else ''}{'-' + str(copies) if copies > 1 else ''}"
            for num, color, copies in positions
        )
        extra_str = f" (+{extra} за разные)" if extra else ""
        print(f"    Комплект {pack}: {pos_str} -> {pos_sum} руб{extra_str}")
    if rep["cup"]:
        print(f"    🎁 Бонус: кружка {rep['cup_code']} (бесплатно, сумма ≥ {CUP_THRESHOLD})")
    print(f"    Итого по человеку: {rep['sum']} руб")

print()
print("=" * 60)
print("ДЕТАЛИЗАЦИЯ ПО БЛОКУ 'ДОПЫ'")
print("=" * 60)
for size, price, num in dopy_details:
    print(f"  {size} | {price} руб | номер: {num}")

print()
print("=" * 60)
print(f"ИТОГО по людям:            {grand_total} руб")
print(f"ИТОГО по допам:            {dopy_sum} руб")
print(f"ИТОГО ОБЩЕЕ:               {grand_total + dopy_sum} руб")
print("=" * 60)