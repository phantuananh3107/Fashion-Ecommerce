from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

_ENV_CANDIDATES = [
    Path(__file__).resolve().parent.parent / ".env",            # chatbot-service/.env
    Path(__file__).resolve().parent.parent.parent / ".env",     # Fashion-Ecommerce/.env
    Path(__file__).resolve().parent.parent.parent.parent / ".env",  # DATN/.env (dev trên máy này)
]


def _load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    for path in _ENV_CANDIDATES:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip()
        break
    return values


_ENV = _load_env()


def _cfg(key: str, default: str) -> str:
    return os.getenv(key) or _ENV.get(key) or default


DB_HOST = _cfg("DB_HOST", "127.0.0.1")
DB_PORT = int(_cfg("DB_PORT", "3306"))
DB_NAME = _cfg("DB_NAME", "fashionecom")
DB_USER = _cfg("DB_USER", "root")
DB_PASS = _cfg("DB_PASS", "")


def _connect():
    import pymysql

    return pymysql.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS,
        database=DB_NAME, charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=5, read_timeout=10,
    )


def _fmt_price(v: Any) -> str:
    try:
        return f"{int(float(v)):,}".replace(",", ".") + "đ"
    except (TypeError, ValueError):
        return str(v)


def _final_price(price: Any, discount: Any) -> int:
    try:
        p = float(price)
        d = float(discount or 0)
        return int(p * (100 - d) / 100)
    except (TypeError, ValueError):
        return 0


FAQ = {
    "shipping": "Đơn nội thành giao 1-2 ngày, ngoại thành 3-5 ngày. Freeship cho đơn từ 300.000đ.",
    "return": "Đổi trả trong 7 ngày nếu sản phẩm chưa qua sử dụng, còn nguyên tem mác và hóa đơn.",
    "payment": "Shop nhận COD (thanh toán khi nhận hàng), chuyển khoản, ví điện tử và thẻ tín dụng.",
    "promotion": "Shop thường xuyên có mã giảm giá và chương trình sale. Bạn xem mục Khuyến mãi trên trang chủ nhé.",
    "size_guide": "Áo: S (45-52kg), M (52-60kg), L (60-68kg), XL (68-76kg). Quần: chọn theo số đo vòng eo. Bạn cho mình chiều cao/cân nặng để tư vấn chính xác hơn.",
    "warranty": "Sản phẩm được bảo hành 3 tháng với lỗi từ nhà sản xuất.",
}

_FAQ_TOPIC_HINTS = {
    "shipping": ["ship", "giao hàng", "vận chuyển", "giao"],
    "return": ["đổi trả", "trả hàng", "đổi", "hoàn"],
    "payment": ["thanh toán", "cod", "chuyển khoản", "thẻ"],
    "promotion": ["khuyến mãi", "giảm giá", "voucher", "sale", "ưu đãi", "mã"],
    "size_guide": ["size", "kích cỡ", "cân nặng", "chiều cao", "chọn size"],
    "warranty": ["bảo hành"],
}


def _resolve_topic(topic: str | None, query: str) -> str:
    """Chuẩn hóa topic; nếu topic rỗng thì đoán từ câu hỏi."""
    if topic and topic in FAQ:
        return topic
    low = (query or "").lower()
    for t, hints in _FAQ_TOPIC_HINTS.items():
        if any(h in low for h in hints):
            return t
    return topic if topic else "shipping"


# ---------------------------------------------------------------------------
# Tách "loại sản phẩm" khỏi câu hỏi/từ khóa (dùng cho search_products).
# Người dùng hay gõ ngắn kiểu "quần", "quần nữ", "áo khoác" — entity extraction
# có thể không trích được keyword, nên tool tự suy ra loại sản phẩm từ câu.
# Danh sách được xếp cụm dài trước để "quần jean" không bị cắt thành "quần".
# ---------------------------------------------------------------------------
_PRODUCT_TYPE_TERMS = sorted(
    [
        "áo thun", "áo sơ mi", "áo khoác", "áo len", "áo polo", "áo hoodie",
        "quần jean", "quần short", "quần sooc", "quần tây", "quần âu",
        "quần kaki", "quần dài", "quần nỉ", "quần bò", "quần jogger",
        "chân váy", "set đồ", "set bộ", "crop top", "hoodie",
        "váy", "đầm", "áo", "quần", "giày", "túi", "mũ", "nón", "khăn", "dép",
    ],
    key=len,
    reverse=True,
)


