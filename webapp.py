from flask import Flask, render_template, request, jsonify, send_from_directory
from ultralytics import YOLO
from PIL import Image, ImageDraw, ImageFont
import sqlite3
import os
import uuid
import traceback

from checkout import bp, create_order

app = Flask(__name__)
app.register_blueprint(bp)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

MODEL_PATH = os.path.join(BASE_DIR, "model", "best.pt")
DB_PATH = os.path.join(BASE_DIR, "yemekler.db")
CONF_THRESHOLD = 0.18
IOU_THRESHOLD = 0.45
INFERENCE_IMAGE_SIZE = 640

CLASS_ALIASES = {
    "Biber_Dolması": "Biber_Dolmasi",
    "Bulgur_Pilavı": "Bulgur_Pilavi",
    "Mercimek_Corbası": "Mercimek_Corbasi",
    "Patlıcan_Kebabı": "Patlican_Kebabi",
    "Patlican_Kebabı": "Patlican_Kebabi",
    "Sehriye_Corbası": "Sehriye_Corbasi",
    "Tarhana_Corbası": "Tarhana_Corbasi",
    "Sütlaç": "Sutlac",
}

DEFAULT_PRICES = {
    "Mercimek_Corbasi": 60,
    "Tarhana_Corbasi": 65,
    "Sehriye_Corbasi": 55,
    "Bulgur_Pilavi": 70,
    "Makarna": 75,
    "Et_Sote": 200,
    "Patlican_Kebabi": 170,
    "Biber_Dolmasi": 130,
    "Salata": 45,
    "Sutlac": 80,
}

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(f"Model dosyası bulunamadı: {MODEL_PATH}")

print(f"[INFO] Model yükleniyor: {MODEL_PATH}")
model = YOLO(MODEL_PATH)
print(f"[INFO] Model başarıyla yüklendi — {len(model.names)} sınıf: {list(model.names.values())}")


def get_price(yemek_adi):
    """Query food price from SQLite database."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT fiyat FROM yemekler WHERE yemek_adi=?", (yemek_adi,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else DEFAULT_PRICES.get(yemek_adi)
    except Exception as e:
        print(f"[ERROR] Database query failed for '{yemek_adi}': {e}")
        return DEFAULT_PRICES.get(yemek_adi)


def normalize_class_name(class_name):
    """Map source dataset labels to the project's canonical class names."""
    return CLASS_ALIASES.get(class_name, class_name)


def display_name(class_name):
    """Convert model class names to user-friendly labels."""
    return {"Bulgur_Pilavi":"Bulgur Pilavı", "Mercimek_Corbasi":"Mercimek Çorbası", "Tarhana_Corbasi":"Tarhana Çorbası", "Sehriye_Corbasi":"Şehriye Çorbası", "Patlican_Kebabi":"Patlıcan Kebabı", "Biber_Dolmasi":"Biber Dolması", "Sutlac":"Sütlaç"}.get(class_name, class_name.replace("_", " "))


def draw_detections(image_path, detections, output_path):
    """Draw bounding boxes and labels on a detected tray image."""
    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)

    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = ImageFont.load_default()

    palette = [
        "#f59e0b", "#10b981", "#38bdf8", "#ef4444", "#a78bfa",
        "#f97316", "#22c55e", "#eab308", "#ec4899", "#14b8a6",
    ]

    for idx, item in enumerate(detections):
        bbox = item["bbox"]
        x1, y1, x2, y2 = bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]
        color = palette[idx % len(palette)]
        label = f"{display_name(item['name'])} %{item['confidence']}"

        draw.rectangle((x1, y1, x2, y2), outline=color, width=4)
        text_box = draw.textbbox((x1, y1), label, font=font)
        text_w = text_box[2] - text_box[0]
        text_h = text_box[3] - text_box[1]
        label_y = max(0, y1 - text_h - 10)
        draw.rectangle((x1, label_y, x1 + text_w + 12, label_y + text_h + 8), fill=color)
        draw.text((x1 + 6, label_y + 4), label, fill="white", font=font)

    image.save(output_path, quality=92)


