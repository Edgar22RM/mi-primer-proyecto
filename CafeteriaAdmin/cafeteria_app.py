import sqlite3
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

import matplotlib
matplotlib.use('TkAgg')
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / 'cafeteria.db'


class DB:
    def __init__(self, path: Path):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self._create_schema()
        self._seed_products()

    def _create_schema(self):
        cur = self.conn.cursor()
        cur.executescript(
            '''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL,
                price REAL NOT NULL CHECK(price >= 0),
                stock REAL NOT NULL DEFAULT 0 CHECK(stock >= 0),
                min_stock REAL NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS cafe_tables (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'closed',
                opened_at TEXT,
                closed_at TEXT,
                people_count INTEGER DEFAULT 0,
                total_spent REAL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                total REAL NOT NULL DEFAULT 0,
                FOREIGN KEY(table_id) REFERENCES cafe_tables(id)
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity REAL NOT NULL,
                unit_price REAL NOT NULL,
                subtotal REAL NOT NULL,
                added_at TEXT,
                FOREIGN KEY(order_id) REFERENCES orders(id),
                FOREIGN KEY(product_id) REFERENCES products(id)
            );

            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                method TEXT NOT NULL,
                base_amount REAL NOT NULL DEFAULT 0,
                tip_amount REAL NOT NULL DEFAULT 0,
                amount REAL NOT NULL,
                paid_at TEXT NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id)
            );

            CREATE TABLE IF NOT EXISTS order_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER,
                comment TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id),
                FOREIGN KEY(product_id) REFERENCES products(id)
            );
            '''
        )
        cols = {r['name'] for r in cur.execute("PRAGMA table_info('order_items')").fetchall()}
        if 'added_at' not in cols:
            cur.execute('ALTER TABLE order_items ADD COLUMN added_at TEXT')
        ccols = {r['name'] for r in cur.execute("PRAGMA table_info('order_comments')").fetchall()}
        if 'product_id' not in ccols:
            cur.execute('ALTER TABLE order_comments ADD COLUMN product_id INTEGER')
        pcols = {r['name'] for r in cur.execute("PRAGMA table_info('payments')").fetchall()}
        if 'base_amount' not in pcols:
            cur.execute('ALTER TABLE payments ADD COLUMN base_amount REAL NOT NULL DEFAULT 0')
            cur.execute('UPDATE payments SET base_amount = amount WHERE base_amount = 0')
        if 'tip_amount' not in pcols:
            cur.execute('ALTER TABLE payments ADD COLUMN tip_amount REAL NOT NULL DEFAULT 0')
        cur.execute('SELECT COUNT(*) AS c FROM cafe_tables')
        if cur.fetchone()['c'] == 0:
            for i in range(1, 11):
                cur.execute('INSERT INTO cafe_tables(name) VALUES(?)', (f'Mesa {i}',))
        self.conn.commit()

    def _seed_products(self):
        cur = self.conn.cursor()
        cur.execute('SELECT COUNT(*) AS c FROM products')
        if cur.fetchone()['c'] > 0:
            return
        items = [
            ('Americano', 'Cafe', 35, 200, 30),
            ('Capuccino', 'Cafe', 55, 150, 25),
            ('Latte', 'Cafe', 60, 150, 25),
            ('Te chai', 'Te', 45, 80, 15),
            ('Croissant', 'Panaderia', 40, 50, 10),
            ('Sandwich', 'Alimentos', 85, 40, 10),
            ('Pastel de zanahoria', 'Postres', 65, 30, 8),
            ('Jugo naranja', 'Bebidas', 40, 60, 15),
        ]
        cur.executemany(
            'INSERT INTO products(name, category, price, stock, min_stock) VALUES(?,?,?,?,?)',
            items,
        )
        self.conn.commit()

    def q(self, sql, params=()):
        return self.conn.execute(sql, params)

    def execute(self, sql, params=()):
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur


class CafeteriaApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Sistema de Administracion de Cafeteria')
        self.geometry('1280x760')
        self.db = DB(DB_PATH)

        self.cart = []

        self._build_ui()
        self.refresh_all()

    def report_callback_exception(self, exc, val, tb):
        # Evita que la app se cierre silenciosamente ante errores en botones/eventos.
        messagebox.showerror('Error', f'{exc.__name__}: {val}')

    def _build_ui(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill='both', expand=True)

        self.orders_tab = ttk.Frame(self.notebook)
        self.active_account_tab = ttk.Frame(self.notebook)
        self.checkout_tab = ttk.Frame(self.notebook)
        self.history_tab = ttk.Frame(self.notebook)
        self.inventory_tab = ttk.Frame(self.notebook)
        self.analytics_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.orders_tab, text='Pedidos')
        self.notebook.add(self.active_account_tab, text='Cuenta Activa')
        self.notebook.add(self.checkout_tab, text='Cobro')
        self.notebook.add(self.history_tab, text='Historial de cobro')
        self.notebook.add(self.inventory_tab, text='Inventario')
        self.notebook.add(self.analytics_tab, text='Analisis')

        self._build_orders_tab()
        self._build_active_account_tab()
        self._build_checkout_tab()
        self._build_history_tab()
        self._build_inventory_tab()
        self._build_analytics_tab()

    def refresh_all(self):
        self.refresh_orders_ui()
        self.refresh_active_accounts_ui()
        self.refresh_checkout_ui()
        self.refresh_history_ui()
        self.refresh_inventory_ui()
        self.refresh_analytics()

    def now(self):
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # ---------------- Pedidos ----------------
    def _build_orders_tab(self):
        top = ttk.Frame(self.orders_tab, padding=10)
        top.pack(fill='x')

        ttk.Label(top, text='Mesa:').pack(side='left')
        self.table_cb = ttk.Combobox(top, state='readonly', width=18)
        self.table_cb.pack(side='left', padx=5)

        ttk.Label(top, text='Comensales:').pack(side='left')
        self.people_var = tk.IntVar(value=1)
        ttk.Spinbox(top, from_=1, to=20, textvariable=self.people_var, width=5).pack(side='left', padx=5)

        ttk.Button(top, text='Abrir mesa', command=self.open_table).pack(side='left', padx=5)
        ttk.Button(top, text='Refrescar', command=self.refresh_orders_ui).pack(side='left', padx=5)

        middle = ttk.Frame(self.orders_tab, padding=10)
        middle.pack(fill='both', expand=True)

        left = ttk.Frame(middle)
        left.pack(side='left', fill='both', expand=True)

        search_row = ttk.Frame(left)
        search_row.pack(fill='x', pady=(0, 4))
        ttk.Label(search_row, text='Producto:').pack(side='left')
        self.product_search_var = tk.StringVar()
        self.product_search_entry = ttk.Entry(search_row, textvariable=self.product_search_var, width=24)
        self.product_search_entry.pack(side='left', padx=6)
        self.product_search_entry.bind('<KeyRelease>', lambda _: self.refresh_orders_ui())
        ttk.Label(search_row, text='Categoria:').pack(side='left')
        self.category_search_var = tk.StringVar()
        self.category_search_entry = ttk.Entry(search_row, textvariable=self.category_search_var, width=20)
        self.category_search_entry.pack(side='left', padx=6)
        self.category_search_entry.bind('<KeyRelease>', lambda _: self.refresh_orders_ui())

        ttk.Label(left, text='Productos').pack(anchor='w')
        cols = ('id', 'name', 'cat', 'price', 'stock')
        self.products_tv = ttk.Treeview(left, columns=cols, show='headings', height=18)
        for c, t, w in [('id', 'ID', 50), ('name', 'Producto', 220), ('cat', 'Categoria', 130), ('price', 'Precio', 90), ('stock', 'Stock', 90)]:
            self.products_tv.heading(c, text=t)
            self.products_tv.column(c, width=w)
        self.products_tv.pack(fill='both', expand=True)
        self.products_tv.bind('<Double-1>', lambda _: self.add_to_cart(qty_override=1.0))

        control = ttk.Frame(left)
        control.pack(fill='x', pady=6)
        ttk.Label(control, text='Cantidad:').pack(side='left')
        self.qty_var = tk.DoubleVar(value=1)
        ttk.Spinbox(control, from_=0.5, to=30, increment=0.5, textvariable=self.qty_var, width=8).pack(side='left', padx=5)
        ttk.Button(control, text='Agregar al carrito', command=self.add_to_cart).pack(side='left')

        right = ttk.Frame(middle)
        right.pack(side='right', fill='both', expand=True, padx=(10, 0))
        ttk.Label(right, text='Carrito actual').pack(anchor='w')

        ccols = ('id', 'product', 'qty', 'price', 'sub', 'comment')
        self.cart_tv = ttk.Treeview(right, columns=ccols, show='headings', height=18)
        for c, t, w in [('id', 'ID', 40), ('product', 'Producto', 180), ('qty', 'Cantidad', 80), ('price', 'P.Unit', 80), ('sub', 'Subtotal', 90), ('comment', 'Comentario', 240)]:
            self.cart_tv.heading(c, text=t)
            self.cart_tv.column(c, width=w)
        self.cart_tv.pack(fill='both', expand=True)
        self.cart_tv.bind('<Double-1>', self.on_cart_double_click)
        self.cart_comment_editor = None

        bottom = ttk.Frame(right)
        bottom.pack(fill='x', pady=6)
        self.cart_total_var = tk.StringVar(value='Total: $0.00')
        ttk.Label(bottom, textvariable=self.cart_total_var, font=('Segoe UI', 11, 'bold')).pack(side='left')
        ttk.Label(bottom, text='Doble clic en Comentario para editar').pack(side='left', padx=10)
        ttk.Button(bottom, text='Quitar item', command=self.remove_cart_item).pack(side='right', padx=5)
        ttk.Button(bottom, text='Guardar pedido', command=self.save_order).pack(side='right')

    def refresh_orders_ui(self):
        prev_label = self.table_cb.get()
        prev_table_id = getattr(self, 'table_map', {}).get(prev_label)
        tables = self.db.q('SELECT id, name, status FROM cafe_tables ORDER BY id').fetchall()
        self.table_map = {f"{t['name']} ({t['status']})": t['id'] for t in tables}
        id_to_label = {v: k for k, v in self.table_map.items()}
        self.table_cb['values'] = list(self.table_map.keys())
        if prev_table_id in id_to_label:
            self.table_cb.set(id_to_label[prev_table_id])
        elif self.table_cb['values']:
            self.table_cb.current(0)

        for i in self.products_tv.get_children():
            self.products_tv.delete(i)
        product_search = ''
        category_search = ''
        if hasattr(self, 'product_search_var'):
            product_search = self.product_search_var.get().strip().lower()
        if hasattr(self, 'category_search_var'):
            category_search = self.category_search_var.get().strip().lower()
        rows = self.db.q('SELECT id, name, category, price, stock FROM products WHERE active=1 ORDER BY name').fetchall()
        for r in rows:
            if product_search and product_search not in r['name'].lower():
                continue
            if category_search and category_search not in r['category'].lower():
                continue
            self.products_tv.insert('', 'end', values=(r['id'], r['name'], r['category'], f"{r['price']:.2f}", f"{r['stock']:.2f}"))

        self.repaint_cart()

    def open_table(self):
        try:
            label = self.table_cb.get()
            if not label:
                messagebox.showwarning('Aviso', 'Selecciona una mesa.')
                return

            table_id = self.table_map.get(label)
            if table_id is None:
                messagebox.showwarning('Mesa', 'La seleccion de mesa no es valida. Refresca la lista.')
                return

            try:
                people = int(self.people_var.get())
            except (ValueError, tk.TclError):
                messagebox.showwarning('Aviso', 'Comensales debe ser un numero entero.')
                return
            if people < 1:
                messagebox.showwarning('Aviso', 'Comensales debe ser mayor o igual a 1.')
                return

            row = self.db.q('SELECT status FROM cafe_tables WHERE id=?', (table_id,)).fetchone()
            if row['status'] != 'closed':
                messagebox.showinfo('Mesa', 'La mesa no se puede abrir porque tiene cuenta activa o pendiente de cobro.')
                return

            self.db.execute(
                'UPDATE cafe_tables SET status=?, opened_at=?, closed_at=NULL, people_count=?, total_spent=0 WHERE id=?',
                ('open', self.now(), people, table_id),
            )
            self.refresh_all()
            messagebox.showinfo('Mesa', 'Mesa abierta correctamente.')
        except Exception as e:
            messagebox.showerror('Error', f'No se pudo abrir la mesa: {e}')

    def add_to_cart(self, qty_override=None):
        sel = self.products_tv.selection()
        if not sel:
            messagebox.showwarning('Aviso', 'Selecciona un producto.')
            return
        values = self.products_tv.item(sel[0], 'values')
        pid = int(values[0])
        qty = float(qty_override) if qty_override is not None else float(self.qty_var.get())
        if qty <= 0:
            messagebox.showwarning('Aviso', 'Cantidad invalida.')
            return
        product = self.db.q('SELECT id, name, price, stock FROM products WHERE id=?', (pid,)).fetchone()
        if qty > product['stock']:
            messagebox.showwarning('Stock', f"Stock insuficiente: disponible {product['stock']:.2f}")
            return

        self.cart.append(
            {
                'product_id': product['id'],
                'name': product['name'],
                'qty': qty,
                'price': product['price'],
                'subtotal': qty * product['price'],
                'comment': '',
            }
        )
        self.repaint_cart()

    def repaint_cart(self):
        self.close_cart_comment_editor(save=False)
        for i in self.cart_tv.get_children():
            self.cart_tv.delete(i)
        total = 0
        for idx, item in enumerate(self.cart, start=1):
            self.cart_tv.insert(
                '',
                'end',
                iid=str(idx),
                values=(idx, item['name'], f"{item['qty']:.2f}", f"{item['price']:.2f}", f"{item['subtotal']:.2f}", item.get('comment', '')),
            )
            total += item['subtotal']
        self.cart_total_var.set(f'Total: ${total:,.2f}')

    def on_cart_double_click(self, event):
        row_id = self.cart_tv.identify_row(event.y)
        col_id = self.cart_tv.identify_column(event.x)
        if not row_id:
            return
        # Solo habilita edicion inline en la columna Comentario (#6).
        if col_id != '#6':
            return

        bbox = self.cart_tv.bbox(row_id, col_id)
        if not bbox:
            return
        x, y, w, h = bbox
        idx = int(row_id) - 1
        if idx < 0 or idx >= len(self.cart):
            return

        self.close_cart_comment_editor(save=True)
        var = tk.StringVar(value=self.cart[idx].get('comment', ''))
        entry = ttk.Entry(self.cart_tv, textvariable=var)
        entry.place(x=x, y=y, width=w, height=h)
        entry.focus_set()
        entry.select_range(0, tk.END)
        self.cart_comment_editor = {'entry': entry, 'var': var, 'row_index': idx, 'row_id': row_id}
        entry.bind('<Return>', lambda _: self.close_cart_comment_editor(save=True))
        entry.bind('<Escape>', lambda _: self.close_cart_comment_editor(save=False))
        entry.bind('<FocusOut>', lambda _: self.close_cart_comment_editor(save=True))

    def close_cart_comment_editor(self, save):
        if not self.cart_comment_editor:
            return
        editor = self.cart_comment_editor
        if save:
            idx = editor['row_index']
            if 0 <= idx < len(self.cart):
                comment = editor['var'].get().strip()
                self.cart[idx]['comment'] = comment
                self.cart_tv.set(editor['row_id'], 'comment', comment)
        editor['entry'].destroy()
        self.cart_comment_editor = None

    def remove_cart_item(self):
        self.close_cart_comment_editor(save=True)
        sel = self.cart_tv.selection()
        if not sel:
            return
        idx = int(sel[0]) - 1
        if 0 <= idx < len(self.cart):
            self.cart.pop(idx)
            self.repaint_cart()

    def save_order(self):
        self.close_cart_comment_editor(save=True)
        label = self.table_cb.get()
        if not label:
            messagebox.showwarning('Aviso', 'Selecciona una mesa.')
            return
        if not self.cart:
            messagebox.showwarning('Aviso', 'El carrito esta vacio.')
            return

        table_id = self.table_map[label]
        table = self.db.q('SELECT status FROM cafe_tables WHERE id=?', (table_id,)).fetchone()
        if table['status'] != 'open':
            messagebox.showwarning('Mesa', 'Primero abre la mesa.')
            return

        total = sum(i['subtotal'] for i in self.cart)
        now = self.now()
        open_order = self.db.q(
            'SELECT id, total FROM orders WHERE table_id=? AND status=? ORDER BY id DESC LIMIT 1',
            (table_id, 'open'),
        ).fetchone()
        if open_order:
            order_id = open_order['id']
            self.db.execute('UPDATE orders SET total = total + ? WHERE id=?', (total, order_id))
        else:
            cur = self.db.execute('INSERT INTO orders(table_id, created_at, total) VALUES(?,?,?)', (table_id, now, total))
            order_id = cur.lastrowid

        for item in self.cart:
            self.db.execute(
                'INSERT INTO order_items(order_id, product_id, quantity, unit_price, subtotal, added_at) VALUES(?,?,?,?,?,?)',
                (order_id, item['product_id'], item['qty'], item['price'], item['subtotal'], now),
            )
        for item in self.cart:
            comment = item.get('comment', '').strip()
            if comment:
                self.db.execute(
                    'INSERT INTO order_comments(order_id, product_id, comment, created_at) VALUES(?,?,?,?)',
                    (order_id, item['product_id'], comment, now),
                )

        self.cart.clear()
        self.refresh_all()
        mesa_name = self.db.q('SELECT name FROM cafe_tables WHERE id=?', (table_id,)).fetchone()['name']
        messagebox.showinfo('Pedido', f'Productos agregados a la cuenta #{order_id} de {mesa_name}.')

    # ---------------- Cuenta Activa ----------------
    def _build_active_account_tab(self):
        frame = ttk.Frame(self.active_account_tab, padding=10)
        frame.pack(fill='both', expand=True)

        top = ttk.Frame(frame)
        top.pack(fill='x')
        ttk.Button(top, text='Refrescar', command=self.refresh_active_accounts_ui).pack(side='left')
        ttk.Button(top, text='Cerrar cuenta y enviar a Cobro', command=self.close_active_account).pack(side='left', padx=6)

        cols = ('order_id', 'mesa', 'abierta_desde', 'comensales', 'total', 'consumo')
        self.active_accounts_tv = ttk.Treeview(frame, columns=cols, show='headings', height=22)
        for c, t, w in [
            ('order_id', 'Cuenta', 90),
            ('mesa', 'Mesa', 140),
            ('abierta_desde', 'Abierta desde', 180),
            ('comensales', 'Comensales', 100),
            ('total', 'Subtotal', 120),
            ('consumo', 'Consumo (resumen)', 620),
        ]:
            self.active_accounts_tv.heading(c, text=t)
            self.active_accounts_tv.column(c, width=w)
        self.active_accounts_tv.pack(fill='both', expand=True, pady=(8, 0))
        self.active_accounts_tv.bind('<<TreeviewSelect>>', lambda _: self.load_active_account_detail())

        ttk.Label(frame, text='Detalle de consumo (lista en orden de captura)').pack(anchor='w', pady=(8, 0))
        dcols = ('n', 'hora', 'producto', 'cantidad', 'comentario')
        self.active_detail_tv = ttk.Treeview(frame, columns=dcols, show='headings', height=8)
        for c, t, w in [
            ('n', '#', 40),
            ('hora', 'Hora', 90),
            ('producto', 'Producto', 180),
            ('cantidad', 'Cantidad', 90),
            ('comentario', 'Comentario', 520),
        ]:
            self.active_detail_tv.heading(c, text=t)
            self.active_detail_tv.column(c, width=w)
        self.active_detail_tv.pack(fill='both', expand=True, pady=(4, 0))

    def _get_order_consumption_lines(self, order_id):
        items = self.db.q(
            '''
            SELECT oi.product_id, p.name, oi.quantity, COALESCE(substr(oi.added_at,12,8), '--:--:--') AS hora
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id=?
            ORDER BY oi.id
            ''',
            (order_id,),
        ).fetchall()
        comments = self.db.q(
            '''
            SELECT product_id, comment
            FROM order_comments
            WHERE order_id=?
            ORDER BY id
            ''',
            (order_id,),
        ).fetchall()
        comments_by_product = {}
        for c in comments:
            pid = c['product_id']
            if pid not in comments_by_product:
                comments_by_product[pid] = []
            comments_by_product[pid].append(c['comment'])

        lines = []
        for idx, it in enumerate(items, start=1):
            queue = comments_by_product.get(it['product_id'], [])
            comment = queue.pop(0) if queue else ''
            lines.append(
                {
                    'n': idx,
                    'hora': it['hora'],
                    'producto': it['name'],
                    'cantidad': it['quantity'],
                    'comentario': comment,
                }
            )
        return lines

    def refresh_active_accounts_ui(self):
        if not hasattr(self, 'active_accounts_tv'):
            return
        for i in self.active_accounts_tv.get_children():
            self.active_accounts_tv.delete(i)
        for i in self.active_detail_tv.get_children():
            self.active_detail_tv.delete(i)
        rows = self.db.q(
            '''
            SELECT o.id AS order_id, t.name AS mesa, t.opened_at, t.people_count, o.total
            FROM orders o
            JOIN cafe_tables t ON t.id = o.table_id
            WHERE o.status='open' AND t.status='open'
            ORDER BY t.id
            '''
        ).fetchall()
        for r in rows:
            lines = self._get_order_consumption_lines(r['order_id'])
            consumo_parts = []
            for line in lines[:3]:
                txt = f"{line['producto']} x{line['cantidad']:.2f}"
                if line['comentario']:
                    txt += f" ({line['comentario']})"
                consumo_parts.append(txt)
            consumo_txt = ' | '.join(consumo_parts)
            if len(lines) > 3:
                consumo_txt += ' | ...'
            if not consumo_txt:
                consumo_txt = '-'

            self.active_accounts_tv.insert(
                '',
                'end',
                values=(r['order_id'], r['mesa'], r['opened_at'] or '-', r['people_count'] or 0, f"{r['total']:.2f}", consumo_txt),
            )
        children = self.active_accounts_tv.get_children()
        if children:
            self.active_accounts_tv.selection_set(children[0])
            self.active_accounts_tv.focus(children[0])
            self.load_active_account_detail()

    def load_active_account_detail(self):
        for i in self.active_detail_tv.get_children():
            self.active_detail_tv.delete(i)
        sel = self.active_accounts_tv.selection()
        if not sel:
            return
        order_id = int(self.active_accounts_tv.item(sel[0], 'values')[0])
        lines = self._get_order_consumption_lines(order_id)
        for line in lines:
            self.active_detail_tv.insert(
                '',
                'end',
                values=(line['n'], line['hora'], line['producto'], f"{line['cantidad']:.2f}", line['comentario']),
            )

    def close_active_account(self):
        sel = self.active_accounts_tv.selection()
        if not sel:
            messagebox.showwarning('Cuenta Activa', 'Selecciona una cuenta activa.')
            return
        values = self.active_accounts_tv.item(sel[0], 'values')
        order_id = int(values[0])
        order = self.db.q('SELECT id, table_id, total FROM orders WHERE id=?', (order_id,)).fetchone()
        if not order:
            messagebox.showerror('Cuenta Activa', 'No se encontro la cuenta seleccionada.')
            return
        if float(order['total']) <= 0:
            messagebox.showwarning('Cuenta Activa', 'No puedes cerrar una cuenta sin consumo.')
            return

        self.db.execute('UPDATE orders SET status=? WHERE id=?', ('checkout', order_id))
        self.db.execute('UPDATE cafe_tables SET status=? WHERE id=?', ('checkout', order['table_id']))
        self.refresh_all()
        self.notebook.select(self.checkout_tab)
        for iid in self.open_orders_tv.get_children():
            if int(self.open_orders_tv.item(iid, 'values')[0]) == order_id:
                self.open_orders_tv.selection_set(iid)
                self.open_orders_tv.focus(iid)
                break
        self.load_order_detail()
        messagebox.showinfo('Cuenta Activa', f'Cuenta #{order_id} enviada a Cobro.')

    # ---------------- Cobro ----------------
    def _build_checkout_tab(self):
        frame = ttk.Frame(self.checkout_tab, padding=10)
        frame.pack(fill='both', expand=True)

        top = ttk.Frame(frame)
        top.pack(fill='x')
        ttk.Button(top, text='Refrescar', command=self.refresh_checkout_ui).pack(side='left')

        body = ttk.Frame(frame)
        body.pack(fill='both', expand=True, pady=8)

        left = ttk.Frame(body)
        left.pack(side='left', fill='both', expand=True)
        ttk.Label(left, text='Cuentas listas para cobro').pack(anchor='w')
        ocols = ('id', 'mesa', 'fecha', 'total')
        self.open_orders_tv = ttk.Treeview(left, columns=ocols, show='headings', height=18)
        for c, t, w in [('id', 'Pedido', 80), ('mesa', 'Mesa', 120), ('fecha', 'Fecha', 170), ('total', 'Total', 100)]:
            self.open_orders_tv.heading(c, text=t)
            self.open_orders_tv.column(c, width=w)
        self.open_orders_tv.pack(fill='both', expand=True)
        self.open_orders_tv.bind('<<TreeviewSelect>>', lambda _: self.load_order_detail())

        right = ttk.Frame(body)
        right.pack(side='right', fill='both', expand=True, padx=(10, 0))
        ttk.Label(right, text='Detalle').pack(anchor='w')
        dcols = ('hora', 'prod', 'qty', 'price', 'sub')
        self.order_detail_tv = ttk.Treeview(right, columns=dcols, show='headings', height=16)
        for c, t, w in [('hora', 'Hora', 90), ('prod', 'Producto', 180), ('qty', 'Cantidad', 80), ('price', 'P.Unit', 90), ('sub', 'Subtotal', 90)]:
            self.order_detail_tv.heading(c, text=t)
            self.order_detail_tv.column(c, width=w)
        self.order_detail_tv.pack(fill='both', expand=True)

        ttk.Label(right, text='Comentarios del pedido').pack(anchor='w', pady=(6, 0))
        ccols = ('hora', 'producto', 'comentario')
        self.order_comments_tv = ttk.Treeview(right, columns=ccols, show='headings', height=5)
        for c, t, w in [('hora', 'Hora', 90), ('producto', 'Producto', 140), ('comentario', 'Comentario', 320)]:
            self.order_comments_tv.heading(c, text=t)
            self.order_comments_tv.column(c, width=w)
        self.order_comments_tv.pack(fill='x')

        pay = ttk.Frame(right)
        pay.pack(fill='x', pady=8)
        ttk.Label(pay, text='Metodo:').pack(side='left')
        self.pay_method = ttk.Combobox(pay, state='readonly', values=['Efectivo', 'Tarjeta', 'Transferencia'], width=15)
        self.pay_method.current(0)
        self.pay_method.pack(side='left', padx=5)
        ttk.Button(pay, text='Cobrar y cerrar mesa', command=self.pay_order).pack(side='right')

        custom = ttk.LabelFrame(right, text='Propina', padding=8)
        custom.pack(fill='x', pady=(4, 0))
        self.tip_custom_pct_var = tk.StringVar(value='')
        self.tip_custom_amt_var = tk.StringVar(value='')
        ttk.Label(custom, text='Porcentaje %:').pack(side='left')
        self.tip_pct_entry = ttk.Entry(custom, textvariable=self.tip_custom_pct_var, width=10)
        self.tip_pct_entry.pack(side='left', padx=4)
        self.tip_pct_entry.bind('<KeyRelease>', lambda _: self.on_tip_input_change('pct'))
        ttk.Label(custom, text='Importe $:').pack(side='left')
        self.tip_amt_entry = ttk.Entry(custom, textvariable=self.tip_custom_amt_var, width=10)
        self.tip_amt_entry.pack(side='left', padx=4)
        self.tip_amt_entry.bind('<KeyRelease>', lambda _: self.on_tip_input_change('amt'))

        summary = ttk.Frame(right)
        summary.pack(fill='x', pady=(6, 0))
        self.checkout_subtotal_var = tk.StringVar(value='Subtotal: $0.00')
        self.tip_value_var = tk.StringVar(value='Propina: $0.00')
        self.pay_total_var = tk.StringVar(value='Total a cobrar: $0.00')
        ttk.Label(summary, textvariable=self.checkout_subtotal_var).pack(anchor='w')
        ttk.Label(summary, textvariable=self.tip_value_var).pack(anchor='w')
        ttk.Label(summary, textvariable=self.pay_total_var, font=('Segoe UI', 11, 'bold')).pack(anchor='w')

    # ---------------- Historial de Cobro ----------------
    def _build_history_tab(self):
        frame = ttk.Frame(self.history_tab, padding=10)
        frame.pack(fill='both', expand=True)

        top = ttk.Frame(frame)
        top.pack(fill='x')
        ttk.Button(top, text='Refrescar', command=self.refresh_history_ui).pack(side='left')
        ttk.Button(top, text='Devolver a Cobro', command=self.return_to_checkout).pack(side='left', padx=6)

        cols = ('payment_id', 'order_id', 'mesa', 'fecha_pago', 'metodo', 'subtotal', 'propina', 'total')
        self.history_tv = ttk.Treeview(frame, columns=cols, show='headings', height=22)
        for c, t, w in [
            ('payment_id', 'Pago', 80),
            ('order_id', 'Cuenta', 80),
            ('mesa', 'Mesa', 120),
            ('fecha_pago', 'Fecha pago', 170),
            ('metodo', 'Metodo', 110),
            ('subtotal', 'Subtotal', 100),
            ('propina', 'Propina', 100),
            ('total', 'Total', 100),
        ]:
            self.history_tv.heading(c, text=t)
            self.history_tv.column(c, width=w)
        self.history_tv.pack(fill='both', expand=True, pady=(8, 0))

    def refresh_history_ui(self):
        if not hasattr(self, 'history_tv'):
            return
        for i in self.history_tv.get_children():
            self.history_tv.delete(i)
        rows = self.db.q(
            '''
            SELECT p.id AS payment_id, o.id AS order_id, t.name AS mesa, p.paid_at, p.method,
                   p.base_amount, p.tip_amount, p.amount
            FROM payments p
            JOIN orders o ON o.id = p.order_id
            JOIN cafe_tables t ON t.id = o.table_id
            WHERE o.status='paid'
            ORDER BY p.id DESC
            '''
        ).fetchall()
        for r in rows:
            self.history_tv.insert(
                '',
                'end',
                values=(
                    r['payment_id'],
                    r['order_id'],
                    r['mesa'],
                    r['paid_at'],
                    r['method'],
                    f"{(r['base_amount'] or 0):.2f}",
                    f"{(r['tip_amount'] or 0):.2f}",
                    f"{(r['amount'] or 0):.2f}",
                ),
            )

    def _select_checkout_order(self, order_id):
        self.notebook.select(self.checkout_tab)
        for iid in self.open_orders_tv.get_children():
            if int(self.open_orders_tv.item(iid, 'values')[0]) == order_id:
                self.open_orders_tv.selection_set(iid)
                self.open_orders_tv.focus(iid)
                break
        self.load_order_detail()

    def return_to_checkout(self):
        sel = self.history_tv.selection()
        if not sel:
            messagebox.showwarning('Historial', 'Selecciona un cobro para devolver.')
            return
        vals = self.history_tv.item(sel[0], 'values')
        order_id = int(vals[1])

        order = self.db.q('SELECT id, table_id FROM orders WHERE id=?', (order_id,)).fetchone()
        if not order:
            messagebox.showerror('Historial', 'No se encontro la cuenta.')
            return

        payment = self.db.q('SELECT amount FROM payments WHERE order_id=? ORDER BY id DESC LIMIT 1', (order_id,)).fetchone()
        paid_amount = float(payment['amount']) if payment else 0.0

        self.db.execute('DELETE FROM payments WHERE order_id=?', (order_id,))
        self.db.execute('UPDATE orders SET status=? WHERE id=?', ('checkout', order_id))
        self.db.execute(
            'UPDATE cafe_tables SET status=?, closed_at=NULL, total_spent = CASE WHEN total_spent - ? < 0 THEN 0 ELSE total_spent - ? END WHERE id=?',
            ('checkout', paid_amount, paid_amount, order['table_id']),
        )
        self.refresh_all()
        self._select_checkout_order(order_id)
        messagebox.showinfo('Historial', f'Cuenta #{order_id} devuelta a Cobro.')

    def refresh_checkout_ui(self):
        for i in self.open_orders_tv.get_children():
            self.open_orders_tv.delete(i)
        rows = self.db.q(
            '''
            SELECT o.id, t.name as mesa, o.created_at, o.total
            FROM orders o
            JOIN cafe_tables t ON t.id = o.table_id
            WHERE o.status='checkout'
            ORDER BY o.id DESC
            '''
        ).fetchall()
        for r in rows:
            self.open_orders_tv.insert('', 'end', values=(r['id'], r['mesa'], r['created_at'], f"{r['total']:.2f}"))
        children = self.open_orders_tv.get_children()
        if children and not self.open_orders_tv.selection():
            self.open_orders_tv.selection_set(children[0])
            self.open_orders_tv.focus(children[0])
        self.load_order_detail()

    def load_order_detail(self):
        for i in self.order_detail_tv.get_children():
            self.order_detail_tv.delete(i)
        for i in self.order_comments_tv.get_children():
            self.order_comments_tv.delete(i)
        sel = self.open_orders_tv.selection()
        if not sel:
            self.tip_custom_pct_var.set('')
            self.tip_custom_amt_var.set('')
            self._sync_tip_entry_state()
            self.checkout_subtotal_var.set('Subtotal: $0.00')
            self.tip_value_var.set('Propina: $0.00')
            self.pay_total_var.set('Total a cobrar: $0.00')
            return
        oid = int(self.open_orders_tv.item(sel[0], 'values')[0])
        rows = self.db.q(
            '''
            SELECT p.name, oi.quantity, oi.unit_price, oi.subtotal, COALESCE(substr(oi.added_at,12,8), '--:--:--') AS hora
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id=?
            ORDER BY oi.id
            ''',
            (oid,),
        ).fetchall()
        total = 0
        for r in rows:
            self.order_detail_tv.insert('', 'end', values=(r['hora'], r['name'], f"{r['quantity']:.2f}", f"{r['unit_price']:.2f}", f"{r['subtotal']:.2f}"))
            total += r['subtotal']
        comments = self.db.q(
            '''
            SELECT COALESCE(substr(oc.created_at,12,8), '--:--:--') AS hora,
                   COALESCE(p.name, 'General') AS producto,
                   oc.comment
            FROM order_comments oc
            LEFT JOIN products p ON p.id = oc.product_id
            WHERE order_id=?
            ORDER BY oc.id
            ''',
            (oid,),
        ).fetchall()
        for c in comments:
            self.order_comments_tv.insert('', 'end', values=(c['hora'], c['producto'], c['comment']))
        self.tip_custom_pct_var.set('')
        self.tip_custom_amt_var.set('')
        self._sync_tip_entry_state()
        self.recalculate_checkout_total()

    def _parse_float(self, text):
        try:
            return float(str(text).strip())
        except Exception:
            return 0.0

    def _sync_tip_entry_state(self):
        pct_text = self.tip_custom_pct_var.get().strip()
        amt_text = self.tip_custom_amt_var.get().strip()
        pct_val = self._parse_float(pct_text)
        amt_val = self._parse_float(amt_text)
        if pct_text and pct_val > 0:
            self.tip_amt_entry.configure(state='disabled')
            self.tip_pct_entry.configure(state='normal')
        elif amt_text and amt_val > 0:
            self.tip_pct_entry.configure(state='disabled')
            self.tip_amt_entry.configure(state='normal')
        else:
            self.tip_pct_entry.configure(state='normal')
            self.tip_amt_entry.configure(state='normal')

    def on_tip_input_change(self, source):
        if source == 'pct' and self._parse_float(self.tip_custom_pct_var.get()) > 0:
            self.tip_custom_amt_var.set('')
        if source == 'amt' and self._parse_float(self.tip_custom_amt_var.get()) > 0:
            self.tip_custom_pct_var.set('')
        self._sync_tip_entry_state()
        self.recalculate_checkout_total()

    def _get_tip_amount(self, subtotal):
        pct = max(0.0, self._parse_float(self.tip_custom_pct_var.get()))
        amt = max(0.0, self._parse_float(self.tip_custom_amt_var.get()))
        if pct > 0:
            return subtotal * (pct / 100.0)
        if amt > 0:
            return amt
        return 0.0

    def recalculate_checkout_total(self):
        sel = self.open_orders_tv.selection()
        if not sel:
            return
        subtotal = self._parse_float(self.open_orders_tv.item(sel[0], 'values')[3])
        tip = self._get_tip_amount(subtotal)
        total = subtotal + tip
        self.checkout_subtotal_var.set(f'Subtotal: ${subtotal:,.2f}')
        self.tip_value_var.set(f'Propina: ${tip:,.2f}')
        self.pay_total_var.set(f'Total a cobrar: ${total:,.2f}')

    def pay_order(self):
        sel = self.open_orders_tv.selection()
        if not sel:
            messagebox.showwarning('Cobro', 'Selecciona un pedido.')
            return

        oid = int(self.open_orders_tv.item(sel[0], 'values')[0])
        order = self.db.q('SELECT id, table_id, total FROM orders WHERE id=?', (oid,)).fetchone()
        items = self.db.q('SELECT product_id, quantity FROM order_items WHERE order_id=?', (oid,)).fetchall()

        for item in items:
            product = self.db.q('SELECT stock, name FROM products WHERE id=?', (item['product_id'],)).fetchone()
            if item['quantity'] > product['stock']:
                messagebox.showerror('Stock', f"No hay stock suficiente para {product['name']}.")
                return

        for item in items:
            self.db.execute(
                'UPDATE products SET stock = stock - ? WHERE id = ?',
                (item['quantity'], item['product_id']),
            )

        method = self.pay_method.get()
        now = self.now()
        subtotal = float(order['total'])
        tip = self._get_tip_amount(subtotal)
        total_paid = subtotal + tip
        self.db.execute(
            'INSERT INTO payments(order_id, method, base_amount, tip_amount, amount, paid_at) VALUES(?,?,?,?,?,?)',
            (oid, method, subtotal, tip, total_paid, now),
        )
        self.db.execute('UPDATE orders SET status=? WHERE id=?', ('paid', oid))
        self.db.execute(
            'UPDATE cafe_tables SET status=?, closed_at=?, total_spent = total_spent + ? WHERE id=?',
            ('closed', now, total_paid, order['table_id']),
        )

        self.refresh_all()
        messagebox.showinfo('Cobro', f'Cuenta #{oid} cobrada.\nSubtotal: ${subtotal:,.2f}\nPropina: ${tip:,.2f}\nTotal: ${total_paid:,.2f}')

    # ---------------- Inventario ----------------
    def _build_inventory_tab(self):
        frame = ttk.Frame(self.inventory_tab, padding=10)
        frame.pack(fill='both', expand=True)

        cols = ('id', 'name', 'cat', 'price', 'stock', 'min')
        self.inventory_tv = ttk.Treeview(frame, columns=cols, show='headings', height=18)
        for c, t, w in [
            ('id', 'ID', 60),
            ('name', 'Producto', 260),
            ('cat', 'Categoria', 160),
            ('price', 'Precio', 100),
            ('stock', 'Stock', 100),
            ('min', 'Minimo', 100),
        ]:
            self.inventory_tv.heading(c, text=t)
            self.inventory_tv.column(c, width=w)
        self.inventory_tv.pack(fill='both', expand=True)

        form = ttk.Frame(frame)
        form.pack(fill='x', pady=8)

        self.i_name = tk.StringVar()
        self.i_cat = tk.StringVar(value='General')
        self.i_price = tk.DoubleVar(value=0)
        self.i_stock = tk.DoubleVar(value=0)
        self.i_min = tk.DoubleVar(value=0)

        for txt, var, w in [
            ('Nombre', self.i_name, 22),
            ('Categoria', self.i_cat, 14),
            ('Precio', self.i_price, 10),
            ('Stock', self.i_stock, 10),
            ('Minimo', self.i_min, 10),
        ]:
            ttk.Label(form, text=f'{txt}:').pack(side='left')
            ttk.Entry(form, textvariable=var, width=w).pack(side='left', padx=4)

        ttk.Button(form, text='Agregar producto', command=self.add_product).pack(side='left', padx=5)
        ttk.Button(form, text='Actualizar seleccionado', command=self.update_product).pack(side='left', padx=5)
        ttk.Button(form, text='Cargar seleccionado', command=self.load_selected_inventory).pack(side='left', padx=5)
        ttk.Button(form, text='Refrescar', command=self.refresh_inventory_ui).pack(side='right')

    def refresh_inventory_ui(self):
        for i in self.inventory_tv.get_children():
            self.inventory_tv.delete(i)
        rows = self.db.q('SELECT id, name, category, price, stock, min_stock FROM products ORDER BY name').fetchall()
        for r in rows:
            tag = 'low' if r['stock'] <= r['min_stock'] else ''
            self.inventory_tv.insert(
                '',
                'end',
                values=(r['id'], r['name'], r['category'], f"{r['price']:.2f}", f"{r['stock']:.2f}", f"{r['min_stock']:.2f}"),
                tags=(tag,),
            )
        self.inventory_tv.tag_configure('low', background='#ffe6e6')

    def add_product(self):
        try:
            self.db.execute(
                'INSERT INTO products(name, category, price, stock, min_stock) VALUES(?,?,?,?,?)',
                (self.i_name.get().strip(), self.i_cat.get().strip(), float(self.i_price.get()), float(self.i_stock.get()), float(self.i_min.get())),
            )
            self.refresh_all()
            messagebox.showinfo('Inventario', 'Producto agregado.')
        except sqlite3.IntegrityError:
            messagebox.showerror('Error', 'Nombre repetido o datos invalidos.')
        except Exception as e:
            messagebox.showerror('Error', str(e))

    def load_selected_inventory(self):
        sel = self.inventory_tv.selection()
        if not sel:
            return
        v = self.inventory_tv.item(sel[0], 'values')
        self.i_name.set(v[1])
        self.i_cat.set(v[2])
        self.i_price.set(float(v[3]))
        self.i_stock.set(float(v[4]))
        self.i_min.set(float(v[5]))

    def update_product(self):
        sel = self.inventory_tv.selection()
        if not sel:
            messagebox.showwarning('Inventario', 'Selecciona un producto.')
            return
        pid = int(self.inventory_tv.item(sel[0], 'values')[0])
        try:
            self.db.execute(
                'UPDATE products SET name=?, category=?, price=?, stock=?, min_stock=? WHERE id=?',
                (
                    self.i_name.get().strip(),
                    self.i_cat.get().strip(),
                    float(self.i_price.get()),
                    float(self.i_stock.get()),
                    float(self.i_min.get()),
                    pid,
                ),
            )
            self.refresh_all()
            messagebox.showinfo('Inventario', 'Producto actualizado.')
        except sqlite3.IntegrityError:
            messagebox.showerror('Error', 'Nombre repetido o datos invalidos.')
        except Exception as e:
            messagebox.showerror('Error', str(e))

    # ---------------- Analitica ----------------
    def _build_analytics_tab(self):
        frame = ttk.Frame(self.analytics_tab, padding=10)
        frame.pack(fill='both', expand=True)

        top = ttk.Frame(frame)
        top.pack(fill='x')
        ttk.Label(top, text='Ultimos dias:').pack(side='left')
        self.days_var = tk.IntVar(value=30)
        ttk.Spinbox(top, from_=1, to=365, textvariable=self.days_var, width=7).pack(side='left', padx=5)
        ttk.Button(top, text='Actualizar graficas', command=self.refresh_analytics).pack(side='left')

        self.figure = Figure(figsize=(12, 6), dpi=100)
        self.ax1 = self.figure.add_subplot(221)
        self.ax2 = self.figure.add_subplot(222)
        self.ax3 = self.figure.add_subplot(223)
        self.ax4 = self.figure.add_subplot(224)
        self.figure.tight_layout(pad=3)

        self.canvas = FigureCanvasTkAgg(self.figure, master=frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

    def refresh_analytics(self):
        if hasattr(self, 'days_var'):
            try:
                days = int(self.days_var.get())
            except (ValueError, tk.TclError):
                days = 30
                self.days_var.set(days)
            if days < 1:
                days = 30
                self.days_var.set(days)
        else:
            days = 30

        self.ax1.clear()
        self.ax2.clear()
        self.ax3.clear()
        self.ax4.clear()

        # Top productos
        rows = self.db.q(
            '''
            SELECT p.name, SUM(oi.quantity) AS qty
            FROM order_items oi
            JOIN orders o ON o.id=oi.order_id
            JOIN products p ON p.id=oi.product_id
            WHERE o.status='paid' AND datetime(o.created_at) >= datetime('now', ?)
            GROUP BY p.id
            ORDER BY qty DESC
            LIMIT 6
            ''',
            (f'-{days} day',),
        ).fetchall()
        if rows:
            names = [r['name'] for r in rows]
            qtys = [r['qty'] for r in rows]
            self.ax1.bar(names, qtys, color='#9c6644')
            self.ax1.set_title('Top productos consumidos')
            self.ax1.tick_params(axis='x', rotation=25)
        else:
            self.ax1.text(0.5, 0.5, 'Sin datos', ha='center')

        # Ingreso diario
        rows = self.db.q(
            '''
            SELECT substr(paid_at,1,10) AS d, SUM(amount) AS total
            FROM payments
            WHERE datetime(paid_at) >= datetime('now', ?)
            GROUP BY d
            ORDER BY d
            ''',
            (f'-{days} day',),
        ).fetchall()
        if rows:
            ds = [r['d'] for r in rows]
            totals = [r['total'] for r in rows]
            self.ax2.plot(ds, totals, marker='o', color='#386641')
            self.ax2.set_title('Ingreso diario')
            self.ax2.tick_params(axis='x', rotation=30)
        else:
            self.ax2.text(0.5, 0.5, 'Sin datos', ha='center')

        # Tiempo promedio de estancia por mesa (minutos)
        rows = self.db.q(
            '''
            SELECT name, AVG((julianday(closed_at)-julianday(opened_at))*24*60) AS mins
            FROM cafe_tables
            WHERE opened_at IS NOT NULL AND closed_at IS NOT NULL
              AND datetime(closed_at) >= datetime('now', ?)
            GROUP BY id
            ORDER BY mins DESC
            LIMIT 8
            ''',
            (f'-{days} day',),
        ).fetchall()
        if rows:
            mesas = [r['name'] for r in rows]
            mins = [r['mins'] for r in rows]
            self.ax3.barh(mesas, mins, color='#6a994e')
            self.ax3.set_title('Tiempo promedio por mesa (min)')
        else:
            self.ax3.text(0.5, 0.5, 'Sin datos', ha='center')

        # Ticket promedio por pedido
        row = self.db.q(
            '''
            SELECT COUNT(*) AS n, AVG(total) AS avg_total, SUM(total) AS sum_total
            FROM orders
            WHERE status='paid' AND datetime(created_at) >= datetime('now', ?)
            ''',
            (f'-{days} day',),
        ).fetchone()
        n = row['n'] or 0
        avg_total = row['avg_total'] or 0
        sum_total = row['sum_total'] or 0
        self.ax4.axis('off')
        self.ax4.set_title('Resumen comercial')
        txt = (
            f'Pedidos pagados: {n}\n'
            f'Ticket promedio: ${avg_total:,.2f}\n'
            f'Ingreso total: ${sum_total:,.2f}'
        )
        self.ax4.text(0.05, 0.55, txt, fontsize=12)

        if hasattr(self, 'canvas'):
            self.figure.tight_layout(pad=2.2)
            self.canvas.draw_idle()


if __name__ == '__main__':
    app = CafeteriaApp()
    app.mainloop()
