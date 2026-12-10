import csv
import json
import os
import shutil
import sys
import tkinter as tk
from datetime import datetime, date
from tkinter import ttk, messagebox, filedialog


DATA_DIR = "data"
BACKUP_DIR = "backups"
STATUSES = ["Принят", "Диагностика", "Выполняется",
            "Ожидает запчасти", "Готов", "Выдан клиенту", "Отменён"]
BRANDS = ["Audi", "BMW", "Chery", "Chevrolet", "Ford", "Honda", "Hyundai",
          "Kia", "Lada", "Mazda", "Mercedes-Benz", "Nissan", "Renault",
          "Skoda", "Toyota", "Volkswagen", "Volvo", "Другая"]
DEFAULT_SERVICES = [
    ("Диагностика", 1500.0),
    ("Замена масла", 1200.0),
    ("Ремонт двигателя", 5000.0),
    ("Ремонт подвески", 3500.0),
    ("Ремонт тормозов", 2500.0),
    ("Шиномонтаж", 800.0),
    ("Кузовные работы", 4000.0),
    ("Электрические работы", 2200.0),
]


def money(value):
    return f"{float(value):.2f}"


def parse_float(value, field="Числовое значение"):
    try:
        number = float(str(value).replace(",", ".").strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field}: введите число.")
    if number < 0:
        raise ValueError(f"{field}: число не может быть отрицательным.")
    return number


def valid_phone(value):
    digits = "".join(ch for ch in value if ch.isdigit())
    return 10 <= len(digits) <= 15


def valid_email(value):
    return "@" in value and "." in value.rsplit("@", 1)[-1]


def parse_date(value, field="Дата"):
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{field}: используйте формат ГГГГ-ММ-ДД.")


class DataStore:
    def __init__(self, directory=DATA_DIR):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)
        self.clients = []
        self.cars = []
        self.orders = []
        self.services = []
        self.parts = []
        self.load_error = None
        try:
            self.load()
        except (ValueError, json.JSONDecodeError) as exc:
            self.load_error = str(exc)
        if not self.services:
            self.services = [{"name": name, "price": price} for name, price in DEFAULT_SERVICES]
            self.save_services()

    def path(self, name):
        return os.path.join(self.directory, name)

    def read_csv(self, name, required_fields):
        path = self.path(name)
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                if reader.fieldnames is None or not set(required_fields).issubset(reader.fieldnames):
                    raise ValueError(f"Повреждённая структура файла {name}.")
                return list(reader)
        except (csv.Error, UnicodeDecodeError, OSError) as exc:
            raise ValueError(f"Ошибка чтения {name}: {exc}")

    def write_csv(self, name, fields, rows):
        path = self.path(name)
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8-sig", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            os.replace(tmp, path)
        except (OSError, csv.Error) as exc:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise ValueError(f"Ошибка записи {name}: {exc}")

    def load(self):
        try:
            self.clients = self.read_csv("clients.csv",
                ["id", "full_name", "phone", "email", "address", "notes"])
            self.cars = self.read_csv("cars.csv",
                ["plate", "brand", "model", "year", "color", "vin", "mileage", "owner_id"])
            self.orders = self.read_csv("orders.csv",
                ["number", "client_id", "car_plate", "date", "reason", "mechanic",
                 "deadline", "status", "discount", "service_lines", "part_lines",
                 "total", "history"])
            self.services = self.read_csv("services.csv", ["name", "price"])
            self.parts = self.read_csv("parts.csv", ["name", "article", "quantity", "price"])
            for row in self.services:
                row["price"] = float(row["price"])
            for row in self.parts:
                row["quantity"] = int(row["quantity"])
                row["price"] = float(row["price"])
            for row in self.orders:
                row["discount"] = float(row["discount"])
                row["total"] = float(row["total"])
                row["service_lines"] = json.loads(row["service_lines"] or "[]")
                row["part_lines"] = json.loads(row["part_lines"] or "[]")
                row["history"] = json.loads(row["history"] or "[]")
        except (ValueError, json.JSONDecodeError) as exc:
            raise ValueError(f"Поврежденные данные: {exc}")

    def save_clients(self):
        self.write_csv("clients.csv",
                       ["id", "full_name", "phone", "email", "address", "notes"],
                       self.clients)

    def save_cars(self):
        self.write_csv("cars.csv",
                       ["plate", "brand", "model", "year", "color", "vin", "mileage", "owner_id"],
                       self.cars)

    def save_services(self):
        self.write_csv("services.csv", ["name", "price"], self.services)

    def save_parts(self):
        self.write_csv("parts.csv", ["name", "article", "quantity", "price"], self.parts)

    def save_orders(self):
        rows = []
        for order in self.orders:
            row = dict(order)
            row["service_lines"] = json.dumps(order["service_lines"], ensure_ascii=False)
            row["part_lines"] = json.dumps(order["part_lines"], ensure_ascii=False)
            row["history"] = json.dumps(order["history"], ensure_ascii=False)
            rows.append(row)
        self.write_csv("orders.csv",
                       ["number", "client_id", "car_plate", "date", "reason", "mechanic",
                        "deadline", "status", "discount", "service_lines", "part_lines",
                        "total", "history"],
                       rows)

    def backup(self):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destination = os.path.join(BACKUP_DIR, f"backup_{stamp}")
        shutil.copytree(self.directory, destination)
        return destination


class AutoServiceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Система управления автосервисом")
        self.geometry("1100x750")
        self.minsize(1000, 700)
        try:
            self.store = DataStore()
        except ValueError as exc:
            messagebox.showerror("Ошибка загрузки", str(exc))
            self.store = DataStore()
        if self.store.load_error:
            messagebox.showerror("Ошибка загрузки", self.store.load_error)

        self.selected_client_id = None
        self.selected_car_plate = None
        self.selected_order_number = None
        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        self.client_tab = ttk.Frame(notebook)
        self.car_tab = ttk.Frame(notebook)
        self.order_tab = ttk.Frame(notebook)
        self.search_tab = ttk.Frame(notebook)
        self.stats_tab = ttk.Frame(notebook)
        notebook.add(self.client_tab, text="Клиенты")
        notebook.add(self.car_tab, text="Автомобили")
        notebook.add(self.order_tab, text="Заказ")
        notebook.add(self.search_tab, text="Поиск и заказы")
        notebook.add(self.stats_tab, text="Статистика")
        self._build_clients()
        self._build_cars()
        self._build_order()
        self._build_search()
        self._build_stats()

    def _labeled_entry(self, parent, label, row, width=30):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        entry = ttk.Entry(parent, width=width)
        entry.grid(row=row, column=1, sticky="ew", pady=3)
        return entry

    def _tree(self, parent, columns, headings, height=10):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=height)
        for column, heading in zip(columns, headings):
            tree.heading(column, text=heading)
            tree.column(column, width=120, minwidth=80, anchor="w")
        vscroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hscroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vscroll.set, xscrollcommand=hscroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vscroll.grid(row=0, column=1, sticky="ns")
        hscroll.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return tree

    def _build_clients(self):
        left = ttk.LabelFrame(self.client_tab, text="Данные клиента")
        left.pack(side="left", fill="y", padx=5, pady=5)
        left.columnconfigure(1, weight=1)
        self.client_full_name = self._labeled_entry(left, "Ф.И.О.:", 0)
        self.client_phone = self._labeled_entry(left, "Телефон:", 1)
        self.client_email = self._labeled_entry(left, "Электронная почта:", 2)
        self.client_address = self._labeled_entry(left, "Адрес:", 3)
        ttk.Label(left, text="Примечание:").grid(row=4, column=0, sticky="nw", pady=3)
        self.client_notes = tk.Text(left, width=31, height=5)
        self.client_notes.grid(row=4, column=1, sticky="ew", pady=3)
        buttons = ttk.Frame(left)
        buttons.grid(row=5, column=0, columnspan=2, pady=8)
        ttk.Button(buttons, text="Создать", command=self.create_client).pack(side="left", padx=3)
        ttk.Button(buttons, text="Изменить", command=self.update_client).pack(side="left", padx=3)
        ttk.Button(buttons, text="Удалить", command=self.delete_client).pack(side="left", padx=3)
        ttk.Button(buttons, text="Очистить", command=self.clear_client).pack(side="left", padx=3)

        right = ttk.LabelFrame(self.client_tab, text="Клиенты")
        right.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        self.client_tree = self._tree(right,
            ("id", "full_name", "phone", "email", "cars"),
            ("Номер", "Ф.И.О.", "Телефон", "Почта", "Автомобилей"))
        self.client_tree.bind("<<TreeviewSelect>>", self.load_client_selection)

    def clear_client(self):
        self.selected_client_id = None
        for entry in (self.client_full_name, self.client_phone, self.client_email, self.client_address):
            entry.delete(0, tk.END)
        self.client_notes.delete("1.0", tk.END)
        self.client_tree.selection_remove(self.client_tree.selection())

    def create_client(self):
        try:
            client = self.collect_client()
            client["id"] = str(max([int(c["id"]) for c in self.store.clients] or [0]) + 1)
            self.store.clients.append(client)
            self.store.save_clients()
            self.refresh_all()
            self.clear_client()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def collect_client(self):
        full_name = self.client_full_name.get().strip()
        phone = self.client_phone.get().strip()
        email = self.client_email.get().strip()
        address = self.client_address.get().strip()
        notes = self.client_notes.get("1.0", tk.END).strip()
        if len(full_name.split()) < 2:
            raise ValueError("Введите Ф.И.О. (не менее двух слов).")
        if not valid_phone(phone):
            raise ValueError("Некорректный номер телефона.")
        if not valid_email(email):
            raise ValueError("Некорректный адрес электронной почты.")
        if any(c["phone"] == phone and c["id"] != str(self.selected_client_id or "") for c in self.store.clients):
            raise ValueError("Клиент с таким номером телефона уже зарегистрирован.")
        return {"full_name": full_name, "phone": phone, "email": email,
                "address": address, "notes": notes}

    def update_client(self):
        if not self.selected_client_id:
            messagebox.showwarning("Выбор", "Выберите клиента.")
            return
        try:
            data = self.collect_client()
            client = next(c for c in self.store.clients if c["id"] == self.selected_client_id)
            client.update(data)
            self.store.save_clients()
            self.refresh_all()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def load_client_selection(self, _event=None):
        selection = self.client_tree.selection()
        if not selection:
            return
        values = self.client_tree.item(selection[0], "values")
        self.selected_client_id = str(values[0])
        client = next(c for c in self.store.clients if c["id"] == self.selected_client_id)
        self.client_full_name.delete(0, tk.END)
        self.client_full_name.insert(0, client["full_name"])
        self.client_phone.delete(0, tk.END)
        self.client_phone.insert(0, client["phone"])
        self.client_email.delete(0, tk.END)
        self.client_email.insert(0, client["email"])
        self.client_address.delete(0, tk.END)
        self.client_address.insert(0, client["address"])
        self.client_notes.delete("1.0", tk.END)
        self.client_notes.insert("1.0", client["notes"])

    def delete_client(self):
        if not self.selected_client_id:
            messagebox.showwarning("Выбор", "Выберите клиента.")
            return
        active = [o for o in self.store.orders
                  if o["client_id"] == self.selected_client_id and o["status"] not in ("Выдан клиенту", "Отменён")]
        if active:
            messagebox.showwarning("Удаление запрещено", "У клиента есть активные заказы.")
            return
        if messagebox.askyesno("Удаление", "Удалить выбранного клиента?"):
            cars = [c for c in self.store.cars if c["owner_id"] == self.selected_client_id]
            if cars:
                messagebox.showwarning("Удаление запрещено", "Сначала удалите автомобили клиента.")
                return
            self.store.clients = [c for c in self.store.clients if c["id"] != self.selected_client_id]
            self.store.save_clients()
            self.refresh_all()
            self.clear_client()

    def _build_cars(self):
        left = ttk.LabelFrame(self.car_tab, text="Данные автомобиля")
        left.pack(side="left", fill="y", padx=5, pady=5)
        left.columnconfigure(1, weight=1)
        self.car_plate = self._labeled_entry(left, "Госномер:", 0)
        ttk.Label(left, text="Марка:").grid(row=1, column=0, sticky="w", pady=3)
        self.car_brand = ttk.Combobox(left, values=BRANDS, state="readonly", width=27)
        self.car_brand.grid(row=1, column=1, sticky="ew", pady=3)
        self.car_model = self._labeled_entry(left, "Модель:", 2)
        self.car_year = self._labeled_entry(left, "Год:", 3)
        self.car_color = self._labeled_entry(left, "Цвет:", 4)
        self.car_vin = self._labeled_entry(left, "VIN-код:", 5)
        self.car_mileage = self._labeled_entry(left, "Пробег:", 6)
        ttk.Label(left, text="Владелец:").grid(row=7, column=0, sticky="w", pady=3)
        self.car_owner = ttk.Combobox(left, state="readonly", width=27)
        self.car_owner.grid(row=7, column=1, sticky="ew", pady=3)
        buttons = ttk.Frame(left)
        buttons.grid(row=8, column=0, columnspan=2, pady=8)
        ttk.Button(buttons, text="Создать", command=self.create_car).pack(side="left", padx=3)
        ttk.Button(buttons, text="Изменить", command=self.update_car).pack(side="left", padx=3)
        ttk.Button(buttons, text="Удалить", command=self.delete_car).pack(side="left", padx=3)
        ttk.Button(buttons, text="Очистить", command=self.clear_car).pack(side="left", padx=3)

        right = ttk.LabelFrame(self.car_tab, text="Автомобили")
        right.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        self.car_tree = self._tree(right,
            ("plate", "brand", "model", "year", "mileage", "owner"),
            ("Госномер", "Марка", "Модель", "Год", "Пробег", "Владелец"))
        self.car_tree.bind("<<TreeviewSelect>>", self.load_car_selection)

    def clear_car(self):
        self.selected_car_plate = None
        for entry in (self.car_plate, self.car_model, self.car_year, self.car_color,
                      self.car_vin, self.car_mileage):
            entry.delete(0, tk.END)
        self.car_brand.set("")
        self.car_owner.set("")
        self.car_tree.selection_remove(self.car_tree.selection())

    def collect_car(self):
        plate = self.car_plate.get().strip().upper()
        brand = self.car_brand.get().strip()
        model = self.car_model.get().strip()
        year_text = self.car_year.get().strip()
        color = self.car_color.get().strip()
        vin = self.car_vin.get().strip().upper()
        mileage_text = self.car_mileage.get().strip()
        owner_name = self.car_owner.get().strip()
        if not plate or not brand or not model or not color or not vin:
            raise ValueError("Заполните госномер, марку, модель, цвет и VIN-код.")
        try:
            year = int(year_text)
        except ValueError:
            raise ValueError("Год должен быть целым числом.")
        if year < 1886 or year > date.today().year + 1:
            raise ValueError("Некорректный год автомобиля.")
        mileage = parse_float(mileage_text, "Пробег")
        if not owner_name:
            raise ValueError("Выберите владельца.")
        owner_id = next((c["id"] for c in self.store.clients
                         if c["full_name"] == owner_name), None)
        if owner_id is None:
            raise ValueError("Владелец не найден.")
        if any(c["plate"].upper() == plate and c["plate"] != (self.selected_car_plate or "") for c in self.store.cars):
            raise ValueError("Автомобиль с таким госномером уже зарегистрирован.")
        if any(c["vin"].upper() == vin and c["plate"] != (self.selected_car_plate or "") for c in self.store.cars):
            raise ValueError("Автомобиль с таким VIN-кодом уже зарегистрирован.")
        return {"plate": plate, "brand": brand, "model": model, "year": str(year),
                "color": color, "vin": vin, "mileage": str(int(mileage)),
                "owner_id": owner_id}

    def create_car(self):
        try:
            car = self.collect_car()
            self.store.cars.append(car)
            self.store.save_cars()
            self.refresh_all()
            self.clear_car()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def update_car(self):
        if not self.selected_car_plate:
            messagebox.showwarning("Выбор", "Выберите автомобиль.")
            return
        try:
            data = self.collect_car()
            old_plate = self.selected_car_plate
            car = next(c for c in self.store.cars if c["plate"] == old_plate)
            car.update(data)
            if data["plate"] != old_plate:
                for order in self.store.orders:
                    if order["car_plate"] == old_plate:
                        order["car_plate"] = data["plate"]
                self.store.save_orders()
            self.store.save_cars()
            self.refresh_all()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def load_car_selection(self, _event=None):
        selection = self.car_tree.selection()
        if not selection:
            return
        plate = str(self.car_tree.item(selection[0], "values")[0])
        car = next(c for c in self.store.cars if c["plate"] == plate)
        self.selected_car_plate = plate
        self.car_plate.delete(0, tk.END); self.car_plate.insert(0, car["plate"])
        self.car_brand.set(car["brand"])
        self.car_model.delete(0, tk.END); self.car_model.insert(0, car["model"])
        self.car_year.delete(0, tk.END); self.car_year.insert(0, car["year"])
        self.car_color.delete(0, tk.END); self.car_color.insert(0, car["color"])
        self.car_vin.delete(0, tk.END); self.car_vin.insert(0, car["vin"])
        self.car_mileage.delete(0, tk.END); self.car_mileage.insert(0, car["mileage"])
        owner = next((c["full_name"] for c in self.store.clients if c["id"] == car["owner_id"]), "")
        self.car_owner.set(owner)

    def delete_car(self):
        if not self.selected_car_plate:
            messagebox.showwarning("Выбор", "Выберите автомобиль.")
            return
        active = [o for o in self.store.orders
                  if o["car_plate"] == self.selected_car_plate and o["status"] not in ("Выдан клиенту", "Отменён")]
        if active:
            messagebox.showwarning("Удаление запрещено", "У автомобиля есть активные заказы.")
            return
        if messagebox.askyesno("Удаление", "Удалить выбранный автомобиль?"):
            self.store.cars = [c for c in self.store.cars if c["plate"] != self.selected_car_plate]
            self.store.save_cars()
            self.refresh_all()
            self.clear_car()

    def _build_order(self):
        top = ttk.Frame(self.order_tab)
        top.pack(fill="x", padx=5, pady=5)

        ttk.Label(top, text="Номер:").grid(row=0, column=0, sticky="w")
        self.order_number = ttk.Entry(top, width=12, state="readonly")
        self.order_number.grid(row=0, column=1, sticky="w", padx=5)
        ttk.Label(top, text="Клиент:").grid(row=0, column=2, sticky="w")
        self.order_client = ttk.Combobox(top, state="readonly", width=28)
        self.order_client.grid(row=0, column=3, sticky="w", padx=5)
        self.order_client.bind("<<ComboboxSelected>>", self.update_order_cars)

        ttk.Label(top, text="Автомобиль:").grid(row=0, column=4, sticky="w")
        self.order_car = ttk.Combobox(top, state="readonly", width=16)
        self.order_car.grid(row=0, column=5, sticky="w", padx=5)

        ttk.Label(top, text="Дата:").grid(row=1, column=0, sticky="w", pady=5)
        self.order_date = ttk.Entry(top, width=12)
        self.order_date.grid(row=1, column=1, sticky="w", padx=5)
        self.order_date.insert(0, date.today().isoformat())
        ttk.Label(top, text="Мастер:").grid(row=1, column=2, sticky="w")
        self.order_mechanic = ttk.Combobox(top, state="readonly", width=28)
        self.order_mechanic["values"] = ("Иванов И.И.", "Петров П.П.", "Сидоров С.С.")
        self.order_mechanic.grid(row=1, column=3, sticky="w", padx=5)
        ttk.Label(top, text="Срок:").grid(row=1, column=4, sticky="w")
        self.order_deadline = ttk.Entry(top, width=12)
        self.order_deadline.grid(row=1, column=5, sticky="w", padx=5)

        ttk.Label(top, text="Причина обращения:").grid(row=2, column=0, sticky="nw")
        self.order_reason = tk.Text(top, width=52, height=3)
        self.order_reason.grid(row=2, column=1, columnspan=3, sticky="w", padx=5)
        ttk.Label(top, text="Статус:").grid(row=2, column=4, sticky="w")
        self.order_status = ttk.Combobox(top, values=STATUSES, state="readonly", width=16)
        self.order_status.set("Принят")
        self.order_status.grid(row=2, column=5, sticky="w", padx=5)

        middle = ttk.Frame(self.order_tab)
        middle.pack(fill="both", expand=True, padx=5)
        service_frame = ttk.LabelFrame(middle, text="Услуги")
        service_frame.pack(side="left", fill="both", expand=True, padx=3)
        inputs = ttk.Frame(service_frame)
        inputs.pack(fill="x")
        ttk.Label(inputs, text="Услуга").pack(side="left")
        self.service_name = ttk.Combobox(inputs, state="readonly", width=24)
        self.service_name["values"] = [row["name"] for row in self.store.services]
        self.service_name.pack(side="left", padx=3)
        ttk.Label(inputs, text="Кол-во").pack(side="left")
        self.service_quantity = ttk.Entry(inputs, width=7)
        self.service_quantity.insert(0, "1")
        self.service_quantity.pack(side="left", padx=3)
        ttk.Label(inputs, text="Цена").pack(side="left")
        self.service_price = ttk.Entry(inputs, width=10)
        self.service_price.pack(side="left", padx=3)
        ttk.Button(inputs, text="+", width=3, command=self.add_service_line).pack(side="left", padx=3)
        self.service_name.bind("<<ComboboxSelected>>", self.select_service_price)
        self.service_tree = self._tree(service_frame,
            ("name", "quantity", "price", "cost"),
            ("Услуга", "Количество", "Цена", "Стоимость"), height=6)
        self.service_tree.bind("<Delete>", lambda _e: self.remove_selected_line(self.service_tree))

        part_frame = ttk.LabelFrame(middle, text="Запчасти")
        part_frame.pack(side="left", fill="both", expand=True, padx=3)
        inputs = ttk.Frame(part_frame)
        inputs.pack(fill="x")
        ttk.Label(inputs, text="Название").pack(side="left")
        self.part_name = ttk.Entry(inputs, width=16)
        self.part_name.pack(side="left", padx=2)
        ttk.Label(inputs, text="Артикул").pack(side="left")
        self.part_article = ttk.Entry(inputs, width=10)
        self.part_article.pack(side="left", padx=2)
        ttk.Label(inputs, text="Кол-во").pack(side="left")
        self.part_quantity = ttk.Entry(inputs, width=6)
        self.part_quantity.insert(0, "1")
        self.part_quantity.pack(side="left", padx=2)
        ttk.Label(inputs, text="Цена").pack(side="left")
        self.part_price = ttk.Entry(inputs, width=8)
        self.part_price.pack(side="left", padx=2)
        ttk.Button(inputs, text="+", width=3, command=self.add_part_line).pack(side="left", padx=2)
        self.part_tree = self._tree(part_frame,
            ("name", "article", "quantity", "price", "cost"),
            ("Название", "Артикул", "Количество", "Цена", "Стоимость"), height=6)
        self.part_tree.bind("<Delete>", lambda _e: self.remove_selected_line(self.part_tree))

        bottom = ttk.Frame(self.order_tab)
        bottom.pack(fill="x", padx=5, pady=8)
        ttk.Label(bottom, text="Скидка, %:").pack(side="left")
        self.order_discount = ttk.Entry(bottom, width=8)
        self.order_discount.insert(0, "0")
        self.order_discount.pack(side="left", padx=5)
        self.order_discount.bind("<KeyRelease>", lambda _e: self.calculate_total())
        ttk.Button(bottom, text="Пересчитать", command=self.calculate_total).pack(side="left")
        self.order_total_label = ttk.Label(bottom, text="Итого: 0.00", font=("Segoe UI", 11, "bold"))
        self.order_total_label.pack(side="left", padx=20)
        ttk.Button(bottom, text="Оформить заказ", command=self.create_order).pack(side="right")
        ttk.Button(bottom, text="Очистить форму", command=self.clear_order).pack(side="right", padx=5)

    def next_order_number(self):
        numbers = []
        for order in self.store.orders:
            try:
                numbers.append(int(order["number"].split("-")[1]))
            except (IndexError, ValueError):
                pass
        return f"ORD-{max(numbers or [0]) + 1:04d}"

    def clear_order(self):
        self.order_number.configure(state="normal")
        self.order_number.delete(0, tk.END)
        self.order_number.insert(0, self.next_order_number())
        self.order_number.configure(state="readonly")
        self.order_client.set("")
        self.order_car.set("")
        self.order_cars = []
        self.order_car["values"] = []
        self.order_date.delete(0, tk.END); self.order_date.insert(0, date.today().isoformat())
        self.order_mechanic.set("")
        self.order_deadline.delete(0, tk.END)
        self.order_reason.delete("1.0", tk.END)
        self.order_status.set("Принят")
        self.order_discount.delete(0, tk.END); self.order_discount.insert(0, "0")
        for tree in (self.service_tree, self.part_tree):
            for item in tree.get_children():
                tree.delete(item)
        self.selected_order_number = None
        self.calculate_total()

    def select_service_price(self, _event=None):
        name = self.service_name.get()
        service = next((s for s in self.store.services if s["name"] == name), None)
        if service:
            self.service_price.delete(0, tk.END)
            self.service_price.insert(0, str(service["price"]))

    def add_service_line(self):
        try:
            name = self.service_name.get().strip()
            if not name:
                raise ValueError("Выберите услугу.")
            quantity = parse_float(self.service_quantity.get(), "Количество услуги")
            price = parse_float(self.service_price.get(), "Цена услуги")
            if quantity <= 0:
                raise ValueError("Количество услуги должно быть больше нуля.")
            quantity_number = quantity
            cost = quantity_number * price
            self.service_tree.insert("", "end", values=(name, str(quantity_number).rstrip("0").rstrip("."),
                                                         money(price), money(cost)))
            self.calculate_total()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def add_part_line(self):
        try:
            name = self.part_name.get().strip()
            article = self.part_article.get().strip()
            if not name or not article:
                raise ValueError("Введите название и артикул запчасти.")
            quantity = parse_float(self.part_quantity.get(), "Количество запчасти")
            price = parse_float(self.part_price.get(), "Цена запчасти")
            if quantity <= 0:
                raise ValueError("Количество запчасти должно быть больше нуля.")
            cost = quantity * price
            self.part_tree.insert("", "end", values=(name, article,
                                                      str(quantity).rstrip("0").rstrip("."),
                                                      money(price), money(cost)))
            self.calculate_total()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def remove_selected_line(self, tree):
        for item in tree.selection():
            tree.delete(item)
        self.calculate_total()

    def calculate_total(self):
        services = sum(float(tree.item(item, "values")[3]) for item in self.service_tree.get_children())
        parts = sum(float(tree.item(item, "values")[4]) for item in self.part_tree.get_children())
        try:
            discount = parse_float(self.order_discount.get(), "Скидка")
        except ValueError:
            discount = 0
        if discount > 100:
            discount = 100
        total = (services + parts) * (1 - discount / 100)
        self.order_total_label.configure(text=f"Итого: {money(total)}")
        return total

    def update_order_cars(self, _event=None):
        client_name = self.order_client.get()
        client = next((c for c in self.store.clients if c["full_name"] == client_name), None)
        plates = []
        if client:
            plates = [c["plate"] for c in self.store.cars if c["owner_id"] == client["id"]]
        self.order_car["values"] = plates
        self.order_car.set("")

    def create_order(self):
        try:
            client_name = self.order_client.get().strip()
            client = next((c for c in self.store.clients if c["full_name"] == client_name), None)
            if not client:
                raise ValueError("Выберите клиента.")
            plate = self.order_car.get().strip()
            car = next((c for c in self.store.cars if c["plate"] == plate), None)
            if not car:
                raise ValueError("Выберите автомобиль.")
            if car["owner_id"] != client["id"]:
                raise ValueError("Выбранный автомобиль не принадлежит клиенту.")
            order_date = parse_date(self.order_date.get(), "Дата заказа")
            deadline = parse_date(self.order_deadline.get(), "Срок выполнения")
            mechanic = self.order_mechanic.get().strip()
            if not mechanic:
                raise ValueError("Выберите мастера.")
            reason = self.order_reason.get("1.0", tk.END).strip()
            if not reason:
                raise ValueError("Укажите причину обращения.")
            discount = parse_float(self.order_discount.get(), "Скидка")
            if discount > 100:
                raise ValueError("Скидка должна быть от 0 до 100 процентов.")
            service_lines = []
            for item in self.service_tree.get_children():
                name, quantity, price, cost = self.service_tree.item(item, "values")
                service_lines.append({"name": name, "quantity": float(quantity),
                                      "price": float(price), "cost": float(cost)})
            part_lines = []
            for item in self.part_tree.get_children():
                name, article, quantity, price, cost = self.part_tree.item(item, "values")
                part_lines.append({"name": name, "article": article, "quantity": float(quantity),
                                   "price": float(price), "cost": float(cost)})
            if not service_lines:
                raise ValueError("Заказ должен содержать хотя бы одну услугу.")
            number = self.order_number.get() or self.next_order_number()
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            status = self.order_status.get()
            total = self.calculate_total()
            order = {"number": number, "client_id": client["id"], "car_plate": plate,
                     "date": order_date.isoformat(), "reason": reason, "mechanic": mechanic,
                     "deadline": deadline.isoformat(), "status": status,
                     "discount": discount, "service_lines": service_lines,
                     "part_lines": part_lines, "total": total,
                     "history": [{"status": status, "datetime": now}]}
            self.store.orders.append(order)
            self.store.save_orders()
            for line in part_lines:
                existing = next((p for p in self.store.parts if p["article"] == line["article"]), None)
                if existing:
                    existing["name"] = line["name"]
                    existing["price"] = line["price"]
                else:
                    self.store.parts.append({"name": line["name"], "article": line["article"],
                                             "quantity": int(line["quantity"]), "price": line["price"]})
            self.store.save_parts()
            self.refresh_all()
            self.clear_order()
            messagebox.showinfo("Заказ оформлен", f"Создан заказ {number}.")
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def _build_search(self):
        toolbar = ttk.LabelFrame(self.search_tab, text="Поиск и фильтрация")
        toolbar.pack(fill="x", padx=5, pady=5)
        ttk.Label(toolbar, text="Поиск:").grid(row=0, column=0, padx=3, pady=3)
        self.search_text = ttk.Entry(toolbar, width=25)
        self.search_text.grid(row=0, column=1, padx=3)
        ttk.Label(toolbar, text="Статус:").grid(row=0, column=2, padx=3)
        self.filter_status = ttk.Combobox(toolbar, values=["Все"] + STATUSES, state="readonly", width=18)
        self.filter_status.set("Все")
        self.filter_status.grid(row=0, column=3)
        ttk.Label(toolbar, text="Мастер:").grid(row=0, column=4, padx=3)
        self.filter_mechanic = ttk.Combobox(toolbar, state="readonly", width=18)
        self.filter_mechanic["values"] = ["Все", "Иванов И.И.", "Петров П.П.", "Сидоров С.С."]
        self.filter_mechanic.set("Все")
        self.filter_mechanic.grid(row=0, column=5)
        ttk.Label(toolbar, text="Марка:").grid(row=1, column=0, padx=3)
        self.filter_brand = ttk.Combobox(toolbar, values=["Все"] + BRANDS, state="readonly", width=18)
        self.filter_brand.set("Все")
        self.filter_brand.grid(row=1, column=1)
        ttk.Label(toolbar, text="Даты:").grid(row=1, column=2)
        self.filter_date_from = ttk.Entry(toolbar, width=12)
        self.filter_date_from.grid(row=1, column=3)
        self.filter_date_to = ttk.Entry(toolbar, width=12)
        self.filter_date_to.grid(row=1, column=4)
        ttk.Label(toolbar, text="Цена от-до:").grid(row=1, column=5)
        self.filter_cost_from = ttk.Entry(toolbar, width=8)
        self.filter_cost_from.grid(row=1, column=6)
        self.filter_cost_to = ttk.Entry(toolbar, width=8)
        self.filter_cost_to.grid(row=1, column=7)

        ttk.Button(toolbar, text="Применить", command=self.refresh_orders).grid(row=0, column=8, rowspan=2, padx=5)
        ttk.Button(toolbar, text="Сбросить", command=self.reset_filters).grid(row=0, column=9, rowspan=2, padx=5)

        table_frame = ttk.LabelFrame(self.search_tab, text="Заказы")
        table_frame.pack(fill="both", expand=True, padx=5, pady=5)
        self.order_tree = self._tree(table_frame,
            ("number", "date", "client", "car", "mechanic", "total", "deadline", "status"),
            ("Номер", "Дата", "Клиент", "Автомобиль", "Мастер", "Стоимость", "Срок", "Статус"))
        self.order_tree.tag_configure("overdue", background="#ffb3b3")
        self.order_tree.bind("<<TreeviewSelect>>", lambda _e: self.select_order())

        actions = ttk.Frame(self.search_tab)
        actions.pack(fill="x", padx=5, pady=5)
        ttk.Label(actions, text="Новый статус:").pack(side="left")
        self.order_new_status = ttk.Combobox(actions, values=STATUSES, state="readonly", width=18)
        self.order_new_status.pack(side="left", padx=5)
        ttk.Button(actions, text="Изменить статус", command=self.change_order_status).pack(side="left")
        ttk.Button(actions, text="Просмотреть", command=self.view_order).pack(side="left", padx=5)
        ttk.Button(actions, text="Создать резервную копию", command=self.create_backup).pack(side="right")

    def reset_filters(self):
        self.search_text.delete(0, tk.END)
        self.filter_status.set("Все")
        self.filter_mechanic.set("Все")
        self.filter_brand.set("Все")
        self.filter_date_from.delete(0, tk.END)
        self.filter_date_to.delete(0, tk.END)
        self.filter_cost_from.delete(0, tk.END)
        self.filter_cost_to.delete(0, tk.END)
        self.refresh_orders()

    def is_overdue(self, order):
        if order["status"] in ("Выдан клиенту", "Отменён"):
            return False
        try:
            return parse_date(order["deadline"], "Срок") < date.today()
        except ValueError:
            return False

    def refresh_orders(self):
        for item in self.order_tree.get_children():
            self.order_tree.delete(item)
        text = self.search_text.get().strip().lower()
        status = self.filter_status.get()
        mechanic = self.filter_mechanic.get()
        brand = self.filter_brand.get()
        date_from = self.filter_date_from.get().strip()
        date_to = self.filter_date_to.get().strip()
        cost_from = self.filter_cost_from.get().strip()
        cost_to = self.filter_cost_to.get().strip()
        try:
            from_date = parse_date(date_from, "Дата от") if date_from else None
            to_date = parse_date(date_to, "Дата до") if date_to else None
            cost_min = parse_float(cost_from, "Стоимость от") if cost_from else None
            cost_max = parse_float(cost_to, "Стоимость до") if cost_to else None
        except ValueError as exc:
            messagebox.showerror("Фильтр", str(exc))
            return
        for order in self.store.orders:
            client = next((c for c in self.store.clients if c["id"] == order["client_id"]), None)
            car = next((c for c in self.store.cars if c["plate"] == order["car_plate"]), None)
            if not client or not car:
                continue
            searchable = " ".join([order["number"], client["full_name"], client["phone"],
                                   car["plate"], car["vin"]]).lower()
            if text and text not in searchable:
                continue
            if status != "Все" and order["status"] != status:
                continue
            if mechanic != "Все" and order["mechanic"] != mechanic:
                continue
            if brand != "Все" and car["brand"] != brand:
                continue
            order_date = parse_date(order["date"], "Дата")
            if from_date and order_date < from_date:
                continue
            if to_date and order_date > to_date:
                continue
            if cost_min is not None and float(order["total"]) < cost_min:
                continue
            if cost_max is not None and float(order["total"]) > cost_max:
                continue
            tags = ("overdue",) if self.is_overdue(order) else ()
            self.order_tree.insert("", "end", values=(
                order["number"], order["date"], client["full_name"], car["plate"],
                order["mechanic"], money(order["total"]), order["deadline"], order["status"]
            ), tags=tags)

    def select_order(self):
        selection = self.order_tree.selection()
        if selection:
            values = self.order_tree.item(selection[0], "values")
            self.selected_order_number = str(values[0])
            order = next((o for o in self.store.orders if o["number"] == self.selected_order_number), None)
            if order:
                self.order_new_status.set(order["status"])

    def change_order_status(self):
        if not self.selected_order_number:
            messagebox.showwarning("Выбор", "Выберите заказ.")
            return
        order = next((o for o in self.store.orders if o["number"] == self.selected_order_number), None)
        if not order:
            return
        if order["status"] == "Выдан клиенту":
            messagebox.showwarning("Запрет", "Нельзя изменять завершённый заказ.")
            return
        status = self.order_new_status.get()
        if not status:
            messagebox.showwarning("Статус", "Выберите новый статус.")
            return
        if status != order["status"]:
            order["status"] = status
            order["history"].append({"status": status,
                                     "datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
            self.store.save_orders()
            self.refresh_all()

    def view_order(self):
        if not self.selected_order_number:
            messagebox.showwarning("Выбор", "Выберите заказ.")
            return
        order = next((o for o in self.store.orders if o["number"] == self.selected_order_number), None)
        if not order:
            return
        client = next(c for c in self.store.clients if c["id"] == order["client_id"])
        car = next(c for c in self.store.cars if c["plate"] == order["car_plate"])
        window = tk.Toplevel(self)
        window.title(f"Заказ {order['number']}")
        window.geometry("750x650")
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)
        info = (
            f"Номер: {order['number']}\nКлиент: {client['full_name']} ({client['phone']})\n"
            f"Автомобиль: {car['brand']} {car['model']} — {car['plate']} (VIN: {car['vin']})\n"
            f"Причина: {order['reason']}\nМастер: {order['mechanic']}\n"
            f"Дата: {order['date']}  Срок: {order['deadline']}  Статус: {order['status']}\n"
            f"Скидка: {order['discount']}%  Итого: {money(order['total'])}"
        )
        ttk.Label(frame, text=info, justify="left").pack(anchor="w", pady=5)
        ttk.Label(frame, text="Услуги:", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        service_text = tk.Text(frame, height=6)
        service_text.pack(fill="x")
        for line in order["service_lines"]:
            service_text.insert("end", f"{line['name']} — {line['quantity']} × {money(line['price'])} = {money(line['cost'])}\n")
        service_text.configure(state="disabled")
        ttk.Label(frame, text="Запчасти:", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(5, 0))
        part_text = tk.Text(frame, height=6)
        part_text.pack(fill="x")
        for line in order["part_lines"]:
            part_text.insert("end", f"{line['name']} ({line['article']}) — {line['quantity']} × {money(line['price'])} = {money(line['cost'])}\n")
        if not order["part_lines"]:
            part_text.insert("end", "Запчасти не использовались.\n")
        part_text.configure(state="disabled")
        ttk.Label(frame, text="История статусов:", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(5, 0))
        history_text = tk.Text(frame, height=7)
        history_text.pack(fill="both", expand=True)
        for item in order["history"]:
            history_text.insert("end", f"{item['datetime']} — {item['status']}\n")
        history_text.configure(state="disabled")

    def create_backup(self):
        try:
            destination = self.store.backup()
            messagebox.showinfo("Резервная копия", f"Копия сохранена:\n{destination}")
        except (OSError, shutil.Error) as exc:
            messagebox.showerror("Ошибка", f"Не удалось создать копию: {exc}")

    def _build_stats(self):
        summary = ttk.LabelFrame(self.stats_tab, text="Общая статистика")
        summary.pack(fill="x", padx=5, pady=5)
        self.stats_all = ttk.Label(summary, text="Все заказы: 0")
        self.stats_all.pack(side="left", padx=15, pady=10)
        self.stats_active = ttk.Label(summary, text="Активные: 0")
        self.stats_active.pack(side="left", padx=15)
        self.stats_finished = ttk.Label(summary, text="Завершённые: 0")
        self.stats_finished.pack(side="left", padx=15)
        self.stats_cancelled = ttk.Label(summary, text="Отменённые: 0")
        self.stats_cancelled.pack(side="left", padx=15)
        self.stats_total = ttk.Label(summary, text="Общая стоимость: 0.00")
        self.stats_total.pack(side="left", padx=15)
        self.stats_average = ttk.Label(summary, text="Средняя стоимость: 0.00")
        self.stats_average.pack(side="left", padx=15)

        report = ttk.LabelFrame(self.stats_tab, text="Отчёт мастеров")
        report.pack(fill="both", expand=True, padx=5, pady=5)
        self.mechanics_tree = self._tree(report,
            ("mechanic", "count", "cost", "duration"),
            ("Мастер", "Число заказов", "Стоимость работ", "Средняя длительность, дни"))

        for column in ("number", "date", "mechanic", "total", "deadline", "status"):
            self.order_tree.heading(column, command=lambda c=column: self.sort_order_tree(c))

    def sort_order_tree(self, column):
        items = [(self.order_tree.set(item, column), item)
                 for item in self.order_tree.get_children()]
        descending = getattr(self, "_sort_descending", {}).get(column, False)
        if column in ("number", "date", "deadline", "status"):
            key = lambda pair: pair[0]
        elif column == "total":
            key = lambda pair: float(pair[0])
        else:
            key = lambda pair: pair[0]
        items.sort(key=key, reverse=descending)
        for index, (_value, item) in enumerate(items):
            self.order_tree.move(item, "", index)
        state = getattr(self, "_sort_descending", {})
        state[column] = not descending
        self._sort_descending = state

    def refresh_all(self):
        names = [c["full_name"] for c in self.store.clients]
        self.order_client["values"] = names
        self.car_owner["values"] = names

        for item in self.client_tree.get_children():
            self.client_tree.delete(item)
        for client in self.store.clients:
            car_count = sum(1 for car in self.store.cars if car["owner_id"] == client["id"])
            self.client_tree.insert("", "end", values=(client["id"], client["full_name"],
                                                       client["phone"], client["email"], car_count))

        for item in self.car_tree.get_children():
            self.car_tree.delete(item)
        for car in self.store.cars:
            owner = next((c["full_name"] for c in self.store.clients if c["id"] == car["owner_id"]), "")
            self.car_tree.insert("", "end", values=(car["plate"], car["brand"], car["model"],
                                                     car["year"], car["mileage"], owner))
        self.refresh_orders()
        self.refresh_stats()
        if hasattr(self, "order_number"):
            if not self.selected_order_number:
                self.order_number.configure(state="normal")
                self.order_number.delete(0, tk.END)
                self.order_number.insert(0, self.next_order_number())
                self.order_number.configure(state="readonly")

    def refresh_stats(self):
        orders = self.store.orders
        active = [o for o in orders if o["status"] not in ("Выдан клиенту", "Отменён")]
        finished = [o for o in orders if o["status"] == "Выдан клиенту"]
        cancelled = [o for o in orders if o["status"] == "Отменён"]
        total = sum(float(o["total"]) for o in orders)
        average = total / len(orders) if orders else 0
        self.stats_all.configure(text=f"Все заказы: {len(orders)}")
        self.stats_active.configure(text=f"Активные: {len(active)}")
        self.stats_finished.configure(text=f"Завершённые: {len(finished)}")
        self.stats_cancelled.configure(text=f"Отменённые: {len(cancelled)}")
        self.stats_total.configure(text=f"Общая стоимость: {money(total)}")
        self.stats_average.configure(text=f"Средняя стоимость: {money(average)}")

        for item in self.mechanics_tree.get_children():
            self.mechanics_tree.delete(item)
        mechanics = sorted(set(o["mechanic"] for o in orders))
        for mechanic in mechanics:
            mechanic_orders = [o for o in orders if o["mechanic"] == mechanic]
            cost = sum(float(o["total"]) for o in mechanic_orders)
            durations = []
            for order in mechanic_orders:
                try:
                    start = parse_date(order["date"])
                    end = parse_date(order["deadline"])
                    durations.append(max(0, (end - start).days))
                except ValueError:
                    continue
            average_duration = sum(durations) / len(durations) if durations else 0
            self.mechanics_tree.insert("", "end", values=(mechanic, len(mechanic_orders),
                                                          money(cost), f"{average_duration:.1f}"))


if __name__ == "__main__":
    app = AutoServiceApp()
    app.mainloop()
