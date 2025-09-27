import os
import json
import re
import calendar
import datetime
import difflib

from django.http import JsonResponse
from django.db.models import Count, Min
from .models import Package
from gpt4all import GPT4All
from dateutil import parser  # pip install python-dateutil

# -------------------------
# Model loader (singleton, safe)
# -------------------------
def get_gpt4all_model():
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    base_path = os.path.join(BASE_DIR, "model")  # expects folder named "model"

    if not os.path.exists(base_path):
        print(f"⚠️ Model folder not found: {base_path}")
        return None

    for fname in os.listdir(base_path):
        if fname.endswith(".bin") or fname.endswith(".gguf"):
            model_path = os.path.join(base_path, fname)
            print(f"✅ Using GPT4All model: {model_path}")
            try:
                return GPT4All(model_path)
            except Exception as e:
                print("❌ Failed to load GPT4All model:", e)
                return None

    print("⚠️ No .bin or .gguf model found inside 'model' folder.")
    return None

# Try loading model once at startup
model = get_gpt4all_model()

# -------------------------
# Views
# -------------------------
def all_packages(request):
    packages = Package.objects.all()
    return JsonResponse(list(packages.values()), safe=False)

# -------------------------
# Utilities
# -------------------------
def parse_date_safe(date_str):
    if not date_str:
        return None
    try:
        dt = parser.parse(str(date_str), fuzzy=True)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return None

def parse_price_safe(price):
    if not price:
        return None
    try:
        m = re.search(r"\d+", str(price).replace(",", ""))
        return int(m.group()) if m else None
    except Exception:
        return None

def get_month_from_text(text):
    months = {
        "january": 1, "february": 2, "march": 3, "april": 4,
        "may": 5, "june": 6, "july": 7, "august": 8,
        "september": 9, "october": 10, "november": 11, "december": 12
    }
    pattern = r"\b(" + "|".join(months.keys()) + r")(?:\s+(\d{4}))?\b"
    m = re.search(pattern, text, flags=re.IGNORECASE)
    if not m:
        return None
    mon_name = m.group(1).lower()
    year_str = m.group(2)
    month_num = months[mon_name]
    if year_str:
        year = int(year_str)
    else:
        today = datetime.date.today()
        year = today.year if month_num >= today.month else today.year + 1
    return (year, month_num)

def normalize_destination(raw_dest):
    if not raw_dest:
        return None
    known = list(Package.objects.values_list("destination", flat=True).distinct())
    for k in known:
        if k and k.strip().lower() == str(raw_dest).strip().lower():
            return k
    close = difflib.get_close_matches(str(raw_dest), known, n=1, cutoff=0.5)
    if close:
        return close[0]
    for k in known:
        if k and str(raw_dest).strip().lower() in k.lower():
            return k
    return None

def infer_destination_from_type(package_type):
    if not package_type:
        return None
    qs = Package.objects.filter(type__iexact=package_type)
    if not qs.exists():
        return None
    most_common = qs.values("destination").annotate(cnt=Count("id")).order_by("-cnt").first()
    if most_common:
        return most_common["destination"]
    cheapest = qs.values("destination").annotate(min_price=Min("price")).order_by("min_price").first()
    if cheapest:
        return cheapest["destination"]
    return None

def extract_destination_from_input(user_input):
    known = list(Package.objects.values_list("destination", flat=True).distinct())
    for k in known:
        if k and k.lower() in user_input.lower():
            return k
    return None

def extract_type_from_input(user_input):
    types = list(Package.objects.values_list("type", flat=True).distinct())
    for t in types:
        if t and t.lower() in user_input.lower():
            return t
    return None

def extract_price_from_input(user_input):
    m = re.search(r"\d+", user_input.replace(",", ""))
    if m:
        return int(m.group())
    return None

# -------------------------
# Main endpoint
# -------------------------
def search_packages(request):
    user_input = request.GET.get("q")
    if not user_input:
        return JsonResponse({"error": "No user input"}, status=400)

    print(f"📝 User input → {user_input}")

    # If model not available, skip GPT parsing
    if model:
        prompt = f"""
You are a travel assistant.
Return ONLY a VALID JSON object (no comments, no extra text) with keys:
  destination, type, max_price, start_date, end_date
Use null for missing values. Values must be strings, numbers, or null.

Now, process the user request: "{user_input}"
JSON:
"""
        try:
            gpt_text = model.generate(
                prompt,
                max_tokens=200,
                temp=0.0,
                top_k=40,
                top_p=0.9,
                streaming=False
            ).strip()
        except Exception as e:
            print("❌ GPT generate error:", e)
            gpt_text = ""
    else:
        gpt_text = ""

    # Default JSON
    query_json = {"destination": None, "type": None, "max_price": None, "start_date": None, "end_date": None}

    if gpt_text:
        if gpt_text.lower().startswith("json"):
            gpt_text = gpt_text.split(":", 1)[-1].strip()
        gpt_text = re.sub(r"//.*", "", gpt_text).strip()
        print("🤖 GPT raw output →", repr(gpt_text))
        try:
            parsed = json.loads(gpt_text)
            if isinstance(parsed, dict):
                query_json.update(parsed)
        except Exception as e:
            print("❌ JSON parse failed:", e)

    # Normalize fields
    query_json["max_price"] = parse_price_safe(query_json.get("max_price"))
    query_json["start_date"] = parse_date_safe(query_json.get("start_date"))
    query_json["end_date"] = parse_date_safe(query_json.get("end_date"))

    # Month override
    month_info = get_month_from_text(user_input)
    if month_info:
        year, month = month_info
        first_day = f"{year}-{month:02d}-01"
        last_day = f"{year}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}"
        query_json["start_date"] = first_day
        if not query_json.get("end_date"):
            query_json["end_date"] = last_day

    # Destination detection
    dest_clean = normalize_destination(query_json.get("destination"))
    if not dest_clean:
        dest_from_input = extract_destination_from_input(user_input)
        if dest_from_input:
            dest_clean = dest_from_input
    if not dest_clean and query_json.get("type"):
        dest_clean = infer_destination_from_type(query_json.get("type"))
    query_json["destination"] = dest_clean

    # Type fallback
    if not query_json.get("type"):
        type_from_input = extract_type_from_input(user_input)
        query_json["type"] = type_from_input

    # Max price fallback
    if not query_json.get("max_price"):
        price_from_input = extract_price_from_input(user_input)
        query_json["max_price"] = price_from_input

    print("✅ Normalized query →", query_json)

    # Execute DB query
    packages = Package.objects.all()
    if query_json.get("destination"):
        packages = packages.filter(destination__iexact=query_json["destination"])
    if query_json.get("type"):
        packages = packages.filter(type__iexact=query_json["type"])
    if query_json.get("max_price"):
        packages = packages.filter(price__lte=query_json["max_price"])
    if query_json.get("start_date"):
        packages = packages.filter(start_date__gte=query_json["start_date"])
    if query_json.get("end_date"):
        packages = packages.filter(end_date__lte=query_json["end_date"])

    return JsonResponse(list(packages.values()), safe=False)