@app.route("/")
def index():
    """Main upload page."""
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    """Process uploaded tray images with YOLO and return all food detections."""
    try:
        files = request.files.getlist("images")

        if not files or all(f.filename == "" for f in files):
            return jsonify({"error": "Hiç resim yüklenmedi."}), 400

        analyzed_images = []
        detected_foods = []

        for image_index, file in enumerate(files):
            if file.filename == "":
                continue

            ext = os.path.splitext(file.filename)[1].lower() or ".jpg"
            unique_name = f"{uuid.uuid4().hex}{ext}"
            filepath = os.path.join(UPLOAD_FOLDER, unique_name)
            if ext not in ('.jpg', '.jpeg', '.png'):
                return jsonify(error='JPG veya PNG yükleyin.'), 400
            file.save(filepath)
            image_url = f"/uploads/{unique_name}"

            try:
                results = model.predict(
                    filepath,
                    conf=CONF_THRESHOLD,
                    iou=IOU_THRESHOLD,
                    imgsz=INFERENCE_IMAGE_SIZE,
                    agnostic_nms=True,
                    save=False,
                    verbose=False,
                )
                detections_in_image = []

                for r in results:
                    boxes = r.boxes
                    if len(boxes) == 0:
                        continue

                    for detection_index, box in enumerate(boxes):
                        class_id = int(box.cls[0])
                        raw_food_name = model.names[class_id]
                        food_name = normalize_class_name(raw_food_name)
                        confidence = float(box.conf[0])
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        price = get_price(food_name) or 0
                        rounded_conf = float(f"{confidence * 100:.1f}")

                        detections_in_image.append({
                            "id": f"{image_index}-{detection_index}",
                            "name": food_name,
                            "raw_name": raw_food_name,
                            "display_name": display_name(food_name),
                            "confidence": rounded_conf,
                            "price": price,
                            "bbox": {
                                "x1": x1,
                                "y1": y1,
                                "x2": x2,
                                "y2": y2,
                            },
                            "image_url": image_url,
                        })

                detections_in_image.sort(key=lambda d: (d["bbox"]["y1"], d["bbox"]["x1"]))

                if detections_in_image:
                    annotated_name = f"annotated_{os.path.splitext(unique_name)[0]}.jpg"
                    annotated_path = os.path.join(UPLOAD_FOLDER, annotated_name)
                    draw_detections(filepath, detections_in_image, annotated_path)
                    annotated_image_url = f"/uploads/{annotated_name}"
                    for item in detections_in_image:
                        item["annotated_image_url"] = annotated_image_url
                    detected_foods.extend(detections_in_image)
                    print(f"[ANALYZE] {file.filename} -> {len(detections_in_image)} detection(s)")
                else:
                    annotated_image_url = image_url
                    print(f"[ANALYZE] {file.filename} -> No detections found.")

                analyzed_images.append({
                    "filename": file.filename,
                    "image_url": image_url,
                    "annotated_image_url": annotated_image_url,
                    "detections": detections_in_image,
                    "subtotal": sum(item["price"] for item in detections_in_image),
                })

            except Exception as img_err:
                print(f"[ERROR] Image processing failed for {file.filename}: {img_err}")
                traceback.print_exc()
                analyzed_images.append({
                    "filename": file.filename,
                    "image_url": image_url,
                    "annotated_image_url": image_url,
                    "detections": [],
                    "subtotal": 0,
                    "error": "Bu görsel analiz edilemedi.",
                })

        total = sum(item["price"] for item in detected_foods)

        print(f"\n[RESULT] {len(detected_foods)} food detection(s), total: {total} TL\n")

        return jsonify({
            "images": analyzed_images,
            "foods": detected_foods,
            "detected_count": len(detected_foods),
            "total": total, "checkout_url": create_order(detected_foods) if all(i["detections"] for i in analyzed_images) else None,
        })

    except Exception as e:
        print("[ERROR] /analyze route failed:")
        traceback.print_exc()
        return jsonify({"error": f"Sunucu hatası: {str(e)}"}), 500


@app.route("/uploads/<filename>")
def uploaded_file(filename):
    """Serve uploaded images."""
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.get('/example.jpg')
def example():
    return send_from_directory('test_images', 'generated_tabldot_test.jpg')


@app.route('/results')
def results():
    """Analysis results page."""
    return render_template("results.html")


if __name__ == "__main__":
    app.run(debug=False, use_reloader=False)