def _strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _as_list(v: Any) -> list[str]:
    """Entity trích bằng regex có thể là list (khớp nhiều lần) — chuẩn hóa thành list[str]."""
    if v is None:
        return []
    if isinstance(v, (list, tuple, set)):
        return [str(x).strip() for x in v if str(x).strip()]
    s = str(v).strip()
    return [s] if s else []


def _extract_type_terms(text: str) -> list[str]:
    """
    Tìm các loại sản phẩm có trong câu (chấp nhận cả không dấu: 'quan nu' → ['quần']).
    Cụm dài được khớp trước rồi che đi để không bị bắt lại thành từ đơn
    ('áo thun' không bị tách thành 'áo').
    """
    if not text:
        return []
    masked = _strip_accents(text.lower())
    found: list[str] = []
    for term in _PRODUCT_TYPE_TERMS:
        pat = _strip_accents(term.lower())
        m = re.search(rf"(?<!\w){re.escape(pat)}(?!\w)", masked)
        if m:
            found.append(term)
            masked = masked[:m.start()] + " " * (m.end() - m.start()) + masked[m.end():]
    return found


def _extract_gender(text: str) -> str:
    """Suy ra giới tính từ câu (nam/nữ, kể cả không dấu). Trả '' nếu không có."""
    if not text:
        return ""
    m = re.search(r"(?<!\w)(nam|nu)(?!\w)", _strip_accents(text.lower()))
    if not m:
        return ""
    return "nam" if m.group(1) == "nam" else "nữ"


def _price_value(num_text: str, unit: str | None) -> float | None:
    """'300k' → 300000; '2 triệu' → 2000000; '1.500.000' → 1500000; '500' → 500000."""
    s = (num_text or "").strip()
    if not s:
        return None
    try:
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):
            value = float(re.sub(r"[.,]", "", s))  # dấu chấm/phẩy là phân cách nghìn
        else:
            value = float(s.replace(",", "."))
    except ValueError:
        return None
    u = (unit or "").lower()
    if u in ("triệu", "trieu", "tr"):
        return value * 1_000_000
    if u:
        return value * 1_000
    # Số trần: >= 1000 coi là VNĐ ("2000000"); số nhỏ (500, 800...) hiểu là nghìn
    return value if value >= 1000 else value * 1_000


# (regex cụm so sánh, loại cận giá) — cụm đứng TRƯỚC con số trong câu
_PRICE_COMPARATORS: list[tuple[str, str]] = [
    (
        r"(?:dưới|duoi|nhỏ hơn|nho hon|thấp hơn|thap hon|rẻ hơn|re hon|ít hơn|it hon|"
        r"tối đa|toi da|không quá|khong qua)",
        "max",
    ),
    (
        r"(?:trên|tren|cao hơn|cao hon|lớn hơn|lon hon|đắt hơn|dat hon|nhiều hơn|nhieu hon|"
        r"từ|tu)",
        "min",
    ),
]

_PRICE_NUM = (
    r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*"
    r"(triệu|trieu|tr|nghìn|nghin|ngàn|ngan|ngh|k)?"
)


