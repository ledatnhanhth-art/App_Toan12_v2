import os, re, sys, json, base64, datetime, subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ==============================================================================
# CẤU HÌNH CHẾ ĐỘ ĐÓNG / MỞ KHÓA CHO PHẦN "MÔ PHỎNG TRONG CÁC ĐỀ" (mo_phong/)
# ------------------------------------------------------------------------------
# Cách 1 (Sửa nhanh tại đây):
#   MO_PHONG_LOCKED = True   -> ĐÓNG / KHÓA phần Mô phỏng (học sinh không mở được)
#   MO_PHONG_LOCKED = False  -> MỞ KHÓA phần Mô phỏng (học sinh xem bình thường)
#
# Cách 2 (Chạy lệnh nhanh ở Terminal / CMD, tự động lưu lại cấu hình):
#   python build_app.py --khoa      (Đóng / khóa phần mô phỏng & cập nhật web)
#   python build_app.py --mo        (Mở khóa phần mô phỏng & cập nhật web)
#   python build_app.py --trangthai (Xem trạng thái hiện tại)
# ==============================================================================
MO_PHONG_LOCKED = True

# Mật khẩu mở khóa nhanh ngay trên web dành cho Giáo viên khi trình chiếu trên lớp.
# - Nhập mã (VD: "1234"): Khi đang đóng, GV bấm nút "Mở khóa" trên web để mở xem và bấm "Đóng lại" bất kỳ lúc nào.
# - Để trống "": Khóa cứng hoàn toàn, trên web sẽ không hiện nút mở khóa và không xuất đường dẫn file.
MO_PHONG_UNLOCK_CODE = "nhanle"

# Thông báo hiển thị cho học sinh khi phần mô phỏng đang đóng
MO_PHONG_LOCK_MESSAGE = "Phần mô phỏng đang tạm đóng. Giáo viên sẽ mở khóa khi giảng bài trên lớp."

# (Tùy chọn) Khóa riêng từng file khi MO_PHONG_LOCKED = False (ghi đúng tên file .html trong thư mục mo_phong/)
# Ví dụ: MO_PHONG_LOCKED_FILES = ["mo_phong_3d_flycam.html"]
MO_PHONG_LOCKED_FILES = []

# (Tùy chọn) Mở riêng từng file ngay cả khi MO_PHONG_LOCKED = True
# Ví dụ: MO_PHONG_UNLOCKED_FILES = ["mo_phong_xe_cuu_hoa.html"]
MO_PHONG_UNLOCKED_FILES = []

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

IGNORE_DIRS = {".git", ".github", "__pycache__", "node_modules", "assets", "_backup_truoc_khi_sua"}

def fnv1a_hex(text: str) -> str:
    """Hàm băm FNV-1a 32-bit khớp 100% giữa Python và JS (chạy tốt cả offline file://)."""
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"

def encode_file_path(path_str: str, secret: str) -> str:
    """Mã hóa nhẹ đường dẫn file khi đang khóa để học sinh không mở trực tiếp từ catalog.json."""
    if not secret:
        return ""
    data = path_str.encode("utf-8")
    key = ("MP_KEY:" + secret).encode("utf-8")
    out = bytes([data[i] ^ key[i % len(key)] for i in range(len(data))])
    return base64.b64encode(out).decode("ascii")

def persist_lock_flag(new_locked: bool):
    """Cập nhật dòng MO_PHONG_LOCKED trong chính file build_app.py khi dùng cờ --khoa / --mo."""
    script_path = os.path.abspath(__file__)
    try:
        with open(script_path, "r", encoding="utf-8") as f:
            src = f.read()
        updated, n = re.subn(
            r"^(MO_PHONG_LOCKED\s*=\s*)(True|False)\b",
            rf"\g<1>{'True' if new_locked else 'False'}",
            src,
            count=1,
            flags=re.MULTILINE
        )
        if n > 0 and updated != src:
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(updated)
    except Exception as e:
        print("[CANH BAO] Khong luu duoc trang thai vao build_app.py:", e)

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

def is_simulation_item_locked(fname: str, section_locked: bool) -> bool:
    low = fname.lower()
    unlocked_set = {x.strip().lower() for x in MO_PHONG_UNLOCKED_FILES if x.strip()}
    locked_set = {x.strip().lower() for x in MO_PHONG_LOCKED_FILES if x.strip()}
    if section_locked:
        return low not in unlocked_set
    return low in locked_set

