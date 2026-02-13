#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tallep - 汎用在庫管理システム
シンプルで軽量、どんな業種でも使える在庫管理アプリケーション
"""

import sqlite3
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
import os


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


class InventoryApp:
    """在庫管理アプリケーションのGUI"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Tallep - 汎用在庫管理システム")
        self.root.geometry("1000x700")
        
        self.db = InventoryDatabase()
        
        self.setup_ui()
        self.refresh_product_list()
        self.check_low_stock()
    
    def setup_ui(self):
        """UIのセットアップ"""
        # メニューバー
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="ファイル", menu=file_menu)
        file_menu.add_command(label="CSVエクスポート", command=self.export_csv)
        file_menu.add_command(label="CSVインポート", command=self.import_csv)
        file_menu.add_separator()
        file_menu.add_command(label="終了", command=self.root.quit)
        
        # タブコントロール
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 商品管理タブ
        self.product_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.product_frame, text="商品管理")
        self.setup_product_tab()
        
        # 入出庫タブ
        self.transaction_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.transaction_frame, text="入出庫")
        self.setup_transaction_tab()
        
        # 履歴タブ
        self.history_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.history_frame, text="履歴")
        self.setup_history_tab()
    
    def setup_product_tab(self):
        """商品管理タブのセットアップ"""
        # 検索フレーム
        search_frame = ttk.Frame(self.product_frame)
        search_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(search_frame, text="検索:").pack(side=tk.LEFT, padx=5)
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=30)
        search_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(search_frame, text="検索", command=self.search_products).pack(side=tk.LEFT, padx=5)
        ttk.Button(search_frame, text="全表示", command=self.refresh_product_list).pack(side=tk.LEFT, padx=5)
        
        # 商品リスト
        list_frame = ttk.Frame(self.product_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        columns = ("ID", "商品名", "カテゴリー", "単位", "最小在庫", "現在庫", "備考")
        self.product_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=15)
        
        for col in columns:
            self.product_tree.heading(col, text=col)
            if col == "ID":
                self.product_tree.column(col, width=50)
            elif col in ["最小在庫", "現在庫"]:
                self.product_tree.column(col, width=80)
            else:
                self.product_tree.column(col, width=120)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.product_tree.yview)
        self.product_tree.configure(yscrollcommand=scrollbar.set)
        
        self.product_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # ボタンフレーム
        button_frame = ttk.Frame(self.product_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(button_frame, text="新規登録", command=self.add_product_dialog).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="編集", command=self.edit_product_dialog).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="削除", command=self.delete_product).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="更新", command=self.refresh_product_list).pack(side=tk.LEFT, padx=5)
    
    def setup_transaction_tab(self):
        """入出庫タブのセットアップ"""
        # 入力フレーム
        input_frame = ttk.LabelFrame(self.transaction_frame, text="入出庫登録", padding=10)
        input_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # 商品選択
        ttk.Label(input_frame, text="商品:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.transaction_product_var = tk.StringVar()
        self.transaction_product_combo = ttk.Combobox(input_frame, textvariable=self.transaction_product_var, width=30, state="readonly")
        self.transaction_product_combo.grid(row=0, column=1, sticky=tk.W, pady=5, padx=5)
        
        # 種別
        ttk.Label(input_frame, text="種別:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.transaction_type_var = tk.StringVar(value="入庫")
        ttk.Radiobutton(input_frame, text="入庫", variable=self.transaction_type_var, value="入庫").grid(row=1, column=1, sticky=tk.W, pady=5, padx=5)
        ttk.Radiobutton(input_frame, text="出庫", variable=self.transaction_type_var, value="出庫").grid(row=1, column=2, sticky=tk.W, pady=5)
        
        # 数量
        ttk.Label(input_frame, text="数量:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.transaction_quantity_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.transaction_quantity_var, width=20).grid(row=2, column=1, sticky=tk.W, pady=5, padx=5)
        
        # 備考
        ttk.Label(input_frame, text="備考:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.transaction_notes_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.transaction_notes_var, width=50).grid(row=3, column=1, columnspan=2, sticky=tk.W, pady=5, padx=5)
        
        # 登録ボタン
        ttk.Button(input_frame, text="登録", command=self.register_transaction).grid(row=4, column=1, pady=10, sticky=tk.W, padx=5)
        
        self.update_product_combo()
    
    def setup_history_tab(self):
        """履歴タブのセットアップ"""
        # 履歴リスト
        list_frame = ttk.Frame(self.history_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        columns = ("ID", "商品名", "種別", "数量", "日時", "備考")
        self.history_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=20)
        
        for col in columns:
            self.history_tree.heading(col, text=col)
            if col == "ID":
                self.history_tree.column(col, width=50)
            elif col in ["種別", "数量"]:
                self.history_tree.column(col, width=80)
            elif col == "日時":
                self.history_tree.column(col, width=150)
            else:
                self.history_tree.column(col, width=150)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=scrollbar.set)
        
        self.history_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # ボタンフレーム
        button_frame = ttk.Frame(self.history_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(button_frame, text="更新", command=self.refresh_history).pack(side=tk.LEFT, padx=5)
        
        self.refresh_history()
    
    def refresh_product_list(self):
        """商品リストを更新"""
        for item in self.product_tree.get_children():
            self.product_tree.delete(item)
        
        products = self.db.get_all_products()
        for product in products:
            # 在庫不足の場合は背景色を変更
            tags = ()
            if product[5] <= product[4]:  # current_stock <= min_stock
                tags = ('low_stock',)
            self.product_tree.insert("", tk.END, values=product, tags=tags)
        
        self.product_tree.tag_configure('low_stock', background='#ffcccc')
        self.update_product_combo()
    
    def search_products(self):
        """商品を検索"""
        keyword = self.search_var.get()
        for item in self.product_tree.get_children():
            self.product_tree.delete(item)
        
        products = self.db.search_products(keyword)
        for product in products:
            tags = ()
            if product[5] <= product[4]:
                tags = ('low_stock',)
            self.product_tree.insert("", tk.END, values=product, tags=tags)
        
        self.product_tree.tag_configure('low_stock', background='#ffcccc')
    
    def add_product_dialog(self):
        """商品追加ダイアログ"""
        dialog = tk.Toplevel(self.root)
        dialog.title("商品登録")
        dialog.geometry("400x300")
        
        ttk.Label(dialog, text="商品名:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)
        name_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=name_var, width=30).grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="カテゴリー:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        category_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=category_var, width=30).grid(row=1, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="単位:").grid(row=2, column=0, sticky=tk.W, padx=10, pady=5)
        unit_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=unit_var, width=30).grid(row=2, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="最小在庫数:").grid(row=3, column=0, sticky=tk.W, padx=10, pady=5)
        min_stock_var = tk.StringVar(value="0")
        ttk.Entry(dialog, textvariable=min_stock_var, width=30).grid(row=3, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="備考:").grid(row=4, column=0, sticky=tk.W, padx=10, pady=5)
        notes_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=notes_var, width=30).grid(row=4, column=1, padx=10, pady=5)
        
        def save():
            name = name_var.get()
            if not name:
                messagebox.showerror("エラー", "商品名を入力してください")
                return
            
            try:
                min_stock = float(min_stock_var.get()) if min_stock_var.get() else 0
                self.db.add_product(name, category_var.get(), unit_var.get(), min_stock, notes_var.get())
                messagebox.showinfo("成功", "商品を登録しました")
                dialog.destroy()
                self.refresh_product_list()
            except ValueError:
                messagebox.showerror("エラー", "最小在庫数は数値で入力してください")
        
        ttk.Button(dialog, text="登録", command=save).grid(row=5, column=1, pady=20, sticky=tk.E, padx=10)
    
    def edit_product_dialog(self):
        """商品編集ダイアログ"""
        selection = self.product_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "編集する商品を選択してください")
            return
        
        item = self.product_tree.item(selection[0])
        values = item['values']
        
        dialog = tk.Toplevel(self.root)
        dialog.title("商品編集")
        dialog.geometry("400x300")
        
        ttk.Label(dialog, text="商品名:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)
        name_var = tk.StringVar(value=values[1])
        ttk.Entry(dialog, textvariable=name_var, width=30).grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="カテゴリー:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        category_var = tk.StringVar(value=values[2])
        ttk.Entry(dialog, textvariable=category_var, width=30).grid(row=1, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="単位:").grid(row=2, column=0, sticky=tk.W, padx=10, pady=5)
        unit_var = tk.StringVar(value=values[3])
        ttk.Entry(dialog, textvariable=unit_var, width=30).grid(row=2, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="最小在庫数:").grid(row=3, column=0, sticky=tk.W, padx=10, pady=5)
        min_stock_var = tk.StringVar(value=str(values[4]))
        ttk.Entry(dialog, textvariable=min_stock_var, width=30).grid(row=3, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="備考:").grid(row=4, column=0, sticky=tk.W, padx=10, pady=5)
        notes_var = tk.StringVar(value=values[6])
        ttk.Entry(dialog, textvariable=notes_var, width=30).grid(row=4, column=1, padx=10, pady=5)
        
        def save():
            name = name_var.get()
            if not name:
                messagebox.showerror("エラー", "商品名を入力してください")
                return
            
            try:
                min_stock = float(min_stock_var.get()) if min_stock_var.get() else 0
                self.db.update_product(values[0], name, category_var.get(), unit_var.get(), min_stock, notes_var.get())
                messagebox.showinfo("成功", "商品を更新しました")
                dialog.destroy()
                self.refresh_product_list()
            except ValueError:
                messagebox.showerror("エラー", "最小在庫数は数値で入力してください")
        
        ttk.Button(dialog, text="保存", command=save).grid(row=5, column=1, pady=20, sticky=tk.E, padx=10)
    
    def delete_product(self):
        """商品を削除"""
        selection = self.product_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "削除する商品を選択してください")
            return
        
        item = self.product_tree.item(selection[0])
        values = item['values']
        
        if messagebox.askyesno("確認", f"商品「{values[1]}」を削除しますか?\n関連する履歴も削除されます。"):
            self.db.delete_product(values[0])
            messagebox.showinfo("成功", "商品を削除しました")
            self.refresh_product_list()
    
    def update_product_combo(self):
        """入出庫タブの商品コンボボックスを更新"""
        products = self.db.get_all_products()
        self.product_list = {f"{p[1]} ({p[2]})" if p[2] else p[1]: p[0] for p in products}
        self.transaction_product_combo['values'] = list(self.product_list.keys())
    
    def register_transaction(self):
        """入出庫を登録"""
        product_name = self.transaction_product_var.get()
        if not product_name:
            messagebox.showerror("エラー", "商品を選択してください")
            return
        
        try:
            quantity = float(self.transaction_quantity_var.get())
            if quantity <= 0:
                messagebox.showerror("エラー", "数量は0より大きい値を入力してください")
                return
        except ValueError:
            messagebox.showerror("エラー", "数量は数値で入力してください")
            return
        
        product_id = self.product_list[product_name]
        transaction_type = self.transaction_type_var.get()
        notes = self.transaction_notes_var.get()
        
        self.db.add_transaction(product_id, transaction_type, quantity, notes)
        messagebox.showinfo("成功", f"{transaction_type}を登録しました")
        
        # フォームをクリア
        self.transaction_quantity_var.set("")
        self.transaction_notes_var.set("")
        
        # 商品リストと履歴を更新
        self.refresh_product_list()
        self.refresh_history()
        self.check_low_stock()
    
    def refresh_history(self):
        """履歴を更新"""
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        
        transactions = self.db.get_transactions(limit=200)
        for transaction in transactions:
            self.history_tree.insert("", tk.END, values=transaction)
    
    def check_low_stock(self):
        """在庫不足をチェック"""
        low_stock = self.db.get_low_stock_products()
        if low_stock:
            products = [f"{p[1]} (現在庫:{p[5]} / 最小:{p[4]})" for p in low_stock]
            message = "以下の商品が在庫不足です:\n\n" + "\n".join(products)
            messagebox.showwarning("在庫アラート", message)
    
    def export_csv(self):
        """CSVエクスポート"""
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"inventory_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        
        if filepath:
            try:
                self.db.export_to_csv(filepath)
                messagebox.showinfo("成功", f"CSVファイルをエクスポートしました:\n{filepath}")
            except Exception as e:
                messagebox.showerror("エラー", f"エクスポートに失敗しました:\n{str(e)}")
    
    def import_csv(self):
        """CSVインポート"""
        filepath = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if filepath:
            if messagebox.askyesno("確認", "CSVファイルから商品データをインポートしますか?"):
                try:
                    imported = self.db.import_from_csv(filepath)
                    messagebox.showinfo("成功", f"{imported}件の商品をインポートしました")
                    self.refresh_product_list()
                except Exception as e:
                    messagebox.showerror("エラー", f"インポートに失敗しました:\n{str(e)}")


def main():
    root = tk.Tk()
    app = InventoryApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
