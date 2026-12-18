import os
import re
import base64
import uuid
import random
import string
import urllib.request
from io import BytesIO
from PIL import Image
from openai import OpenAI

API_KEY = "sk-vedai-igvsGyc0iX06CUHp1gBmVYKBpVXeOaPUNw3h4MNbAw4"
BASE_URL = "https://api.aiai.by/v1"
RESULT_DIR = r"D:\ai\result"

# ====== РАСКОММЕНТИРУЙТЕ НУЖНУЮ МОДЕЛЬ ======
# MODEL = "gpt-image-1.5"          # работает без quality/resolution
MODEL = "gpt-image-2.5-flare"    # работает без quality/resolution

# ============================================

# Модели, которым ОБЯЗАТЕЛЬНО нужен параметр quality
MODELS_REQUIRING_QUALITY = {
    "gpt-5.4-image-2",
}

# Модели, которым ОБЯЗАТЕЛЬНО нужен параметр resolution
MODELS_REQUIRING_RESOLUTION = {
    "gpt-5.4-image-2",
}

# Значения по умолчанию для обязательных параметров
DEFAULT_QUALITY = "high"
DEFAULT_RESOLUTION = "2k"   # допустимые: "1k", "2k", "4k"

os.makedirs(RESULT_DIR, exist_ok=True)
client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

PATH_RE = re.compile(
    r'([A-Za-z]:[\\/][^\s"\'<>|]+?\.(?:jpg|jpeg|png|webp|bmp))'
    r'|([^\s"\'<>|\\/]+?\.(?:jpg|jpeg|png|webp|bmp))',
    re.IGNORECASE
)


def extract_paths(text):
    seen = set()
    paths = []
    for m in PATH_RE.finditer(text):
        raw = m.group(1) or m.group(2)
        if os.path.isabs(raw) or re.match(r'^[A-Za-z]:[\\/]', raw):
            full = raw
        else:
            full = os.path.join(RESULT_DIR, raw)
        if full not in seen:
            seen.add(full)
            paths.append(full)
    return paths


def strip_paths(text, paths):
    for p in paths:
        text = text.replace(p, "")
        text = text.replace(os.path.basename(p), "")
    text = re.sub(r'\s{2,}', ' ', text).strip(' ,')
    return text


def unique_filename():
    suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    return f"edited_{uuid.uuid4().hex[:12]}_{suffix}.png"


def prepare_image(image_path, max_size=2048, max_bytes=50 * 1024 * 1024):
    if not os.path.isfile(image_path):
        raise FileNotFoundError(f"Файл не найден: {image_path}")

    img = Image.open(image_path).convert("RGB")
    if max(img.size) > max_size:
        img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

    quality = 90
    while True:
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        if buf.tell() <= max_bytes or quality <= 40:
            break
        quality -= 10
    buf.seek(0)
    return buf


def build_edit_kwargs(model_name, img_buffers, prompt_text):
    """Формирует kwargs для images.edit с учётом требований конкретной модели."""
    kwargs = {
        "model": model_name,
        "image": img_buffers,
        "prompt": prompt_text,
    }
    if model_name in MODELS_REQUIRING_QUALITY:
        kwargs["quality"] = DEFAULT_QUALITY
    if model_name in MODELS_REQUIRING_RESOLUTION:
        kwargs["resolution"] = DEFAULT_RESOLUTION
    return kwargs


def main():
    print("=== 🖼️ Универсальный редактор изображений ===")
    print(f"📂 Результаты: {os.path.abspath(RESULT_DIR)}")
    print(f"🤖 Модель: {MODEL}")
    if MODEL in MODELS_REQUIRING_QUALITY:
        print(f"   ⚙️ quality=\"{DEFAULT_QUALITY}\" (обязателен для {MODEL})")
    if MODEL in MODELS_REQUIRING_RESOLUTION:
        print(f"   ⚙️ resolution=\"{DEFAULT_RESOLUTION}\" (обязателен для {MODEL})")
    print("💡 В промпте можно писать только имя файла, например: aeb.jpg")
    print("💡 'выход' / 'q' — завершить.\n")

    counter = 1
    while True:
        prompt = input(f"[{counter}] Введите промпт: ").strip()

        if prompt.lower() in ('выход', 'exit', 'q', 'quit'):
            print("👋 Завершение работы.")
            break

        if not prompt:
            print("❌ Промпт не может быть пустым.\n")
            continue

        paths = extract_paths(prompt)
        if not paths:
            print("❌ В промпте не найдено имя файла или путь к изображению.\n")
            continue

        missing = [p for p in paths if not os.path.isfile(p)]
        if missing:
            print("❌ Следующие файлы не найдены:")
            for p in missing:
                print(f"   - {p}")
            print()
            continue

        clean_prompt = strip_paths(prompt, paths)
        print(f"\n🖼️ Найдено референсов: {len(paths)}")
        for i, p in enumerate(paths, 1):
            print(f"   Изображение {i}: {p}")
        print(f"📝 Промпт для модели: {clean_prompt}")
        print("📤 Отправляю на редактирование...")

        try:
            img_buffers = []
            for p in paths:
                buf = prepare_image(p)
                kb = buf.getbuffer().nbytes / 1024
                print(f"   📦 {os.path.basename(p)}: ~{kb:.0f} КБ")
                img_buffers.append(("image.jpg", buf, "image/jpeg"))

            kwargs = build_edit_kwargs(MODEL, img_buffers, clean_prompt)
            result = client.images.edit(**kwargs)

            data_item = result.data[0]

            if hasattr(data_item, 'b64_json') and data_item.b64_json:
                img_bytes = base64.b64decode(data_item.b64_json)
            elif hasattr(data_item, 'url') and data_item.url:
                print("   ⬇️ Скачиваю по ссылке...")
                img_bytes = urllib.request.urlopen(data_item.url).read()
            else:
                print("⚠️ Не удалось получить данные изображения из ответа.")
                continue

            filename = unique_filename()
            dst_path = os.path.join(RESULT_DIR, filename)
            with open(dst_path, "wb") as f:
                f.write(img_bytes)

            print(f"\n✅ Сохранено: {filename}")
            print(f"📁 {os.path.abspath(dst_path)}\n")
            counter += 1

        except Exception as e:
            print(f"\n❌ Ошибка: {e}\n")
            print("💡 Если ошибка связана с размером — уменьшите исходные фото.")


if __name__ == "__main__":
    main()