def scan_category(cat_info, mo_phong_locked: bool):
    folder_id = cat_info["id"]
    folder_path = os.path.join(BASE_DIR, folder_id)
    os.makedirs(folder_path, exist_ok=True)
    files = [f for f in os.listdir(folder_path) if f.lower().endswith(".html")]
    files.sort(key=natural_key)

    now_ts = datetime.datetime.now().timestamp()
    is_sim_cat = (folder_id == "mo_phong")
    unlock_code = (MO_PHONG_UNLOCK_CODE or "").strip()

    items = []
    locked_count = 0
    for idx, fname in enumerate(files, start=1):
        fpath = os.path.join(folder_path, fname)
        mtime = os.path.getmtime(fpath)
        is_new = (now_ts - mtime) < (3 * 86400)
        rel_file = f"{folder_id}/{fname}"
        item_locked = is_simulation_item_locked(fname, mo_phong_locked) if is_sim_cat else False

        item_obj = {
            "id": f"{folder_id}__{os.path.splitext(fname)[0]}",
            "title": build_title(folder_id, fpath, fname, idx),
            "file": "" if item_locked else rel_file,
            "tag": detect_tag(fname, cat_info["default_tag"]),
            "is_new": is_new
        }
        if item_locked:
            locked_count += 1
            item_obj["locked"] = True
            if unlock_code:
                item_obj["file_enc"] = encode_file_path(rel_file, unlock_code)
        items.append(item_obj)

    cat_out = {
        "id": cat_info["id"],
        "name": cat_info["name"],
        "icon": cat_info["icon"],
        "desc": cat_info["desc"],
        "color": cat_info["color"],
        "btn_label": cat_info["btn_label"],
        "items": items
    }

    if is_sim_cat:
        cat_out["lock_control"] = True
        cat_out["locked"] = bool(mo_phong_locked)
        cat_out["locked_count"] = locked_count
        cat_out["lock_message"] = MO_PHONG_LOCK_MESSAGE
        cat_out["has_unlock_code"] = bool(unlock_code)
        cat_out["unlock_hash"] = fnv1a_hex("MP_SALT:" + unlock_code) if unlock_code else ""

    return cat_out

def main():
    args = [a.strip().lower() for a in sys.argv[1:]]
    mo_phong_locked = MO_PHONG_LOCKED

    if any(a in ("--trangthai", "--status") for a in args):
        st = "DANG DONG / KHOA" if mo_phong_locked else "DANG MO KHOA"
        print(f"[TRANG THAI MO PHONG] {st}")
        print(f"  - Ma mo khoa GV tren web: {'Co (' + str(len(MO_PHONG_UNLOCK_CODE.strip())) + ' ky tu)' if MO_PHONG_UNLOCK_CODE.strip() else 'Tat (Khoa cung)'}")
        return

    if any(a in ("--khoa", "--dong", "--lock") for a in args):
        mo_phong_locked = True
        persist_lock_flag(True)
        print("[CHE DO] Da chuyen phan Mo phong sang: DONG / KHOA")
    elif any(a in ("--mo", "--mokhoa", "--unlock") for a in args):
        mo_phong_locked = False
        persist_lock_flag(False)
        print("[CHE DO] Da chuyen phan Mo phong sang: MO KHOA")

    categories = []
    known_ids = set()

    # 1. Quét 4 thư mục chính
    for cat in DEFAULT_CATEGORIES:
        categories.append(scan_category(cat, mo_phong_locked))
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
                categories.append(scan_category(extra_cat, mo_phong_locked))

    catalog = {
        "updated_at": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        "categories": categories
    }

    # Ghi catalog.json (cho Web / GitHub Pages / Netlify)
    with open(os.path.join(BASE_DIR, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    # Ghi catalog_data.js (để mở trực tiếp index.html offline trên máy tính vẫn chạy được!)
    with open(os.path.join(BASE_DIR, "catalog_data.js"), "w", encoding="utf-8") as f:
        f.write("window.APP_CATALOG = " + json.dumps(catalog, ensure_ascii=False, indent=2) + ";\n")

    print("=== CAP NHAT DANH SACH THANH CONG ===")
    for c in categories:
        extra = ""
        if c["id"] == "mo_phong":
            status_txt = "DANG DONG/KHOA" if c.get("locked") else "DANG MO"
            extra = f"  [{status_txt} | Khoa {c.get('locked_count', 0)}/{len(c['items'])} file]"
        print(f"  - {c['name']} ({c['id']}/): {len(c['items'])} file{extra}")

    # Tự động push lên GitHub Pages nếu thư mục đã kết nối Git
    if os.path.isdir(os.path.join(BASE_DIR, ".git")):
        print("\n[GIT] Dang day ban cap nhat len GitHub Pages...")
        try:
            subprocess.run(["git", "add", "."], cwd=BASE_DIR, check=True)
            msg_state = "Khoa mo phong" if mo_phong_locked else "Mo khoa mo phong"
            res = subprocess.run(["git", "commit", "-m", f"Cap nhat danh muc ({msg_state}) {catalog['updated_at']}"], cwd=BASE_DIR)
            if res.returncode == 0:
                subprocess.run(["git", "push"], cwd=BASE_DIR, check=True)
                print("[THANH CONG] Web App da tu dong cap nhat tren mang!")
            else:
                print("[THONG BAO] Khong co thay doi moi.")
        except Exception as e:
            print("[LOI GIT]", e)
    else:
        print("\n[GOI Y] Co the mo thu index.html ngay tren may tinh, hoac day len GitHub Pages / Netlify.")

if __name__ == "__main__":
    main()