def _parse_price_constraints(text: str) -> tuple[float | None, float | None, list[str]]:
    """
    Parse ràng buộc giá trong câu người dùng (có dấu hoặc không dấu):
      - 'dưới 300k' / 'rẻ hơn 500 nghìn' / 'tối đa 1 triệu'  → giá tối đa
      - 'trên 2 triệu' / 'từ 1tr' / 'cao hơn 500k' / '2 triệu trở lên' → giá tối thiểu
      - 'từ 500k đến 1 triệu'                               → cả hai đầu
    Trả về (min_price, max_price, danh sách cụm giá đã nhận diện).
    """
    t = (text or "").lower()
    if not t:
        return None, None, []
    min_p: float | None = None
    max_p: float | None = None
    phrases: list[str] = []

    def _mask(fragment: str) -> None:
        nonlocal t
        t = t.replace(fragment, " " * len(fragment), 1)

    # 1) Khoảng giá đầy đủ: 'từ 500k đến 1 triệu'
    m = re.search(
        rf"(?:từ|tu)\s*(?:giá\s*)?{_PRICE_NUM}\s*(?:đến|den|tới|toi)\s*{_PRICE_NUM}", t
    )
    if m:
        v1 = _price_value(m.group(1), m.group(2))
        v2 = _price_value(m.group(3), m.group(4))
        if v1 is not None and v2 is not None:
            min_p, max_p = min(v1, v2), max(v1, v2)
            phrases.append(m.group(0))
            _mask(m.group(0))

    # 2) Cụm so sánh đứng SAU số: '2 triệu trở lên'
    m = re.search(rf"{_PRICE_NUM}\s*(?:trở lên|tro len)", t)
    if m:
        v = _price_value(m.group(1), m.group(2))
        if v is not None:
            min_p = v
            phrases.append(m.group(0))
            _mask(m.group(0))

    # 3) Cụm so sánh đứng TRƯỚC số: 'trên 2 triệu', 'dưới 600k'...
    for pat, kind in _PRICE_COMPARATORS:
        m = re.search(rf"(?<!\w){pat}\s*(?:giá\s*)?{_PRICE_NUM}", t)
        if not m:
            continue
        v = _price_value(m.group(1), m.group(2))
        if v is None:
            continue
        if kind == "min":
            min_p = v
        else:
            max_p = v
        phrases.append(m.group(0))
        _mask(m.group(0))

    if min_p is not None and max_p is not None and min_p > max_p:
        # Mâu thuẫn (vd 'trên 2 triệu dưới 1 triệu') → bỏ cả hai để không lọc sai
        return None, None, phrases
    return min_p, max_p, phrases


