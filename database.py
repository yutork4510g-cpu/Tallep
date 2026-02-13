#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tallep - 汎用在庫管理システム - データベースモジュール
"""

import sqlite3
import csv
from datetime import datetime


class InventoryDatabase:
    """データベース操作を管理するクラス"""
    
    def __init__(self, db_path="inventory.db"):
        self.db_path = db_path
        self.init_database()
    
    def get_connection(self):
        """データベース接続を取得"""
        return sqlite3.connect(self.db_path)
    
    def init_database(self):
        """データベースの初期化"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # 商品マスタテーブル
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT,
                unit TEXT,
                min_stock REAL DEFAULT 0,
                current_stock REAL DEFAULT 0,
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 入出庫履歴テーブル
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                transaction_type TEXT,
                quantity REAL,
                transaction_date TEXT DEFAULT CURRENT_TIMESTAMP,
                notes TEXT,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)
        
        conn.commit()
        conn.close()
    
    def add_product(self, name, category="", unit="", min_stock=0, notes=""):
        """商品を追加"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO products (name, category, unit, min_stock, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (name, category, unit, min_stock, notes))
        conn.commit()
        product_id = cursor.lastrowid
        conn.close()
        return product_id
    
    def update_product(self, product_id, name, category, unit, min_stock, notes):
        """商品情報を更新"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE products 
            SET name=?, category=?, unit=?, min_stock=?, notes=?, updated_at=CURRENT_TIMESTAMP
            WHERE id=?
        """, (name, category, unit, min_stock, notes, product_id))
        conn.commit()
        conn.close()
    
    def delete_product(self, product_id):
        """商品を削除"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products WHERE id=?", (product_id,))
        cursor.execute("DELETE FROM transactions WHERE product_id=?", (product_id,))
        conn.commit()
        conn.close()
    
    def get_all_products(self):
        """全商品を取得"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, category, unit, min_stock, current_stock, notes 
            FROM products 
            ORDER BY name
        """)
        products = cursor.fetchall()
        conn.close()
        return products
    
    def search_products(self, keyword):
        """商品を検索"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, category, unit, min_stock, current_stock, notes 
            FROM products 
            WHERE name LIKE ? OR category LIKE ?
            ORDER BY name
        """, (f"%{keyword}%", f"%{keyword}%"))
        products = cursor.fetchall()
        conn.close()
        return products
    
    def add_transaction(self, product_id, transaction_type, quantity, notes=""):
        """入出庫を記録"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # トランザクション記録
        cursor.execute("""
            INSERT INTO transactions (product_id, transaction_type, quantity, notes)
            VALUES (?, ?, ?, ?)
        """, (product_id, transaction_type, quantity, notes))
        
        # 在庫数を更新
        if transaction_type == "入庫":
            cursor.execute("""
                UPDATE products 
                SET current_stock = current_stock + ?, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
            """, (quantity, product_id))
        else:  # 出庫
            cursor.execute("""
                UPDATE products 
                SET current_stock = current_stock - ?, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
            """, (quantity, product_id))
        
        conn.commit()
        conn.close()
    
    def get_transactions(self, product_id=None, limit=100):
        """履歴を取得"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if product_id:
            cursor.execute("""
                SELECT t.id, p.name, t.transaction_type, t.quantity, 
                       t.transaction_date, t.notes
                FROM transactions t
                JOIN products p ON t.product_id = p.id
                WHERE t.product_id = ?
                ORDER BY t.transaction_date DESC
                LIMIT ?
            """, (product_id, limit))
        else:
            cursor.execute("""
                SELECT t.id, p.name, t.transaction_type, t.quantity, 
                       t.transaction_date, t.notes
                FROM transactions t
                JOIN products p ON t.product_id = p.id
                ORDER BY t.transaction_date DESC
                LIMIT ?
            """, (limit,))
        
        transactions = cursor.fetchall()
        conn.close()
        return transactions
    
    def get_low_stock_products(self):
        """在庫不足の商品を取得"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, category, unit, min_stock, current_stock
            FROM products
            WHERE current_stock <= min_stock
            ORDER BY current_stock ASC
        """)
        products = cursor.fetchall()
        conn.close()
        return products
    
    def export_to_csv(self, filepath):
        """CSVにエクスポート"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT name, category, unit, min_stock, current_stock, notes
            FROM products
            ORDER BY name
        """)
        products = cursor.fetchall()
        conn.close()
        
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['商品名', 'カテゴリー', '単位', '最小在庫数', '現在庫数', '備考'])
            writer.writerows(products)
    
    def import_from_csv(self, filepath):
        """CSVからインポート"""
        imported = 0
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            next(reader)  # ヘッダーをスキップ
            
            for row in reader:
                if len(row) >= 3:
                    name = row[0]
                    category = row[1] if len(row) > 1 else ""
                    unit = row[2] if len(row) > 2 else ""
                    min_stock = float(row[3]) if len(row) > 3 and row[3] else 0
                    current_stock = float(row[4]) if len(row) > 4 and row[4] else 0
                    notes = row[5] if len(row) > 5 else ""
                    
                    # 商品を追加
                    product_id = self.add_product(name, category, unit, min_stock, notes)
                    
                    # 現在庫数が0より大きい場合は入庫記録を作成
                    if current_stock > 0:
                        self.add_transaction(product_id, "入庫", current_stock, "インポート時の初期在庫")
                    
                    imported += 1
        
        return imported


if __name__ == "__main__":
    # 簡易テスト
    print("データベースモジュールのテスト...")
    db = InventoryDatabase("test.db")
    print("✓ データベース初期化完了")
