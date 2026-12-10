#!/usr/bin/env python3
"""Lấy báo cáo giá nhà Úc hàng tháng của PropTrack (PDF) → docs/data/bds_au.json.
Chỉ tải PDF khi có báo cáo mới; lỗi thì giữ file cũ. Cần: pip install pypdf"""
import io, json, re, urllib.request
from datetime import datetime, timezone
from pathlib import Path

PAGE = "https://www.proptrack.com.au/home-price-index/"
OUT = Path(__file__).parent / "docs" / "data" / "bds_au.json"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
# Tên vùng trong bảng "All dwellings" → tên tiếng Việt
VI = {"Sydney": "Sydney", "Melbourne": "Melbourne", "Brisbane": "Brisbane", "Adelaide": "Adelaide",
      "Perth": "Perth", "Hobart": "Hobart", "Darwin": "Darwin", "Canberra": "Canberra",
      "Capital cities": "Các thủ phủ", "Regional NSW": "Vùng NSW", "Regional Vic": "Vùng VIC",
      "Regional Qld": "Vùng QLD", "Regional SA": "Vùng SA", "Regional WA": "Vùng WA",
      "Regional Tas": "Vùng TAS", "Regional NT": "Vùng NT", "Regional areas": "Các vùng ngoài thủ phủ",
      "National": "Toàn quốc"}
PCT = r"(-?\d+(?:\.\d+)?)%"
ROW = re.compile(rf"^({'|'.join(map(re.escape, VI))})\s+{PCT}\s+{PCT}\s+{PCT}\s+{PCT}\s+{PCT}\s+\$([\d,]+)\s*$", re.M)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def latest_pdf():
    html = get(PAGE).decode("utf-8", "ignore")
    # Danh sách "Archived Reports" xếp mới nhất trước; lấy link PDF đầu tiên có tên báo cáo giá nhà
    for u in re.findall(r'href="(https://www\.proptrack\.com\.au/wp-content/uploads/[^"]+\.pdf)"', html):
        if re.search(r"Home-?Price-?(Report|Index)", u, re.I) and not re.search(r"FAQ|Methodolog", u, re.I):
            return u


def parse(pdf_bytes):
    from pypdf import PdfReader
    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf_bytes)).pages)
    rows = []
    for m in ROW.finditer(text):
        name = m.group(1)
        if any(r["key"] == name for r in rows):  # chỉ lấy bảng đầu tiên (All dwellings)
            continue
        mom, yoy, peak, y5, y10 = (float(m.group(i)) for i in range(2, 7))
        rows.append({"key": name, "name": VI[name], "mom": mom, "yoy": yoy, "peak": peak,
                     "y5": y5, "y10": y10, "median": int(m.group(7).replace(",", ""))})
    month = re.search(r"Home Price Index\s*\n?\s*([A-Z][a-z]+ 20\d\d)", text)
    pub = re.search(r"Home Price Report:\s*(\d{1,2} [A-Z][a-z]+ 20\d\d)", text)
    return rows, month.group(1) if month else None, pub.group(1) if pub else None


def main():
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    try:
        url = latest_pdf()
    except Exception as e:
        print("Không đọc được trang PropTrack:", e); return
    if not url:
        print("Không tìm thấy link báo cáo"); return
    if url == old.get("pdf"):
        print("Chưa có báo cáo mới:", old.get("month")); return
    rows, month, pub = parse(get(url))
    if not any(r["key"] == "National" for r in rows):
        print("Không đọc được bảng số liệu trong", url); return
    m = datetime.strptime(month, "%B %Y") if month else None
    OUT.write_text(json.dumps({
        "source": "PropTrack Home Price Index", "page": PAGE, "pdf": url,
        "month": m.strftime("%m/%Y") if m else month,
        "published": datetime.strptime(pub, "%d %B %Y").strftime("%d/%m/%Y") if pub else None,
        "fetched": datetime.now(timezone.utc).isoformat(timespec="minutes"), "rows": rows,
    }, ensure_ascii=False, indent=1), "utf-8")
    print(f"Đã cập nhật BĐS Úc tháng {month}: {len(rows)} vùng")


if __name__ == "__main__":
    main()
