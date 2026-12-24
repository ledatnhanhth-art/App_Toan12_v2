import os, re, json, datetime, subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 4 danh mục mặc định cố định thứ tự
DEFAULT_CATEGORIES = [
    {
        "id": "de_12hk1_so_ag",
        "name": "Đề 12 HK1 Sở AG",
        "icon": "📝",
        "desc": "Bộ đề ôn tập cuối HK1 Toán 12 – Sở GD&ĐT An Giang",
        "color": "blue",
        "default_tag": "Sở An Giang",
        "btn_label": "✍ Làm bài ngay"
    },
    {
        "id": "de_cac_so_da_thi",
        "name": "Đề các Sở đã thi",
        "icon": "🏛️",
        "desc": "Tuyển chọn đề chính thức các Sở GD&ĐT trên cả nước",
        "color": "indigo",
        "default_tag": "Đề các Sở",
        "btn_label": "✍ Làm bài ngay"
    },
    {
        "id": "de_tn_thpt",
        "name": "Đề TN THPT",
        "icon": "🎓",
        "desc": "Đề luyện thi Tốt nghiệp THPT chuẩn cấu trúc BGD 2025",
        "color": "amber",
        "default_tag": "TN THPT",
        "btn_label": "✍ Làm bài ngay"
    },
    {
        "id": "mo_phong",
        "name": "Mô phỏng trong các đề",
        "icon": "🧊",
        "desc": "Mô phỏng trực quan 2D / 3D các bài toán thực tế",
        "color": "teal",
        "default_tag": "Mô phỏng",
        "btn_label": "▶ Xem mô phỏng"
    }
]

IGNORE_DIRS = {".git", ".github", "__pycache__", "node_modules", "assets"}

def natural_key(text):
    return [int(c) if c.isdigit() else c.lower() for c in re.split(r"(\d+)", text)]

def extract_title(filepath, fallback_name):
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            head = f.read(8000)
        m = re.search(r"<title[^>]*>(.*?)</title>", head, re.IGNORECASE | re.DOTALL)
        if m:
            t = re.sub(r"\s+", " ", m.group(1)).strip()
            if t and len(t) >= 3:
                return t
    except Exception:
        pass
    name = os.path.splitext(fallback_name)[0].replace("_", " ").replace("-", " ")
    return name.strip().capitalize()

def build_title(folder_id, filepath, fname, idx):
    # Tự động đặt tên cho mục Đề 12 HK1 Sở AG: de1_AG.html -> Đề Số 1 HK1 An Giang
    if folder_id == "de_12hk1_so_ag":
        stem = os.path.splitext(fname)[0]
        m = re.search(r"de[_\-\s]*(\d+)", stem, re.IGNORECASE) or re.search(r"(\d+)", stem)
        so_de = m.group(1) if m else str(idx)
        return f"Đề Số {so_de} HK1 An Giang"
    # Các thư mục còn lại giữ nguyên cách lấy từ thẻ <title>
    return extract_title(filepath, fname)

def detect_tag(fname, default_tag):
    low = fname.lower()
    if "3d" in low: return "Mô phỏng 3D"
    if "2d" in low: return "Mô phỏng 2D"
    if "vsat" in low or "v-sat" in low: return "V-SAT"
    if "hcm" in low: return "Sở TP.HCM"
    if "hanoi" in low or "ha_noi" in low: return "Sở Hà Nội"
    if "dong_nai" in low or "dongnai" in low: return "Sở Đồng Nai"
    if "khanh_hoa" in low: return "Sở Khánh Hòa"
    if "lang_son" in low: return "Sở Lạng Sơn"
    if "ha_tinh" in low: return "Sở Hà Tĩnh"
    return default_tag

def scan_category(cat_info):
    folder_id = cat_info["id"]
    folder_path = os.path.join(BASE_DIR, folder_id)
    os.makedirs(folder_path, exist_ok=True)
    files = [f for f in os.listdir(folder_path) if f.lower().endswith(".html")]
    files.sort(key=natural_key)

    now_ts = datetime.datetime.now().timestamp()
    items = []
    for idx, fname in enumerate(files, start=1):
        fpath = os.path.join(folder_path, fname)
        mtime = os.path.getmtime(fpath)
        is_new = (now_ts - mtime) < (3 * 86400)
        items.append({
            "id": f"{folder_id}__{os.path.splitext(fname)[0]}",
            "title": build_title(folder_id, fpath, fname, idx),
            "file": f"{folder_id}/{fname}",
            "tag": detect_tag(fname, cat_info["default_tag"]),
            "is_new": is_new
        })
    return {
        "id": cat_info["id"],
        "name": cat_info["name"],
        "icon": cat_info["icon"],
        "desc": cat_info["desc"],
        "color": cat_info["color"],
        "btn_label": cat_info["btn_label"],
        "items": items
    }

def main():
    categories = []
    known_ids = set()

    # 1. Quét 4 thư mục chính
    for cat in DEFAULT_CATEGORIES:
        categories.append(scan_category(cat))
        known_ids.add(cat["id"])

    # 2. Tự động nhận diện thêm các thư mục mới do thầy tạo thêm nếu có chứa file .html
    for entry in sorted(os.listdir(BASE_DIR), key=natural_key):
        full = os.path.join(BASE_DIR, entry)
        if os.path.isdir(full) and entry not in known_ids and entry not in IGNORE_DIRS and not entry.startswith("."):
            htmls = [f for f in os.listdir(full) if f.lower().endswith(".html")]
            if htmls:
                pretty_name = entry.replace("_", " ").replace("-", " ").strip().title()
                extra_cat = {
                    "id": entry,
                    "name": pretty_name,
                    "icon": "📂",
                    "desc": f"Danh mục mở rộng: {pretty_name}",
                    "color": "purple",
                    "default_tag": pretty_name,
                    "btn_label": "▶ Mở tài liệu"
                }
                categories.append(scan_category(extra_cat))

    catalog = {
        "updated_at": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        "categories": categories
    }

    # Ghi catalog.json (cho Web / GitHub Pages / Netlify)
    with open(os.path.join(BASE_DIR, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    # Ghi catalog_data.js (để thầy mở trực tiếp index.html offline trên máy tính vẫn chạy được!)
    with open(os.path.join(BASE_DIR, "catalog_data.js"), "w", encoding="utf-8") as f:
        f.write("window.APP_CATALOG = " + json.dumps(catalog, ensure_ascii=False, indent=2) + ";\n")

    print("=== CAP NHAT DANH SACH THANH CONG ===")
    for c in categories:
        print(f"  - {c['name']} ({c['id']}/): {len(c['items'])} file")

    # Tự động push lên GitHub Pages nếu thư mục đã kết nối Git
    if os.path.isdir(os.path.join(BASE_DIR, ".git")):
        print("\n[GIT] Dang day ban cap nhat len GitHub Pages...")
        try:
            subprocess.run(["git", "add", "."], cwd=BASE_DIR, check=True)
            res = subprocess.run(["git", "commit", "-m", f"Cap nhat danh muc {catalog['updated_at']}"], cwd=BASE_DIR)
            if res.returncode == 0:
                subprocess.run(["git", "push"], cwd=BASE_DIR, check=True)
                print("[THANH CONG] Web App da tu dong cap nhat tren mang!")
            else:
                print("[THONG BAO] Khong co thay doi moi.")
        except Exception as e:
            print("[LOI GIT]", e)
    else:
        print("\n[GOI Y] Thay co the mo thu index.html ngay tren may tinh, hoac keo tha thu muc len Netlify / ket noi GitHub Pages de lay link gui Zalo & Facebook.")

if __name__ == "__main__":
    main()