import os
import base64
import urllib.request
import time
from io import BytesIO
from PIL import Image, ImageOps  # <-- ДОБАВЛЕНО: ImageOps
from openai import OpenAI

API_KEY = "sk-vedai-igvsGyc0iX06CUHp1gBmVYKBpVXeOaPUNw3h4MNbAw4"
BASE_URL = "https://api.aiai.by/v1"


# папки
RESULT_DIR = r"X:\Съёмки проект\Зима\жодино 2\first_sort" # результирующая папка
PHOTO_DIR = r"X:\Съёмки проект\Зима\жодино 2\first_sort" # исходная папка
FON_PATH  = r"D:\coding\help\fon.png" # фон

# 🔄 ПОПРОБУЙТЕ РАЗНЫЕ МОДЕЛИ ЗДЕСЬ:
# "gpt-image-2.5-flare", "gpt-4o", "dall-e-3", "flux-dev", "stable-diffusion-xl-inpainting"
# (Список зависит от того, что именно поддерживает aiai.by)
MODEL = "gpt-image-2.5-flare" 



os.makedirs(RESULT_DIR, exist_ok=True)
EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

PROMPT = (
    "Seamlessly replace the background of the second image with the environment shown in the first image. "
    "CRITICAL INSTRUCTION: Maintain absolute geometric and pixel-perfect fidelity to the original subjects and foreground elements in the second image. "
    "Preserve the exact original pose, body orientation, head angle, hand placement, and facial expressions of the children. "
    "Preserve the exact position, arrangement, pure white color, and texture of the white carpet (rug) they are sitting on, as well as the gifts. The white carpet must remain completely untouched. "
    "Only modify the background pixels strictly behind the children and the white carpet. Do NOT alter, recolor, shadow, or blend the white carpet itself. "
    "Harmonize the lighting and shadows of the children to naturally match the new background, BUT keep the carpet's original white color and texture strictly intact. "
    "Apply subtle, natural skin smoothing to the children's faces while retaining all original facial features and identity."
)

def prepare_image(image_path, max_size=2048, max_bytes=50 * 1024 * 1024):
    if not os.path.isfile(image_path):
        raise FileNotFoundError(f"Файл не найден: {image_path}")

    img = Image.open(image_path).convert("RGB")
    
    # 🔄 КРИТИЧЕСКОЕ ИСПРАВЛЕНИЕ: Применяем EXIF-ориентацию физически
    img = ImageOps.exif_transpose(img)
    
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

def process_one_photo(client, src_path, fon_buf):
    photo_buf = prepare_image(src_path)

    kwargs = {
        "model": MODEL,
        "image": [
            ("fon.jpg", fon_buf, "image/jpeg"),
            ("photo.jpg", photo_buf, "image/jpeg"),
        ],
        "prompt": PROMPT,
    }

    result = client.images.edit(**kwargs)
    data_item = result.data[0]

    if hasattr(data_item, 'b64_json') and data_item.b64_json:
        return base64.b64decode(data_item.b64_json)
    elif hasattr(data_item, 'url') and data_item.url:
        return urllib.request.urlopen(data_item.url).read()
    else:
        raise RuntimeError("Не удалось получить данные изображения из ответа.")

def main():
    print(f"=== 🖼️ Пакетная замена фона (Модель: {MODEL}) ===")
    print(f"📂 Папка с фото: {PHOTO_DIR}")
    print(f"🖼️ Фон: {FON_PATH}\n")

    if not os.path.isfile(FON_PATH):
        print(f"❌ Фон не найден: {FON_PATH}")
        return

    files = sorted([f for f in os.listdir(PHOTO_DIR) if f.lower().endswith(EXTS)])
    if not files:
        print(f"❌ В папке нет изображений: {PHOTO_DIR}")
        return

    print(f"Найдено {len(files)} фото.\n")

    fon_buf = prepare_image(FON_PATH)
    print(f"Фон сжат: ~{fon_buf.getbuffer().nbytes / 1024:.0f} КБ\n")

    success, failed = 0, []
    client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=600.0)

    for i, filename in enumerate(files, 1):
        src_path = os.path.join(PHOTO_DIR, filename)
        out_path = os.path.join(RESULT_DIR, filename)
        
        print(f"[{i}/{len(files)}] Обработка: {filename}")

        try:
            img_bytes = process_one_photo(client, src_path, fon_buf)

            with open(out_path, "wb") as f:
                f.write(img_bytes)

            print(f"   ✅ Сохранено в результат: {filename}")
            success += 1

        except Exception as e:
            print(f"   ❌ Ошибка: {e}")
            failed.append(filename)

        if i < len(files):
            time.sleep(2)

    client.close()
    print(f"\nГотово: успешно {success}, с ошибками {len(failed)}")
    if failed:
        print("Не удалось обработать:")
        for f in failed:
            print(f"  - {f}")

if __name__ == "__main__":
    main()