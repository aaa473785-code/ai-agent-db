"""
デモ用SQLiteデータベースの初期化
製造業向け：商品マスタ、在庫、発注履歴、取引先
"""
import sqlite3
import os

DB_PATH = "demo.db"

def setup():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # 商品マスタ
    c.execute("""
    CREATE TABLE products (
        product_code TEXT PRIMARY KEY,
        product_name TEXT NOT NULL,
        category TEXT,
        unit_price INTEGER,
        reorder_point INTEGER,
        lead_time_days INTEGER
    )""")

    products = [
        ("ABC-1234", "精密ベアリング A型", "部品", 2500, 50, 7),
        ("ABC-1235", "精密ベアリング B型", "部品", 3200, 30, 7),
        ("DEF-5678", "油圧シリンダー 200mm", "部品", 18000, 10, 14),
        ("GHI-9012", "制御基板 Rev.3", "電子部品", 8500, 20, 21),
        ("JKL-3456", "防振ゴム M10", "消耗品", 450, 200, 5),
        ("MNO-7890", "切削オイル ISO VG68 20L", "消耗品", 6800, 15, 3),
        ("PQR-1111", "安全メガネ クリア", "保護具", 1200, 100, 5),
        ("STU-2222", "防毒マスク 有機ガス用", "保護具", 3800, 50, 7),
        ("VWX-3333", "フィルターエレメント PRS用", "保守部品", 12000, 5, 14),
        ("YZA-4444", "タッチパネル CNC-200用", "保守部品", 45000, 3, 30),
    ]
    c.executemany("INSERT INTO products VALUES (?,?,?,?,?,?)", products)

    # 在庫
    c.execute("""
    CREATE TABLE inventory (
        product_code TEXT PRIMARY KEY,
        quantity INTEGER,
        warehouse TEXT,
        last_updated TEXT,
        FOREIGN KEY (product_code) REFERENCES products(product_code)
    )""")

    inventory = [
        ("ABC-1234", 120, "第1倉庫", "2026-06-01"),
        ("ABC-1235", 8,  "第1倉庫", "2026-06-01"),   # 発注点割れ
        ("DEF-5678", 3,  "第2倉庫", "2026-05-28"),   # 発注点割れ
        ("GHI-9012", 22, "第2倉庫", "2026-06-03"),
        ("JKL-3456", 45, "第1倉庫", "2026-05-30"),   # 発注点割れ
        ("MNO-7890", 18, "第3倉庫", "2026-06-05"),
        ("PQR-1111", 95, "第1倉庫", "2026-06-02"),   # ギリギリ
        ("STU-2222", 12, "第1倉庫", "2026-06-02"),   # 発注点割れ
        ("VWX-3333", 7,  "第2倉庫", "2026-05-25"),
        ("YZA-4444", 1,  "第2倉庫", "2026-05-20"),   # 発注点割れ
    ]
    c.executemany("INSERT INTO inventory VALUES (?,?,?,?)", inventory)

    # 発注履歴
    c.execute("""
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_code TEXT,
        quantity INTEGER,
        order_date TEXT,
        expected_delivery TEXT,
        status TEXT,
        supplier TEXT,
        total_cost INTEGER,
        FOREIGN KEY (product_code) REFERENCES products(product_code)
    )""")

    orders = [
        ("ABC-1234", 100, "2026-05-20", "2026-05-27", "納品済", "山田精工", 250000),
        ("ABC-1235", 50,  "2026-06-01", "2026-06-08", "発注中", "山田精工", 160000),
        ("DEF-5678", 10,  "2026-05-15", "2026-05-29", "納品済", "東海油圧", 180000),
        ("DEF-5678", 5,   "2026-06-03", "2026-06-17", "発注中", "東海油圧", 90000),
        ("GHI-9012", 20,  "2026-05-01", "2026-05-22", "納品済", "名古屋電子", 170000),
        ("JKL-3456", 500, "2026-05-25", "2026-05-30", "納品済", "中部ゴム", 225000),
        ("MNO-7890", 10,  "2026-06-02", "2026-06-05", "納品済", "刈谷石油", 68000),
        ("STU-2222", 50,  "2026-06-04", "2026-06-11", "発注中", "安全産業", 190000),
        ("YZA-4444", 2,   "2026-06-05", "2026-07-05", "発注中", "CNC部品センター", 90000),
    ]
    c.executemany("INSERT INTO orders (product_code,quantity,order_date,expected_delivery,status,supplier,total_cost) VALUES (?,?,?,?,?,?,?)", orders)

    # 取引先
    c.execute("""
    CREATE TABLE suppliers (
        supplier_name TEXT PRIMARY KEY,
        contact_person TEXT,
        phone TEXT,
        category TEXT,
        rating INTEGER
    )""")

    suppliers = [
        ("山田精工", "山田太郎", "0566-XX-1234", "部品", 5),
        ("東海油圧", "鈴木一郎", "0566-XX-2345", "部品", 4),
        ("名古屋電子", "佐藤花子", "052-XXX-3456", "電子部品", 4),
        ("中部ゴム", "田中次郎", "0566-XX-4567", "消耗品", 3),
        ("刈谷石油", "伊藤三郎", "0566-XX-5678", "消耗品", 4),
        ("安全産業", "渡辺京子", "052-XXX-6789", "保護具", 5),
        ("CNC部品センター", "高橋修", "0566-XX-7890", "保守部品", 3),
    ]
    c.executemany("INSERT INTO suppliers VALUES (?,?,?,?,?)", suppliers)

    conn.commit()
    conn.close()
    print(f"✅ {DB_PATH} を作成しました（4テーブル）")

if __name__ == "__main__":
    setup()
