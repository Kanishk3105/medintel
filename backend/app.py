from flask import Flask, request, jsonify
import easyocr
import torch
from PIL import Image
import re
import requests
from transformers import VisionEncoderDecoderModel, TrOCRProcessor
import spacy
import numpy as np

app = Flask(__name__)

# ======== LOAD MODELS ========
print("🔹 Loading EasyOCR...")
reader = easyocr.Reader(['en'])

print("🔹 Loading TrOCR...")
trocr_processor = TrOCRProcessor.from_pretrained("microsoft/trocr-base-handwritten")
trocr_model = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-base-handwritten")

print("🔹 Loading SciSpacy...")
nlp = spacy.load("en_ner_bc5cdr_md")

# ======== CLEAN TEXT ========
def clean_text(text):
    # Remove phone numbers, emails, extra symbols
    text = re.sub(r"\b\d{5,}\b", "", text)  # remove long numbers
    text = re.sub(r"\S+@\S+", "", text)     # remove emails
    text = re.sub(r"[^a-zA-Z0-9\s\-/]", " ", text)  # keep letters/numbers/slash/dash
    return re.sub(r"\s+", " ", text).strip()

# ======== EXTRACT MEDICINE NAMES ========
def extract_medicines(text):
    doc = nlp(text)
    meds = []
    for ent in doc.ents:
        if ent.label_ == "CHEMICAL":
            # Split multi-drug strings like "Paracetamol Ibuprofen"
            for med in re.split(r"\s+(?:and|/|,|\s)\s*", ent.text):
                med = med.strip()
                if med and med not in meds:
                    meds.append(med)
    return meds

# ======== FETCH MEDICINE INFO ========
def get_medicine_info(medicine_name):
    try:
        url = f"https://api.fda.gov/drug/label.json?search=openfda.generic_name:{medicine_name}&limit=1"
        r = requests.get(url)
        data = r.json()
        if "results" in data:
            res = data["results"][0]
            use = res.get("indications_and_usage", ["Usage info not available"])[0]
            dosage = res.get("dosage_and_administration", ["Dosage info not available"])[0]
            return {
                "medicine": medicine_name,
                "use": use,
                "dosage": dosage
            }
    except:
        pass
    return {"medicine": medicine_name, "use": "Not found", "dosage": "Not found"}

# ======== MAIN ANALYZE ROUTE ========
@app.route("/analyze", methods=["POST"])
def analyze():
    if "image" not in request.files:
        return jsonify({"error": "No image provided"}), 400

    img = Image.open(request.files["image"]).convert("RGB")

    # EasyOCR
    easy_texts = reader.readtext(np.array(img), detail=0)
    easy_text = clean_text(" ".join(easy_texts))

    # TrOCR fallback if EasyOCR text too short
    trocr_text = ""
    if len(easy_text) < 5:
        pixel_values = trocr_processor(images=img, return_tensors="pt").pixel_values
        generated_ids = trocr_model.generate(pixel_values)
        trocr_text = clean_text(trocr_processor.batch_decode(generated_ids, skip_special_tokens=True)[0])

    # Choose best OCR result
    final_text = easy_text if len(easy_text) >= len(trocr_text) else trocr_text

    # Extract medicines
    medicines = extract_medicines(final_text)

    # Get medicine info
    medicine_info = [get_medicine_info(m) for m in medicines]

    return jsonify({
        "extracted_text": final_text,
        "medicines": medicine_info
    })

if __name__ == "__main__":
    app.run(debug=True)