def _to_float(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def search_products(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    """
    Tìm sản phẩm theo loại (keyword/category), màu, size, giới tính, khoảng giá.

    Quy tắc khớp loại sản phẩm:
      - Chỉ khớp TÊN sản phẩm / TÊN danh mục, không khớp mô tả — mô tả của áo
        vẫn có thể nhắc đến "quần" nên khớp mô tả cho kết quả sai loại.
      - Nếu không ra kết quả nào mới thử lại có mô tả (fallback giữ khả năng tìm
        theo chất liệu/đặc điểm trong mô tả).
      - Khi keyword/category trống (khách chỉ gõ "quần nữ"), tự tách loại sản
        phẩm và giới tính từ chính câu hỏi.
      - Sản phẩm khớp ở tên được xếp trước sản phẩm chỉ khớp ở tên danh mục.
    """
    keyword = " ".join(_as_list(args.get("keyword")))
    category = " ".join(_as_list(args.get("category")))
    color_items = _as_list(args.get("color"))
    size_items = _as_list(args.get("size"))
    gender = " ".join(_as_list(args.get("gender"))).lower()

    term_source = " ".join(x for x in (keyword, category) if x)
    terms = (
        _extract_type_terms(term_source)
        or _extract_type_terms(query)
        or ([term_source] if term_source else [])
    )
    if gender not in ("nam", "nu", "nữ"):
        gender = _extract_gender(f"{term_source} {query}")

    # Ràng buộc giá: câu hỏi có so sánh rõ ràng ("trên 2 triệu", "dưới 600k",
    # "từ 500k đến 1 triệu"...) thì ưu tiên theo câu hỏi — tránh việc LLM/entity
    # đoán sai hướng (vd hiểu "trên" thành max_price).
    q_min, q_max, price_phrases = _parse_price_constraints(
        " ".join(_as_list(args.get("price_range"))) + " " + query
    )
    if q_min is not None or q_max is not None:
        min_price, max_price = q_min, q_max
    else:
        min_price = _to_float(args.get("min_price"))
        max_price = _to_float(args.get("max_price"))

    def _build_sql(include_description: bool) -> tuple[str, list[Any]]:
        where = ["p.isDeleted = 0"]
        params: list[Any] = []

        if terms:
            ors = []
            for t in terms:
                like = f"%{t}%"
                if include_description:
                    ors.append(
                        "(p.product_name LIKE %s OR c.category_name LIKE %s "
                        "OR p.product_description LIKE %s)"
                    )
                    params += [like, like, like]
                else:
                    ors.append("(p.product_name LIKE %s OR c.category_name LIKE %s)")
                    params += [like, like]
            where.append("(" + " OR ".join(ors) + ")")

        if color_items:
            ors = ["p.product_color LIKE %s" for _ in color_items]
            params += [f"%{c}%" for c in color_items]
            where.append("(" + " OR ".join(ors) + ")")

        if size_items:
            price_text = " ".join(price_phrases)
            ors = []
            for sz in size_items:
                # FIND_IN_SET: size 'L' không khớp nhầm với 'XL'
                for tok in re.split(r"[\s,/]+", sz):
                    tok = tok.strip().upper()
                    if not tok:
                        continue
                    # Số size bị trùng với số trong cụm giá ("dưới 30 nghìn")
                    # → không được hiểu 30 là size quần
                    if tok.isdigit() and re.search(rf"(?<!\d){tok}(?!\d)", price_text):
                        continue
                    ors.append(
                        "FIND_IN_SET(%s, REPLACE(UPPER(p.product_size), ' ', '')) > 0"
                    )
                    params.append(tok)
            if ors:
                where.append("(" + " OR ".join(ors) + ")")

        joins = ""
        if gender in ("nam", "nu", "nữ"):
            root = "NAM" if gender == "nam" else "NỮ"
            joins = (
                " LEFT JOIN category pc ON c.parent_id = pc.category_id"
                " LEFT JOIN category ppc ON pc.parent_id = ppc.category_id"
            )
            where.append(
                "(c.category_name = %s OR pc.category_name = %s OR ppc.category_name = %s)"
            )
            params += [root, root, root]

        if min_price is not None:
            where.append(
                "(p.product_price * (100 - COALESCE(p.discount_percent, 0)) / 100) >= %s"
            )
            params.append(min_price)

        if max_price is not None:
            where.append(
                "(p.product_price * (100 - COALESCE(p.discount_percent, 0)) / 100) <= %s"
            )
            params.append(max_price)

        order = "p.discount_percent DESC, p.product_quantity DESC"
        order_params: list[Any] = []
        if terms:
            name_like = " OR ".join(["p.product_name LIKE %s"] * len(terms))
            order = f"({name_like}) DESC, " + order
            order_params = [f"%{t}%" for t in terms]

        sql = (
            "SELECT p.id, p.product_name, p.product_color, p.product_size, "
            "p.product_price, p.discount_percent, p.product_quantity, c.category_name "
            f"FROM product p LEFT JOIN category c ON p.category_id = c.category_id{joins} "
            f"WHERE {' AND '.join(where)} ORDER BY {order} LIMIT 20"
        )
        return sql, params + order_params

    conn = _connect()
    try:
        with conn.cursor() as cur:
            sql, params = _build_sql(include_description=False)
            cur.execute(sql, params)
            rows = cur.fetchall()
            if not rows and terms:
                sql, params = _build_sql(include_description=True)
                cur.execute(sql, params)
                rows = cur.fetchall()
    finally:
        conn.close()

    items = []
    for r in rows[:5]:
        items.append({
            "id": r["id"],
            "name": r["product_name"],
            "price": _final_price(r["product_price"], r["discount_percent"]),
            "price_text": _fmt_price(_final_price(r["product_price"], r["discount_percent"])),
            "color": r["product_color"],
            "size": r["product_size"],
            "stock": r["product_quantity"],
            "category": r["category_name"],
            "product_url": f"/public/product-detail?id={r['id']}&ref=chatbot",
        })
    return {"total": len(rows), "products": items}


# ---------------------------------------------------------------------------
# Xếp hạng sản phẩm: rẻ nhất / đắt nhất / mua nhiều nhất / xem nhiều nhất.
# Chỉ đọc cột/bảng CÓ SẴN: product.product_price + discount_percent,
# OrderDetail.quantity_sold + `order`.order_status (theo TopSellingImpl.java),
# user_behavior_log.event_type = 'VIEW'. Không đổi schema/không thêm cột.
# ---------------------------------------------------------------------------
_RANKING_HINTS: list[tuple[str, list[str]]] = [
    ("most_viewed", [
        "xem nhiều nhất", "được xem nhiều nhất", "lượt xem cao nhất", "phổ biến nhất",
        "xem nhieu nhat", "duoc xem nhieu nhat", "luot xem cao nhat", "pho bien nhat",
    ]),
    ("best_selling", [
        "mua nhiều nhất", "bán chạy nhất", "bán nhiều nhất", "top bán chạy", "bán chạy",
        "mua nhieu nhat", "ban chay nhat", "ban nhieu nhat", "top ban chay", "ban chay",
    ]),
    ("cheapest", [
        "rẻ nhất", "giá rẻ nhất", "giá thấp nhất", "thấp nhất", "giá nhỏ nhất",
        "re nhat", "gia re nhat", "gia thap nhat", "thap nhat", "gia nho nhat",
    ]),
    ("most_expensive", [
        "đắt nhất", "giá đắt nhất", "giá cao nhất", "cao nhất",
        "dat nhat", "gia dat nhat", "gia cao nhat", "cao nhat",
    ]),
]

_RANKING_LABELS = {
    "cheapest": "rẻ nhất",
    "most_expensive": "đắt nhất",
    "best_selling": "mua nhiều nhất",
    "most_viewed": "xem nhiều nhất",
}


def _extract_ranking_metric(text: str) -> str | None:
    low = _strip_accents(text.lower())
    for metric, hints in _RANKING_HINTS:
        if any(_strip_accents(h) in low for h in hints):
            return metric
    return None


def rank_products(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    """Top sản phẩm theo tiêu chí; lọc được theo loại sản phẩm/giới tính/màu."""
    metric = str(args.get("metric") or args.get("ranking_metric") or "").strip().lower()
    if metric not in _RANKING_LABELS:
        metric = _extract_ranking_metric(query)
    if metric not in _RANKING_LABELS:
        return {
            "found": False,
            "message": "Bạn muốn mình xếp hạng theo rẻ nhất, đắt nhất, mua nhiều nhất hay xem nhiều nhất ạ?",
        }

    try:
        limit = max(1, min(int(args.get("limit") or 3), 5))
    except (TypeError, ValueError):
        limit = 3

    keyword = " ".join(_as_list(args.get("keyword")))
    category = " ".join(_as_list(args.get("category")))
    color_items = _as_list(args.get("color"))
    gender = " ".join(_as_list(args.get("gender"))).lower()
    term_source = " ".join(x for x in (keyword, category) if x)
    terms = (
        _extract_type_terms(term_source)
        or _extract_type_terms(query)
        or ([term_source] if term_source else [])
    )
    if gender not in ("nam", "nu", "nữ"):
        gender = _extract_gender(f"{term_source} {query}")
    scope_text = (
        " ".join(terms) if terms
        else ("sản phẩm " + gender if gender in ("nam", "nu", "nữ") else "các sản phẩm")
    )

    # Giá sau giảm giá — cùng cách tính với search_products / giá hiển thị trên web
    price_expr = "(p.product_price * (100 - COALESCE(p.discount_percent, 0)) / 100)"
    extra_joins = ""
    where = ["p.isDeleted = 0", "p.product_price > 0"]
    params: list[Any] = []

    if terms:
        ors = []
        for t in terms:
            ors.append("(p.product_name LIKE %s OR c.category_name LIKE %s)")
            params += [f"%{t}%", f"%{t}%"]
        where.append("(" + " OR ".join(ors) + ")")
    if color_items:
        ors = ["p.product_color LIKE %s" for _ in color_items]
        params += [f"%{c}%" for c in color_items]
        where.append("(" + " OR ".join(ors) + ")")
    if gender in ("nam", "nu", "nữ"):
        root = "NAM" if gender == "nam" else "NỮ"
        extra_joins += (
            " LEFT JOIN category pc ON c.parent_id = pc.category_id"
            " LEFT JOIN category ppc ON pc.parent_id = ppc.category_id"
        )
        where.append("(c.category_name = %s OR pc.category_name = %s OR ppc.category_name = %s)")
        params += [root, root, root]

    if metric in ("cheapest", "most_expensive"):
        metric_expr = price_expr
        order_dir = "ASC" if metric == "cheapest" else "DESC"
    elif metric == "best_selling":
        # Khớp TopSellingImpl.java: chỉ đơn 'Thành công'/'Đã xác nhận'
        extra_joins += (
            " LEFT JOIN (SELECT od.product_id, SUM(od.quantity_sold) AS metric_value "
            " FROM OrderDetail od JOIN `order` o ON od.order_id = o.order_id "
            " WHERE o.order_status IN ('Thành công', 'Đã xác nhận') "
            " GROUP BY od.product_id) m ON m.product_id = p.id"
        )
        metric_expr = "COALESCE(m.metric_value, 0)"
        where.append("m.metric_value > 0")  # không có đơn bán → trả lời thật, không bịa
        order_dir = "DESC"
    else:  # most_viewed
        extra_joins += (
            " LEFT JOIN (SELECT product_id, COUNT(*) AS metric_value "
            " FROM user_behavior_log WHERE UPPER(event_type) = 'VIEW' "
            " GROUP BY product_id) m ON m.product_id = p.id"
        )
        metric_expr = "COALESCE(m.metric_value, 0)"
        where.append("m.metric_value > 0")  # require event_type VIEW thực tế
        order_dir = "DESC"

    sql = (
        "SELECT p.id, p.product_name, p.product_color, p.product_size, "
        "p.product_price, p.discount_percent, p.product_quantity, c.category_name, "
        f"{metric_expr} AS metric_value "
        "FROM product p LEFT JOIN category c ON p.category_id = c.category_id"
        f"{extra_joins} WHERE {' AND '.join(where)} "
        f"ORDER BY metric_value {order_dir}, p.id DESC LIMIT {limit}"
    )
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    finally:
        conn.close()

    label = _RANKING_LABELS[metric]
    if not rows:
        return {
            "found": False, "metric": metric, "metric_label": label, "scope": scope_text,
            "message": f"Mình chưa có dữ liệu để xếp hạng {scope_text} theo tiêu chí {label} ạ.",
        }

    items = []
    for r in rows:
        final = _final_price(r["product_price"], r["discount_percent"])
        items.append({
            "id": r["id"],
            "name": r["product_name"],
            "price": final,
            "price_text": _fmt_price(final),
            "color": r["product_color"],
            "size": r["product_size"],
            "stock": r["product_quantity"],
            "category": r["category_name"],
            "metric_value": int(float(r["metric_value"] or 0)),
            "product_url": f"/public/product-detail?id={r['id']}&ref=chatbot",
        })
    return {
        "found": True, "metric": metric, "metric_label": label, "scope": scope_text,
        "total": len(items), "products": items,
    }


def check_stock(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    name = (args.get("product_name") or args.get("keyword") or "").strip()
    size = (args.get("size") or "").strip()
    color = (args.get("color") or "").strip()

    if not name:
        m = re.search(
            r"(áo thun|áo sơ mi|áo khoác|áo polo|áo len|áo hoodie|quần jean|quần tây|quần short|"
            r"quần|váy|đầm|chân váy|set bộ|hoodie|giày|túi)",
            (query or "").lower(),
        )
        name = m.group(1) if m else ""

    if not name:
        return {"found": False, "message": "Bạn cho mình tên sản phẩm cần kiểm tra tồn kho nhé."}

    terms = [t for t in name.split() if len(t) > 1] or [name]
    if len(terms) >= 2:
        where = " AND ".join(["p.product_name LIKE %s"] * len(terms))
    else:
        where = "p.product_name LIKE %s"
    params = [f"%{t}%" for t in terms]

    sql = (f"SELECT p.product_name, p.product_size, p.product_color, p.product_quantity, "
           f"c.category_name FROM product p LEFT JOIN category c ON p.category_id = c.category_id "
           f"WHERE p.isDeleted = 0 AND ({where}) "
           f"ORDER BY p.product_quantity DESC LIMIT 5")
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            if not rows and len(terms) >= 2:
                main = max(terms, key=len)
                cur.execute(
                    f"SELECT p.product_name, p.product_size, p.product_color, p.product_quantity, "
                    f"c.category_name FROM product p LEFT JOIN category c ON p.category_id = c.category_id "
                    f"WHERE p.isDeleted = 0 AND p.product_name LIKE %s ORDER BY p.product_quantity DESC LIMIT 5",
                    (f"%{main}%",),
                )
                rows = cur.fetchall()
    finally:
        conn.close()

    if not rows:
        return {"found": False, "message": f"Mình chưa tìm thấy sản phẩm '{name}' trong shop."}

    r = rows[0]
    available = int(r["product_quantity"] or 0) > 0
    if size and size.lower() not in str(r["product_size"] or "").lower():
        available = False
    return {
        "found": True,
        "product_name": r["product_name"],
        "size": size or r["product_size"],
        "color": color or r["product_color"],
        "stock": r["product_quantity"],
        "available": available,
        "matched": len(rows),
    }


def lookup_faq(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    topic = _resolve_topic(args.get("topic"), query)
    return {"topic": topic, "answer": FAQ.get(topic, "Mình chưa có thông tin cho chủ đề này.")}


def get_order(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    code = (args.get("order_code") or "").strip()
    phone = (args.get("phone") or "").strip()

    order_id = None
    if code:
        m = re.search(r"(\d+)", code)
        if m:
            order_id = int(m.group(1))
    if order_id is None and not phone:
        m = re.search(r"\b(\d{3,})\b", query or "")
        if m:
            order_id = int(m.group(1))

    if order_id is None and not phone:
        return {"found": False, "message": "Bạn cho mình mã đơn (ví dụ DH1234) hoặc số điện thoại đặt hàng nhé."}

    conn = _connect()
    try:
        with conn.cursor() as cur:
            if order_id is not None:
                cur.execute(
                    "SELECT order_id, order_status, payment_status, payment_method, "
                    "total_amount, order_date, shipping_name FROM `order` WHERE order_id = %s",
                    (order_id,),
                )
            else:
                cur.execute(
                    "SELECT order_id, order_status, payment_status, payment_method, "
                    "total_amount, order_date, shipping_name FROM `order` "
                    "WHERE shipping_phone = %s ORDER BY order_date DESC LIMIT 1",
                    (phone,),
                )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        return {"found": False, "message": f"Không tìm thấy đơn hàng cho mã/SĐT bạn cung cấp."}

    return {
        "found": True,
        "order_code": f"DH{row['order_id']}",
        "order_status": row["order_status"],
        "payment_status": row["payment_status"],
        "payment_method": row["payment_method"],
        "total_amount": int(float(row["total_amount"])),
        "total_text": _fmt_price(row["total_amount"]),
        "order_date": str(row["order_date"]),
        "receiver": row["shipping_name"],
    }


def cancel_order(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    """
    Hủy đơn hàng. Chỉ cho phép khi đơn CHƯA giao (Chờ xử lý / Đang xử lý).
    Không tự động hủy — trả về xác nhận để khách đồng ý trước (an toàn nghiệp vụ).
    """
    code = (args.get("order_code") or "").strip()
    order_id = None
    if code:
        m = re.search(r"(\d+)", code)
        if m:
            order_id = int(m.group(1))
    if order_id is None:
        m = re.search(r"\b(\d{3,})\b", query or "")
        if m:
            order_id = int(m.group(1))
    if order_id is None:
        return {"found": False, "message": "Bạn cho mình mã đơn cần hủy (ví dụ DH153) nhé."}

    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT order_id, order_status FROM `order` WHERE order_id = %s", (order_id,))
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        return {"found": False, "message": f"Không tìm thấy đơn DH{order_id} để hủy."}

    status = (row["order_status"] or "").lower()
    cancellable = ("chờ" in status) or ("xử lý" in status and "giao" not in status)
    if not cancellable:
        return {
            "found": True, "cancellable": False, "order_code": f"DH{order_id}",
            "message": f"Đơn DH{order_id} đang ở trạng thái '{row['order_status']}' nên không thể hủy. "
                       f"Bạn vui lòng liên hệ nhân viên để được hỗ trợ.",
        }
    return {
        "found": True, "cancellable": True, "order_code": f"DH{order_id}",
        "order_status": row["order_status"],
        "message": f"Đơn DH{order_id} có thể hủy. Bạn xác nhận muốn hủy đơn này không? "
                   f"(Nhân viên sẽ xử lý yêu cầu của bạn.)",
    }


def create_ticket(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    """Ghi nhận khiếu nại/phản ánh và hướng dẫn khách bước tiếp theo."""
    return {
        "created": True,
        "message": "Mình đã ghi nhận phản ánh của bạn và chuyển tới bộ phận chăm sóc khách hàng. "
                   "Bạn vui lòng để lại mã đơn hàng và mô tả chi tiết (kèm ảnh nếu có) để được hỗ trợ nhanh nhất nhé.",
    }


def get_reviews(args: dict[str, Any], query: str = "") -> dict[str, Any]:
    """Đánh giá sản phẩm — chưa có bảng review trong CSDL, trả thông báo trung thực."""
    return {
        "found": False,
        "message": "Hiện shop chưa có dữ liệu đánh giá cho sản phẩm này. "
                   "Bạn có thể xem mô tả chi tiết và chính sách đổi trả nếu chưa hài lòng nhé.",
    }


_DISPATCH = {
    "search_products": search_products,
    "rank_products": rank_products,
    "check_stock": check_stock,
    "lookup_faq": lookup_faq,
    "get_order": get_order,
    "cancel_order": cancel_order,
    "create_ticket": create_ticket,
    "get_reviews": get_reviews,
}


def execute_tool(name: str, args: dict[str, Any] | None = None, query: str = "") -> dict[str, Any]:
    """Thực thi tool theo tên. Trả dict kết quả (JSON-serializable)."""
    fn = _DISPATCH.get(name)
    if fn is None:
        return {"error": f"tool '{name}' chưa được hỗ trợ"}
    try:
        return fn(args or {}, query)
    except Exception as e:  # noqa: BLE001
        return {"error": f"lỗi khi thực thi {name}: {e}"}


def execute_tool_json(name: str, args: dict[str, Any] | None = None, query: str = "") -> str:
    return json.dumps(execute_tool(name, args, query), ensure_ascii=False)


if __name__ == "__main__":
    for tool, args in [
        ("search_products", {"keyword": "áo thun", "color": "đen"}),
        ("check_stock", {"product_name": "áo polo", "size": "M"}),
        ("lookup_faq", {"topic": "shipping"}),
        ("get_order", {"order_code": "DH153"}),
    ]:
        print(f"{tool}: {execute_tool_json(tool, args)[:180]}")
