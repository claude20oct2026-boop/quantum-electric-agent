#!/usr/bin/env python3
"""
Generate data/store.sqlite: a synthetic database for a fictional Israeli electronics store.

Everything in it is made up: names, emails, phone numbers, addresses, products and orders.
Emails use the reserved example.com / example.net / example.org domains, so none of them
can reach a real inbox.

Dates are generated relative to "today", so recent orders are still in progress during a
demo. Regenerate shortly before class (or pass --today) to keep it that way. The script
also rewrites data/README.md, which documents the schema and lists the demo records with
their current IDs.

Usage:
    python data/generate_store_db.py
    python data/generate_store_db.py --today 2027-02-01 --customers 8000 --seed 7
"""

import argparse
import datetime as dt
import random
import re
import sqlite3
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
DATA_START = dt.datetime(2024, 1, 1)
TS = "%Y-%m-%d %H:%M:%S"

# --------------------------------------------------------------------------- reference data

FEMALE_FIRST = [
    "Noa", "Maya", "Tamar", "Shira", "Yael", "Michal", "Adi", "Roni", "Talia", "Hila", "Dana",
    "Efrat", "Keren", "Inbar", "Yarden", "Neta", "Moran", "Sivan", "Orly", "Galit", "Merav",
    "Ayelet", "Liat", "Shani", "Hadar", "Ella", "Romi", "Agam", "Avigail", "Tehila", "Rivka",
    "Esther", "Hannah", "Sara", "Rachel", "Anna", "Elena", "Olga", "Natalie", "Rania", "Lina",
    "Nour", "Maria", "Sophie", "Dina", "Rotem", "Yifat", "Limor", "Osnat", "Gili",
]
MALE_FIRST = [
    "David", "Yossi", "Daniel", "Omer", "Avi", "Moshe", "Eitan", "Ariel", "Yonatan", "Noam",
    "Amit", "Guy", "Ido", "Tomer", "Ron", "Alon", "Erez", "Gilad", "Asaf", "Nadav", "Oren",
    "Shai", "Uri", "Yuval", "Matan", "Itamar", "Roee", "Elad", "Barak", "Ohad", "Dmitri",
    "Sergei", "Alex", "Michael", "Ahmad", "Omar", "Yousef", "Karim", "Samir", "Tal", "Eli",
    "Shlomo", "Yaakov", "Binyamin", "Netanel", "Amir", "Ilan", "Kobi", "Dor", "Lior",
]
LAST_NAMES = [
    "Cohen", "Levi", "Mizrahi", "Peretz", "Biton", "Dahan", "Avraham", "Friedman", "Malka",
    "Azoulay", "Katz", "Yosef", "David", "Amar", "Ohayon", "Hadad", "Gabay", "Ben-David",
    "Shapiro", "Klein", "Goldberg", "Rosen", "Weiss", "Kaplan", "Ashkenazi", "Sasson",
    "Ben-Haim", "Elbaz", "Vaknin", "Shalom", "Halevi", "Mor", "Golan", "Barak", "Segal",
    "Navon", "Sharabi", "Kogan", "Volkov", "Ivanov", "Smirnov", "Petrov", "Khalil", "Haddad",
    "Nasser", "Mansour", "Saleh", "Bishara", "Abu-Ras", "Tesfaye", "Mekonen", "Levin",
    "Feldman", "Stern", "Adler", "Carmi", "Dayan", "Eliyahu", "Zilberman", "Ben-Ami",
]
# (city, population weight, postal-code prefix, nearest pickup branch)
CITIES = [
    ("Tel Aviv-Yafo", 12, "6", "Tel Aviv branch"), ("Jerusalem", 11, "9", "Jerusalem branch"),
    ("Haifa", 7, "3", "Haifa branch"), ("Rishon LeZion", 6, "75", "Tel Aviv branch"),
    ("Petah Tikva", 6, "49", "Tel Aviv branch"), ("Ashdod", 5, "77", "Tel Aviv branch"),
    ("Netanya", 5, "42", "Tel Aviv branch"), ("Beersheba", 5, "84", "Beersheba branch"),
    ("Holon", 4, "58", "Tel Aviv branch"), ("Bnei Brak", 4, "51", "Tel Aviv branch"),
    ("Ramat Gan", 4, "52", "Tel Aviv branch"), ("Rehovot", 3, "76", "Tel Aviv branch"),
    ("Ashkelon", 3, "78", "Beersheba branch"), ("Bat Yam", 3, "59", "Tel Aviv branch"),
    ("Herzliya", 3, "46", "Tel Aviv branch"), ("Kfar Saba", 3, "44", "Tel Aviv branch"),
    ("Modi'in", 2, "71", "Jerusalem branch"), ("Hadera", 2, "38", "Haifa branch"),
    ("Nazareth", 2, "16", "Haifa branch"), ("Ra'anana", 2, "43", "Tel Aviv branch"),
    ("Eilat", 1, "88", "Beersheba branch"), ("Tiberias", 1, "14", "Haifa branch"),
    ("Karmiel", 1, "21", "Haifa branch"), ("Afula", 1, "18", "Haifa branch"),
]
STREETS = [
    "Herzl St", "Rothschild Blvd", "Ben Yehuda St", "Jabotinsky St", "Weizmann St", "HaNasi St",
    "Allenby St", "Dizengoff St", "Bialik St", "Ahad Ha'am St", "Sokolov St", "King George St",
    "HaPalmach St", "Golda Meir Blvd", "Yitzhak Rabin Blvd", "HaRav Kook St", "Arlozorov St",
    "Ibn Gabirol St", "Einstein St", "HaShalom Rd", "Moriah Blvd", "HaAtzmaut St",
    "Ben Gurion Blvd", "Kaplan St", "Begin Rd", "HaGefen St", "HaZayit St", "HaRimon St",
    "HaErez St", "HaTamar St", "HaShaked St", "Hertzog St",
]
EMAIL_DOMAINS = ("example.com", "example.net", "example.org")
MOBILE_PREFIXES = ("50", "52", "53", "54", "55", "58")
HOUR_WEIGHTS = [1, .5, .3, .2, .2, .3, .8, 1.5, 2.5, 3.5, 4, 4.5, 5, 5, 4.5, 4, 4, 4.5, 5, 6, 6.5, 6, 4, 2]

# Fictional brands only. (category, warranty months, popularity, product lines)
# A product line is (name, base price in ILS, variants); a variant is "label" (same price)
# or ("label", price multiplier).
CATALOG = [
    ("Smartphones", 12, 1.2, [
        ("Pixelon P8", 2899, [("128GB", 1.0), ("256GB", 1.14), ("512GB", 1.35)]),
        ("Pixelon P8 Pro", 3999, [("256GB", 1.0), ("512GB", 1.17)]),
        ("Nordway Aero 5", 1799, [("128GB", 1.0), ("256GB", 1.17)]),
        ("Kestrel K12 Lite", 899, [("64GB", 1.0), ("128GB", 1.12)]),
        ("Zentra Fold X", 6499, []),
    ]),
    ("Laptops", 24, 0.7, [
        ("Corvex AirBook 14", 3499, [("8GB RAM / 256GB SSD", 1.0), ("16GB RAM / 512GB SSD", 1.29)]),
        ("Corvex ProBook 16", 6999, [("16GB RAM / 1TB SSD", 1.0), ("32GB RAM / 1TB SSD", 1.2)]),
        ("Halden Workmate 15", 2599, [("8GB RAM / 512GB SSD", 1.0), ("16GB RAM / 512GB SSD", 1.15)]),
        ("Lumora Blade 17 Gaming Laptop", 7999, [("GX70 graphics", 1.0), ("GX80 graphics", 1.25)]),
        ("Nordway Chromebook 11", 999, []),
    ]),
    ("Tablets", 12, 0.8, [
        ("Pixelon Tab 11", 1499, [("64GB", 1.0), ("128GB", 1.13), ("256GB", 1.33)]),
        ("Lumora Slate Pro 13", 3299, [("256GB", 1.0), ("512GB", 1.21)]),
        ("Kestrel Kids Tablet 8", 449, ["Blue", "Pink"]),
    ]),
    ("TVs", 24, 0.6, [
        ('Voltix 32" HD Smart TV', 799, []),
        ('Brightwave 43" 4K Smart TV', 1599, []),
        ('Brightwave 55" 4K Smart TV', 2299, []),
        ('Brightwave 65" 4K Smart TV', 3299, []),
        ('Lumora 65" OLED TV', 6499, []),
        ('Lumora 77" OLED TV', 9999, []),
    ]),
    ("Audio", 12, 2.0, [
        ("Auralis Studio ANC Headphones", 1199, ["Black", "Silver"]),
        ("Auralis Pods Pro Earbuds", 899, ["Black", "White"]),
        ("Auralis Pods Lite Earbuds", 299, ["Black", "White", "Blue"]),
        ("Voltix BoomBox Portable Speaker", 399, ["Black", "Red"]),
        ("Voltix Soundbar 2.1", 999, []),
        ("Auralis Cinema Soundbar 5.1", 2499, []),
        ("Nordway Smart Speaker Mini", 199, ["Charcoal", "Chalk"]),
    ]),
    ("Wearables", 12, 1.0, [
        ("Kestrel Fit Band 4", 199, ["Black", "Pink"]),
        ("Pixelon Watch 3", 1199, [("41mm", 1.0), ("45mm", 1.08)]),
        ("Zentra Active Watch", 899, ["Black", "Green"]),
    ]),
    ("Cameras", 12, 0.6, [
        ("Halden Z50 Mirrorless Camera Kit", 4299, []),
        ("Halden Action Cam 4K", 1099, []),
        ("Halden Instant Camera Mini", 349, ["Blue", "Pink"]),
        ("Voltix Home Security Camera", 249, ["Indoor", "Outdoor"]),
    ]),
    ("Gaming", 12, 1.0, [
        ("Lumora GameStation 5 Console", 2199, [("Standard Edition", 1.0), ("Digital Edition", 0.86)]),
        ("Lumora Wireless Controller", 279, ["Black", "White", "Red"]),
        ("Corvex Gaming Headset", 449, []),
        ("Corvex Mechanical Keyboard RGB", 499, []),
        ("Corvex Gaming Mouse Pro", 249, []),
    ]),
    ("Computer Accessories", 12, 2.0, [
        ('Brightwave 27" QHD Monitor', 1199, []),
        ('Brightwave 32" 4K Monitor', 1999, []),
        ("Halden Wireless Keyboard & Mouse Set", 199, []),
        ("Halden Ergonomic Mouse", 149, []),
        ("Halden 1080p Webcam", 229, []),
        ("Halden Laser Printer", 649, []),
        ("Nordway Wi-Fi 6 Router", 399, []),
        ("Nordway Wi-Fi 6 Mesh System", 899, [("2-pack", 1.0), ("3-pack", 1.33)]),
        ("Kestrel Portable SSD", 449, [("1TB", 1.0), ("2TB", 1.56)]),
        ("Kestrel USB Flash Drive", 49, [("64GB", 1.0), ("128GB", 1.6)]),
        ("Corvex USB-C Docking Station", 599, []),
    ]),
    ("Phone & Tablet Accessories", 12, 3.0, [
        ("Voltix 20W USB-C Charger", 69, []),
        ("Voltix 65W USB-C GaN Charger", 149, []),
        ("Voltix 10,000mAh Power Bank", 129, []),
        ("Voltix 20,000mAh Power Bank", 199, []),
        ("Voltix USB-C to USB-C Cable 2m", 39, []),
        ("Voltix USB-A to USB-C Cable 1m", 29, []),
        ("Voltix Wireless Charging Pad", 149, []),
        ("Voltix Car Mount Charger", 179, []),
        ("Pixelon P8 Protective Case", 99, ["Clear", "Black", "Blue"]),
        ("Pixelon P8 Screen Protector 2-pack", 59, []),
        ("Pixelon Tab 11 Keyboard Cover", 399, []),
    ]),
    ("Smart Home", 24, 1.5, [
        ("Nordway Smart Plug", 79, [("1-pack", 1.0), ("4-pack", 3.4)]),
        ("Nordway Smart Bulb E27", 59, [("1-pack", 1.0), ("3-pack", 2.5)]),
        ("Nordway Video Doorbell", 499, []),
        ("Nordway Smart Thermostat", 699, []),
        ("Zentra Robot Vacuum S7", 1499, []),
        ("Zentra Robot Vacuum S9 with Mop", 2799, []),
    ]),
]
CATEGORY_CODES = {
    "Smartphones": "PHN", "Laptops": "LAP", "Tablets": "TAB", "TVs": "TV", "Audio": "AUD",
    "Wearables": "WEA", "Cameras": "CAM", "Gaming": "GAM", "Computer Accessories": "CMP",
    "Phone & Tablet Accessories": "ACC", "Smart Home": "SMH",
}
# Products used by the demo records: always on sale, never discontinued.
DEMO_PRODUCTS = {
    "Pixelon P8 - 256GB", "Pixelon P8 Protective Case - Clear", "Voltix 20W USB-C Charger",
    "Auralis Studio ANC Headphones - Black", "Voltix 65W USB-C GaN Charger",
    'Brightwave 55" 4K Smart TV', "Lumora GameStation 5 Console - Standard Edition",
    "Lumora Wireless Controller - Black", "Zentra Robot Vacuum S7", "Halden Ergonomic Mouse",
    "Corvex AirBook 14 - 16GB RAM / 512GB SSD", 'Brightwave 27" QHD Monitor',
    "Halden Z50 Mirrorless Camera Kit", "Kestrel Fit Band 4 - Black",
    "Auralis Pods Lite Earbuds - White", "Voltix 10,000mAh Power Bank",
    "Auralis Cinema Soundbar 5.1", "Kestrel Portable SSD - 2TB",
    "Nordway Wi-Fi 6 Mesh System - 3-pack", 'Lumora 65" OLED TV', "Lumora Wireless Controller - Red",
    "Pixelon Watch 3 - 41mm", "Pixelon Watch 3 - 45mm", "Halden Laser Printer",
    "Voltix BoomBox Portable Speaker - Black", "Corvex USB-C Docking Station", "Zentra Robot Vacuum S9 with Mop",
}

SCHEMA = """
CREATE TABLE customers (
    customer_id     INTEGER PRIMARY KEY,
    first_name      TEXT NOT NULL,
    last_name       TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    phone           TEXT,
    street_address  TEXT NOT NULL,
    city            TEXT NOT NULL,
    postal_code     TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

CREATE TABLE products (
    product_id      INTEGER PRIMARY KEY,
    sku             TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    brand           TEXT NOT NULL,
    category        TEXT NOT NULL,
    unit_price      REAL NOT NULL CHECK (unit_price > 0),
    warranty_months INTEGER NOT NULL,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE orders (
    order_id             INTEGER PRIMARY KEY,
    customer_id          INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date           TEXT NOT NULL,
    status               TEXT NOT NULL CHECK (status IN ('pending_payment', 'processing', 'shipped',
                             'ready_for_pickup', 'delivered', 'cancelled', 'returned')),
    payment_method       TEXT NOT NULL CHECK (payment_method IN ('credit_card', 'paypal', 'bit', 'bank_transfer')),
    payment_status       TEXT NOT NULL CHECK (payment_status IN ('pending', 'paid', 'refunded', 'partially_refunded')),
    shipping_method      TEXT NOT NULL CHECK (shipping_method IN ('standard', 'express', 'store_pickup')),
    shipping_street      TEXT,
    shipping_city        TEXT,
    shipping_postal_code TEXT,
    pickup_branch        TEXT,
    carrier              TEXT,
    tracking_number      TEXT UNIQUE,
    estimated_delivery   TEXT,
    shipped_at           TEXT,
    delivered_at         TEXT,
    cancelled_at         TEXT,
    subtotal             REAL NOT NULL,
    discount_code        TEXT,
    discount_amount      REAL NOT NULL DEFAULT 0,
    shipping_cost        REAL NOT NULL DEFAULT 0,
    total                REAL NOT NULL,
    refunded_amount      REAL NOT NULL DEFAULT 0,
    refunded_at          TEXT
);

CREATE TABLE order_items (
    order_item_id     INTEGER PRIMARY KEY,
    order_id          INTEGER NOT NULL REFERENCES orders(order_id),
    product_id        INTEGER NOT NULL REFERENCES products(product_id),
    quantity          INTEGER NOT NULL CHECK (quantity > 0),
    unit_price        REAL NOT NULL,
    line_total        REAL NOT NULL,
    returned_quantity INTEGER NOT NULL DEFAULT 0 CHECK (returned_quantity BETWEEN 0 AND quantity)
);

CREATE INDEX idx_customers_phone     ON customers(phone);
CREATE INDEX idx_customers_name      ON customers(last_name, first_name);
CREATE INDEX idx_orders_customer     ON orders(customer_id, order_date);
CREATE INDEX idx_orders_date         ON orders(order_date);
CREATE INDEX idx_order_items_order   ON order_items(order_id);
CREATE INDEX idx_order_items_product ON order_items(product_id);
"""

# --------------------------------------------------------------------------- helpers


def slug(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def nice_price(shekels):
    """Round to a shop-style price ending in .90 and return it in agorot (1/100 ILS)."""
    whole = int(round(shekels / 10.0)) * 10 - 1 if shekels >= 10 else max(int(shekels), 1)
    return whole * 100 + 90


def money(agorot):
    return round(agorot / 100.0, 2)


def fmt(value):
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.strftime(TS)
    return value.isoformat()


def is_business_day(day):
    return day.weekday() not in (4, 5)  # Israel: Sunday-Thursday (Fri=4, Sat=5)


def add_business_days(day, n):
    while n > 0:
        day += dt.timedelta(days=1)
        if is_business_day(day):
            n -= 1
    return day


def at_time(rng, day, hour_from, hour_to):
    return dt.datetime.combine(day, dt.time(rng.randrange(hour_from, hour_to), rng.randrange(60), rng.randrange(60)))


def season_weight(t):
    if t.month == 11 and t.day >= 22:
        return 2.5  # Black Friday week
    if t.month == 12 and t.day <= 24:
        return 1.4
    return 1.0


def discount_for(code, subtotal):
    if code == "WELCOME10":
        return round(subtotal * 0.10)
    if code == "BLACKFRIDAY15":
        return round(subtotal * 0.15)
    if code == "VIP100":
        return 10000
    return 0


def shipping_fee(method, amount_after_discount):
    if method == "express":
        return 5990
    if method == "standard":
        return 0 if amount_after_discount >= 49900 else 2990
    return 0


def local_phone(e164):
    if not e164:
        return "(none)"
    digits = "0" + e164[4:]
    return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"


def timeline(status, shipped=None, delivered=None, cancelled=None, est=None, ret=None, refund=None):
    return dict(status=status, shipped_at=shipped, delivered_at=delivered, cancelled_at=cancelled,
                est=est, ret=ret, refund_at=refund)


# --------------------------------------------------------------------------- generator


class Store:
    def __init__(self, rng, now):
        self.rng = rng
        self.now = now
        self.products = self._build_products()
        self.by_name = {p["name"]: p for p in self.products}
        self.customers = []
        self.orders = []
        self.used_emails = set()
        self.used_phones = set()
        self.used_tracking = set()

    # ---- catalog

    def _build_products(self):
        rng, products = self.rng, []
        for category, warranty, popularity, lines in CATALOG:
            n = 0
            for line, base, variants in lines:
                specs = [(v, 1.0) if isinstance(v, str) else v for v in variants] or [(None, 1.0)]
                for label, mult in specs:
                    n += 1
                    products.append({
                        "sku": f"{CATEGORY_CODES[category]}-{n:03d}",
                        "name": f"{line} - {label}" if label else line,
                        "brand": line.split()[0],
                        "category": category,
                        "price": nice_price(base * mult),
                        "warranty": warranty,
                        "weight": popularity * rng.uniform(0.5, 1.5),
                        "from": DATA_START,
                        "to": None,
                    })
        span = (self.now - DATA_START).days
        for i, p in enumerate(products, 1):
            p["id"] = i
            if p["name"] in DEMO_PRODUCTS:
                continue
            r = rng.random()
            if r < 0.08:  # discontinued at some point
                p["to"] = DATA_START + dt.timedelta(days=rng.randint(150, max(151, span - 120)))
            elif r < 0.22:  # launched after the store opened
                p["from"] = DATA_START + dt.timedelta(days=rng.randint(60, max(61, span - 60)))
        return products

    # ---- people

    def new_phone(self):
        while True:
            phone = "+972" + self.rng.choice(MOBILE_PREFIXES) + f"{self.rng.randrange(10 ** 7):07d}"
            if phone not in self.used_phones:
                self.used_phones.add(phone)
                return phone

    def new_email(self, first, last):
        rng, f, l = self.rng, slug(first), slug(last)
        for _ in range(200):
            local = rng.choice([
                f"{f}.{l}", f"{f}{l}", f"{f[0]}{l}", f"{f}.{l}{rng.randint(1, 99)}",
                f"{f}{rng.randint(70, 99)}", f"{l}.{f}", f"{f}_{l}{rng.randint(1, 9)}",
                f"{f[0]}.{l}{rng.randint(10, 999)}",
            ])
            email = f"{local}@{rng.choices(EMAIL_DOMAINS, (5, 3, 2))[0]}"
            if email not in self.used_emails:
                self.used_emails.add(email)
                return email
        raise RuntimeError(f"Could not find a free email for {first} {last}")

    def random_address(self, city=None):
        rng = self.rng
        if city:
            entry = next(c for c in CITIES if c[0] == city)
        else:
            entry = rng.choices(CITIES, [c[1] for c in CITIES])[0]
        name, _, prefix, branch = entry
        street = f"{rng.randint(1, 120)} {rng.choice(STREETS)}"
        if rng.random() < 0.6:
            street += f", Apt {rng.randint(1, 40)}"
        postal = prefix + "".join(str(rng.randrange(10)) for _ in range(7 - len(prefix)))
        return {"street": street, "city": name, "postal": postal, "branch": branch}

    def add_customer(self, first, last, created, address, email=None, phone="new"):
        if email:
            self.used_emails.add(email)
        if phone and phone != "new":
            self.used_phones.add(phone)
        customer = {
            "first": first, "last": last, "created": created,
            "email": email or self.new_email(first, last),
            "phone": self.new_phone() if phone == "new" else phone,
            "address": address, "orders": [],
        }
        self.customers.append(customer)
        return customer

    def random_customer(self, reserved_names):
        rng = self.rng
        while True:
            first = rng.choice(FEMALE_FIRST if rng.random() < 0.5 else MALE_FIRST)
            last = rng.choice(LAST_NAMES)
            if (first, last) not in reserved_names:
                break
        span = self.now - dt.timedelta(days=1) - DATA_START
        created = DATA_START + span * (rng.random() ** 0.75)  # the store grows over time
        phone = None if rng.random() < 0.04 else "new"
        return self.add_customer(first, last, created, self.random_address(), phone=phone)

    def household_member(self, primary, reserved_names):
        """Someone sharing an address (and often a phone) with an existing customer."""
        rng = self.rng
        while True:
            first = rng.choice(FEMALE_FIRST + MALE_FIRST)
            if first != primary["first"] and (first, primary["last"]) not in reserved_names:
                break
        created = primary["created"] + (self.now - dt.timedelta(days=1) - primary["created"]) * rng.random()
        phone = primary["phone"] if primary["phone"] and rng.random() < 0.6 else "new"
        return self.add_customer(first, primary["last"], created, dict(primary["address"]), phone=phone)

    # ---- orders

    def new_tracking(self, method):
        rng = self.rng
        while True:
            if method == "express":
                carrier, number = "JetCourier", f"JC{rng.randrange(10 ** 10):010d}"
            else:
                carrier, number = "SwiftShip", f"SS{rng.randrange(10 ** 9):09d}IL"
            if number not in self.used_tracking:
                self.used_tracking.add(number)
                return carrier, number

    def lines(self, *specs):
        """Order lines at today's list price, e.g. lines(("Pixelon P8 - 256GB", 1))."""
        return [{"product": self.by_name[name], "qty": qty, "unit": self.by_name[name]["price"]} for name, qty in specs]

    def random_lines(self, placed):
        rng = self.rng
        available = [p for p in self.products if p["from"] <= placed and (p["to"] is None or placed < p["to"])]
        weights = [p["weight"] for p in available]
        wanted = rng.choices((1, 2, 3, 4, 5, 6), (55, 25, 12, 5, 2, 1))[0]
        chosen, seen = [], set()
        for _ in range(wanted * 5):
            p = rng.choices(available, weights)[0]
            if p["id"] not in seen:
                seen.add(p["id"])
                chosen.append(p)
            if len(chosen) == wanted:
                break
        years_ago = (self.now - placed).days / 365.0
        result = []
        for p in chosen:
            if p["price"] < 20000:
                qty = rng.choices((1, 2, 3), (75, 18, 7))[0]
            else:
                qty = rng.choices((1, 2), (96, 4))[0]
            factor = 1 + 0.05 * years_ago  # electronics get cheaper over time
            if rng.random() < 0.12:
                factor *= rng.uniform(0.8, 0.95)  # was on sale
            unit = p["price"] if abs(factor - 1) < 0.01 else nice_price(p["price"] / 100.0 * factor)
            result.append({"product": p, "qty": qty, "unit": unit})
        return result

    def plan_timeline(self, placed, method, payment, n_lines):
        rng, now = self.rng, self.now
        start = placed
        if payment == "bank_transfer":  # ships only once the transfer arrives
            start = at_time(rng, add_business_days(placed.date(), 1), 9, 16)

        if method == "store_pickup":
            ready = at_time(rng, add_business_days(start.date(), 1), 10, 17)
            day = ready.date() + dt.timedelta(days=rng.randint(0, 6))
            if day.weekday() == 5:
                day += dt.timedelta(days=1)
            done = max(at_time(rng, day, 10, 20), ready + dt.timedelta(hours=2))
            ship, est = ready, ready.date()
        else:
            if method == "express" and is_business_day(start.date()) and start.hour < 12:
                ship = max(start + dt.timedelta(hours=1), at_time(rng, start.date(), 13, 18))
            else:
                ship = at_time(rng, add_business_days(start.date(), 1), 10, 18)
            transit = 1 if method == "express" else rng.choice((2, 3, 3, 4))
            if method == "standard" and rng.random() < 0.015:
                transit += rng.randint(4, 10)  # stuck with the courier
            done = at_time(rng, add_business_days(ship.date(), transit), 9, 19)
            est = add_business_days(start.date(), 2 if method == "express" else 5)

        if payment != "bank_transfer" and rng.random() < 0.04:
            cancelled = placed + dt.timedelta(hours=rng.uniform(0.3, 18))
            if cancelled < ship and cancelled < now:
                refund = min(cancelled + dt.timedelta(hours=rng.uniform(1, 30)), now - dt.timedelta(minutes=1))
                return timeline("cancelled", cancelled=cancelled, refund=refund)

        if now < start:
            return timeline("pending_payment", est=est)
        if now < ship:
            return timeline("processing", est=est)
        if now < done:
            return timeline("ready_for_pickup" if method == "store_pickup" else "shipped", shipped=ship, est=est)

        t = timeline("delivered", shipped=ship, delivered=done, est=est)
        returned = done + dt.timedelta(days=rng.uniform(1, 13))  # returns happen within 14 days
        if returned < now:
            r = rng.random()
            if r < 0.03:
                t.update(status="returned", ret="full", refund_at=returned)
            elif r < 0.05 and n_lines > 1:
                t.update(ret=("partial", rng.randrange(n_lines)), refund_at=returned)
        return t

    def add_order(self, customer, placed, lines, method, payment, code, t, ship_to=None, branch=None, order_id=None):
        subtotal = sum(l["qty"] * l["unit"] for l in lines)
        discount = discount_for(code, subtotal)
        shipping = shipping_fee(method, subtotal - discount)
        total = subtotal - discount + shipping
        refunded, pay_status = 0, "paid"
        returned = [0] * len(lines)
        if t["status"] == "pending_payment":
            pay_status = "pending"
        elif t["status"] == "cancelled":
            refunded, pay_status = total, "refunded"
        elif t["ret"] == "full":
            returned = [l["qty"] for l in lines]
            refunded, pay_status = subtotal - discount, "refunded"  # shipping fee is not refunded
        elif t["ret"]:
            i = t["ret"][1]
            returned[i] = lines[i]["qty"]
            line_total = lines[i]["qty"] * lines[i]["unit"]
            refunded, pay_status = round(line_total * (subtotal - discount) / subtotal), "partially_refunded"

        carrier = tracking = None
        if t["shipped_at"] and method != "store_pickup":
            carrier, tracking = self.new_tracking(method)
        if method == "store_pickup":
            address, branch = {"street": None, "city": None, "postal": None}, branch or customer["address"]["branch"]
        else:
            address, branch = ship_to or customer["address"], None

        order = {
            "fixed_id": order_id, "customer": customer, "placed": placed, "lines": lines, "returned": returned,
            "status": t["status"], "payment": payment, "pay_status": pay_status, "method": method,
            "address": address, "branch": branch, "carrier": carrier, "tracking": tracking,
            "est": t["est"], "shipped_at": t["shipped_at"], "delivered_at": t["delivered_at"],
            "cancelled_at": t["cancelled_at"], "subtotal": subtotal, "code": code if discount else None,
            "discount": discount, "shipping": shipping, "total": total, "refunded": refunded,
            "refund_at": t["refund_at"] if refunded else None,
        }
        self.orders.append(order)
        customer["orders"].append(order)
        return order

    def random_order_time(self, lo, hi):
        rng, span = self.rng, (hi - lo).total_seconds()
        while True:
            t = lo + dt.timedelta(seconds=rng.random() * span)
            if rng.random() * 2.5 > season_weight(t):
                continue
            t = t.replace(hour=rng.choices(range(24), HOUR_WEIGHTS)[0], minute=rng.randrange(60), second=rng.randrange(60))
            if lo <= t <= hi:
                return t

    def random_orders_for(self, customer, count):
        rng, now = self.rng, self.now
        created = customer["created"]
        times = []
        for i in range(count):
            if i == 0 and rng.random() < 0.65:  # many people order right after signing up
                times.append(created + dt.timedelta(minutes=rng.uniform(3, 90)))
            else:
                times.append(self.random_order_time(created, now - dt.timedelta(minutes=5)))
        times.sort()
        for idx, placed in enumerate(times):
            lines = self.random_lines(placed)
            method = rng.choices(("standard", "express", "store_pickup"), (70, 18, 12))[0]
            payment = rng.choices(("credit_card", "bit", "paypal", "bank_transfer"), (68, 16, 12, 4))[0]
            subtotal = sum(l["qty"] * l["unit"] for l in lines)
            code = None
            if idx == 0 and rng.random() < 0.15:
                code = "WELCOME10"
            elif placed.month == 11 and placed.day >= 22 and rng.random() < 0.4:
                code = "BLACKFRIDAY15"
            elif idx >= 4 and subtotal >= 100000 and rng.random() < 0.15:
                code = "VIP100"
            t = self.plan_timeline(placed, method, payment, len(lines))
            ship_to = None if rng.random() < 0.9 else self.random_address()  # gift / work address
            self.add_order(customer, placed, lines, method, payment, code, t, ship_to)


def order_count(rng, tenure_days):
    r = rng.random()
    if r < 0.10:
        n = 0
    elif r < 0.40:
        n = 1
    elif r < 0.70:
        n = rng.randint(2, 3)
    elif r < 0.92:
        n = rng.randint(4, 8)
    else:
        n = rng.randint(9, 22)
    return max(1, round(n * min(1.0, tenure_days / 365.0))) if n else 0


# --------------------------------------------------------------------------- demo records


def build_demo_records(store, instructor_email=None):
    """Fixed customers and orders for demos and tests, with dates relative to today."""
    now = store.now
    L = store.lines

    def ago(days, hour=10, minute=0):
        return dt.datetime.combine(now.date() - dt.timedelta(days=days), dt.time(hour, minute))

    def est(placed, days):
        return add_business_days(placed.date(), days)

    def customer(first, last, email, phone, city, created_days_ago, address=None):
        created = max(ago(created_days_ago, 11, 20), DATA_START + dt.timedelta(hours=1))
        return store.add_customer(first, last, created, address or store.random_address(city), email=email, phone=phone)

    demos = []

    noa = customer("Noa", "Levi", "noa.levi@example.com", "+972501112233", "Tel Aviv-Yafo", 420)
    p = ago(210, 19, 42)
    store.add_order(noa, p, L(("Pixelon P8 Protective Case - Clear", 1), ("Voltix 20W USB-C Charger", 1)), "standard",
                    "credit_card", None, timeline("delivered", shipped=ago(209, 14, 5), delivered=ago(206, 12, 30), est=est(p, 5)))
    p = ago(2, 9, 40)
    o = store.add_order(noa, p, L(("Pixelon P8 - 256GB", 1)), "standard", "credit_card", None,
                        timeline("shipped", shipped=ago(1, 15, 10), est=est(p, 5)), order_id=304518)
    demos.append(("Order in transit", [noa], [o],
                  "Placed 2 days ago, shipped yesterday, tracking number available. Typical \"where is my order?\" email."))

    maya = customer("Maya", "Friedman", "maya.friedman@example.net", "+972547654321", "Ramat Gan", 300)
    p = ago(9, 20, 15)
    o = store.add_order(maya, p, L(("Auralis Studio ANC Headphones - Black", 1), ("Voltix 65W USB-C GaN Charger", 1)),
                        "standard", "paypal", None,
                        timeline("delivered", shipped=ago(8, 13, 30), delivered=ago(5, 11, 45), est=est(p, 5)),
                        order_id=304377)
    demos.append(("Return inside the window", [maya], [o],
                  "Delivered 5 days ago. A return or refund request falls inside a 14-day return window."))

    daniel = customer("Daniel", "Cohen", "daniel.cohen@example.org", "+972523334455", "Rishon LeZion", 500)
    p = ago(38, 21, 5)
    o = store.add_order(daniel, p, L(('Brightwave 55" 4K Smart TV', 1)), "express", "credit_card", None,
                        timeline("delivered", shipped=ago(37, 13, 0), delivered=ago(35, 10, 20), est=est(p, 2)),
                        order_id=301942)
    demos.append(("Return outside the window", [daniel], [o],
                  "Delivered 35 days ago. A refund request falls outside a 14-day return window."))

    home = store.random_address("Haifa")
    yossi = customer("Yossi", "Mizrahi", "yossi.mizrahi@example.com", "+972522223344", "Haifa", 600, address=home)
    rivka = customer("Rivka", "Mizrahi", "rivka.m@example.net", "+972522223344", "Haifa", 580, address=home)
    p = ago(60, 18, 30)
    o1 = store.add_order(yossi, p, L(("Lumora GameStation 5 Console - Standard Edition", 1), ("Lumora Wireless Controller - Black", 1)),
                         "standard", "credit_card", None,
                         timeline("delivered", shipped=ago(59, 12, 0), delivered=ago(56, 14, 10), est=est(p, 5)),
                         order_id=298760)
    p = ago(3, 8, 50)
    o2 = store.add_order(rivka, p, L(("Zentra Robot Vacuum S7", 1)), "standard", "bit", None,
                         timeline("shipped", shipped=ago(2, 16, 40), est=est(p, 5)), order_id=304455)
    demos.append(("Shared phone number", [yossi, rivka], [o1, o2],
                  "Two people in one household share a phone. A phone lookup returns both; ask which person, don't guess."))

    omer = customer("Omer", "Shapiro", "omer.shapiro@example.com", "+972585556677", "Herzliya", 200)
    store.add_order(omer, ago(150, 13, 15), L(("Halden Ergonomic Mouse", 1)), "store_pickup", "credit_card", None,
                    timeline("delivered", shipped=ago(149, 11, 0), delivered=ago(148, 17, 30), est=ago(149).date()),
                    branch="Tel Aviv branch")
    p = now - dt.timedelta(hours=3)
    o = store.add_order(omer, p, L(("Corvex AirBook 14 - 16GB RAM / 512GB SSD", 1)), "express", "credit_card", None,
                        timeline("processing", est=est(p, 2)), order_id=304602)
    demos.append(("Cancellation before shipping", [omer], [o],
                  "Placed 3 hours ago and not shipped yet, so a cancellation request can still be honoured."))

    tamar = customer("Tamar", "Azoulay", "tamar.azoulay@example.org", "+972536667788", "Ashdod", 350)
    p = ago(14, 10, 25)
    o = store.add_order(tamar, p, L(('Brightwave 27" QHD Monitor', 1)), "standard", "credit_card", None,
                        timeline("shipped", shipped=ago(13, 15, 0), est=est(p, 5)), order_id=303981)
    demos.append(("Late delivery", [tamar], [o],
                  "Shipped 13 days ago; the estimated delivery date passed about a week ago and it is still with the courier."))

    ahmad = customer("Ahmad", "Khalil", "ahmad.khalil@example.com", None, "Nazareth", 250)
    o = store.add_order(ahmad, ago(20, 11, 0), L(("Halden Z50 Mirrorless Camera Kit", 1)), "standard", "credit_card", None,
                        timeline("cancelled", cancelled=ago(20, 15, 30), refund=ago(19, 10, 0)), order_id=303310)
    demos.append(("Already cancelled, no phone", [ahmad], [o],
                  "Cancelled the same day and refunded in full. No phone number on file, so a phone lookup finds nothing."))

    elena = customer("Elena", "Kogan", "elena.kogan@example.net", "+972549998877", "Netanya", 380)
    p = ago(28, 19, 0)
    o = store.add_order(elena, p, L(("Kestrel Fit Band 4 - Black", 1), ("Auralis Pods Lite Earbuds - White", 1), ("Voltix 10,000mAh Power Bank", 1)),
                        "standard", "bit", None,
                        timeline("delivered", shipped=ago(27, 14, 0), delivered=ago(25, 12, 0), est=est(p, 5),
                                 ret=("partial", 1), refund=ago(18, 10, 30)), order_id=302745)
    demos.append(("Partial refund", [elena], [o],
                  "One of three items (the earbuds) was returned and refunded; the other two were kept."))

    lior = customer("Lior", "Ben-David", "lior.bendavid@example.com", "+972501239876", "Kfar Saba", 15)
    demos.append(("Customer with no orders", [lior], [],
                  "Registered 15 days ago and never ordered. Lookups find the customer but no orders."))

    dk1 = customer("David", "Katz", "david.katz@example.com", "+972544441122", "Tel Aviv-Yafo", 700)
    dk2 = customer("David", "Katz", "dkatz88@example.net", "+972504443311", "Beersheba", 320)
    p = ago(12, 20, 0)
    o1 = store.add_order(dk1, p, L(("Auralis Cinema Soundbar 5.1", 1)), "standard", "credit_card", None,
                         timeline("delivered", shipped=ago(11, 12, 0), delivered=ago(8, 15, 0), est=est(p, 5)),
                         order_id=304120)
    p = ago(10, 9, 30)
    o2 = store.add_order(dk2, p, L(("Kestrel Portable SSD - 2TB", 1)), "express", "paypal", None,
                         timeline("delivered", shipped=ago(10, 14, 0), delivered=ago(9, 11, 0), est=est(p, 2)),
                         order_id=304233)
    demos.append(("Same name, two customers", [dk1, dk2], [o1, o2],
                  "Two different customers called David Katz. An email signed \"David Katz\" from an unknown address must not be matched by name."))

    shira = customer("Shira", "Peretz", "shira.peretz@example.com", "+972527778899", "Jerusalem", 900)
    store.random_orders_for(shira, 25)
    demos.append(("Loyal customer, many orders", [shira], [],
                  "25 orders over the years. An email lookup returns a long list; the agent has to narrow it down."))

    avi = customer("Avi", "Gabay", "avi.gabay@example.com", "+972552221100", "Jerusalem", 90)
    o = store.add_order(avi, ago(2, 12, 10), L(("Nordway Wi-Fi 6 Mesh System - 3-pack", 1)), "store_pickup", "credit_card", None,
                        timeline("ready_for_pickup", shipped=ago(1, 11, 0), est=ago(1).date()), branch="Jerusalem branch",
                        order_id=304561)
    demos.append(("Ready for store pickup", [avi], [o],
                  "Store pickup order, waiting at the Jerusalem branch since yesterday."))

    # ---- Records behind the sample emails in complaints/. Those emails are sent from the
    # instructor's own address, so each one names the customer by order ID, phone, account
    # email or full name instead. Events fall on business days.

    def bago(days, hour=10, minute=0):
        """A time on the day `days` business days before today."""
        day = now.date()
        while days > 0:
            day -= dt.timedelta(days=1)
            if is_business_day(day):
                days -= 1
        return dt.datetime.combine(day, dt.time(hour, minute))

    karin = customer("Karin", "Levinson", "karin.levinson@example.com", "+972506661122", "Holon", 400)
    p = bago(9, 19, 30)
    o = store.add_order(karin, p, L(('Lumora 65" OLED TV', 1)), "standard", "credit_card", None,
                        timeline("delivered", shipped=bago(8, 12, 0), delivered=bago(4, 14, 30), est=est(p, 5)),
                        order_id=305114)
    demos.append(("Complaint 01: faulty TV (order ID)", [karin], [o],
                  "Delivered 4 business days ago. A screen fault falls inside the first 14 days."))

    nir = customer("Nir", "Weissman", "nir.weissman@example.net", "+972527770033", "Petah Tikva", 260)
    p = bago(5, 21, 10)
    o = store.add_order(nir, p, L(("Lumora Wireless Controller - Red", 1)), "standard", "bit", None,
                        timeline("delivered", shipped=bago(4, 13, 0), delivered=bago(2, 11, 20), est=est(p, 5)),
                        order_id=305127)
    demos.append(("Complaint 02: wrong color (order ID)", [nir], [o],
                  "Ordered the red controller and says a white one arrived 2 business days ago."))

    hadas = customer("Hadas", "Peleg", "hadas.peleg@example.org", "+972534440099", "Rehovot", 180)
    p = bago(3, 9, 30)
    o = store.add_order(hadas, p, L(("Pixelon Watch 3 - 41mm", 1)), "express", "credit_card", None,
                        timeline("cancelled", cancelled=bago(3, 11, 15), refund=bago(3, 16, 0)), order_id=305139)
    demos.append(("Complaint 03: refund after cancelling (order ID)", [hadas], [o],
                  "Cancelled before shipping and refunded in full 3 business days ago; still within the bank's 3-10 business days."))

    rotem = customer("Rotem", "Carmeli", "rotem.carmeli@example.com", "+972543217788", "Kfar Saba", 330)
    p = bago(12, 20, 45)
    o = store.add_order(rotem, p, L(("Halden Laser Printer", 1)), "standard", "credit_card", None,
                        timeline("shipped", shipped=bago(11, 15, 30), est=est(p, 5)), order_id=305146)
    demos.append(("Complaint 04: late delivery (phone)", [rotem], [o],
                  "Shipped 11 business days ago and 7 business days past its estimated delivery date."))

    liron = customer("Liron", "Gal", "liron.gal@example.net", "+972528884411", "Ra'anana", 210)
    p = bago(9, 18, 0)
    o = store.add_order(liron, p, L(("Voltix BoomBox Portable Speaker - Black", 1)), "standard", "paypal", None,
                        timeline("delivered", shipped=bago(8, 12, 30), delivered=bago(5, 16, 0), est=est(p, 5)),
                        order_id=305158)
    demos.append(("Complaint 05: change-of-mind return (phone)", [liron], [o],
                  "Delivered 5 business days ago, so a return is inside the 14-day window."))

    benny = customer("Benny", "Sharon", "benny.sharon@example.com", "+972507773355", "Jerusalem", 520)
    p = bago(105, 13, 0)
    o = store.add_order(benny, p, L(("Pixelon Watch 3 - 45mm", 1)), "standard", "credit_card", None,
                        timeline("delivered", shipped=bago(104, 11, 0), delivered=bago(101, 17, 15), est=est(p, 5)),
                        order_id=305163)
    demos.append(("Complaint 06: battery fault under warranty (phone)", [benny], [o],
                  "Delivered about 5 months ago; covered by the 12-month warranty."))

    # With --instructor-email, complaint 07 can be sent from a real inbox and found by its sender.
    anat = customer("Anat", "Rosenthal", instructor_email or "anat.rosenthal@example.org", "+972546662200",
                    "Tel Aviv-Yafo", 450)
    p = bago(6, 14, 20)
    o = store.add_order(anat, p, L(("Corvex USB-C Docking Station", 1)), "express", "credit_card", None,
                        timeline("delivered", shipped=bago(5, 13, 40), delivered=bago(2, 12, 10), est=est(p, 2)),
                        order_id=305172)
    demos.append(("Complaint 07: late express delivery (sender's email)", [anat], [o],
                  "Express order delivered 2 business days after its estimate, so the express fee is refundable."))

    yehudit = customer("Yehudit", "Nahmani", "yehudit.nahmani@example.net", "+972585551234", "Haifa", 300)
    p = bago(90, 11, 5)
    o = store.add_order(yehudit, p, L(("Zentra Robot Vacuum S9 with Mop", 1)), "standard", "credit_card", None,
                        timeline("delivered", shipped=bago(89, 14, 0), delivered=bago(86, 10, 40), est=est(p, 5)),
                        order_id=305185)
    demos.append(("Complaint 08: robot vacuum fault (name only)", [yehudit], [o],
                  "Delivered about 4 months ago; covered by the 24-month smart-home warranty."))

    return demos


# --------------------------------------------------------------------------- output


def write_database(path, store):
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(p["id"], p["sku"], p["name"], p["brand"], p["category"], money(p["price"]), p["warranty"],
          0 if p["to"] else 1) for p in store.products])
    conn.executemany(
        "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(c["id"], c["first"], c["last"], c["email"], c["phone"], c["address"]["street"], c["address"]["city"],
          c["address"]["postal"], fmt(c["created"])) for c in sorted(store.customers, key=lambda c: c["id"])])
    order_rows, item_rows = [], []
    for o in sorted(store.orders, key=lambda o: o["id"]):
        a = o["address"]
        order_rows.append((
            o["id"], o["customer"]["id"], fmt(o["placed"]), o["status"], o["payment"], o["pay_status"], o["method"],
            a["street"], a["city"], a["postal"], o["branch"], o["carrier"], o["tracking"], fmt(o["est"]),
            fmt(o["shipped_at"]), fmt(o["delivered_at"]), fmt(o["cancelled_at"]), money(o["subtotal"]), o["code"],
            money(o["discount"]), money(o["shipping"]), money(o["total"]), money(o["refunded"]), fmt(o["refund_at"])))
        for line, returned in zip(o["lines"], o["returned"]):
            item_rows.append((o["id"], line["product"]["id"], line["qty"], money(line["unit"]),
                              money(line["qty"] * line["unit"]), returned))
    conn.executemany("INSERT INTO orders VALUES (" + ", ".join("?" * 24) + ")", order_rows)
    conn.executemany(
        "INSERT INTO order_items (order_id, product_id, quantity, unit_price, line_total, returned_quantity) "
        "VALUES (?, ?, ?, ?, ?, ?)", item_rows)
    conn.commit()
    conn.execute("ANALYZE")
    conn.execute("VACUUM")
    conn.close()


CHECKS = [
    ("foreign keys are valid", "SELECT COUNT(*) FROM pragma_foreign_key_check"),
    ("every order has items", "SELECT COUNT(*) FROM orders o WHERE NOT EXISTS (SELECT 1 FROM order_items i WHERE i.order_id = o.order_id)"),
    ("subtotal = sum of line totals", "SELECT COUNT(*) FROM orders o WHERE ABS(o.subtotal - (SELECT SUM(line_total) FROM order_items i WHERE i.order_id = o.order_id)) > 0.005"),
    ("total = subtotal - discount + shipping", "SELECT COUNT(*) FROM orders WHERE ABS(total - (subtotal - discount_amount + shipping_cost)) > 0.005"),
    ("refund never exceeds total", "SELECT COUNT(*) FROM orders WHERE refunded_amount > total + 0.005"),
    ("orders placed after signup", "SELECT COUNT(*) FROM orders o JOIN customers c USING (customer_id) WHERE o.order_date < c.created_at"),
    ("no event in the future", "SELECT COUNT(*) FROM orders WHERE MAX(order_date, IFNULL(shipped_at, ''), IFNULL(delivered_at, ''), IFNULL(cancelled_at, ''), IFNULL(refunded_at, '')) > :now"),
    ("events in order", "SELECT COUNT(*) FROM orders WHERE shipped_at < order_date OR delivered_at < shipped_at OR cancelled_at < order_date"),
    ("couriered orders have tracking", "SELECT COUNT(*) FROM orders WHERE status IN ('shipped', 'delivered', 'returned') AND shipping_method != 'store_pickup' AND tracking_number IS NULL"),
    ("delivered orders have a delivery time", "SELECT COUNT(*) FROM orders WHERE status IN ('delivered', 'returned') AND delivered_at IS NULL"),
    ("cancelled orders have a cancel time", "SELECT COUNT(*) FROM orders WHERE (status = 'cancelled') != (cancelled_at IS NOT NULL)"),
    ("pickup orders have a branch", "SELECT COUNT(*) FROM orders WHERE (shipping_method = 'store_pickup') != (pickup_branch IS NOT NULL)"),
]


def run_checks(path, now):
    conn = sqlite3.connect(str(path))
    failures = []
    for label, sql in CHECKS:
        bad = conn.execute(sql, {"now": fmt(now)} if ":now" in sql else {}).fetchone()[0]
        if bad:
            failures.append(f"{label}: {bad} rows")
    stats = {
        "customers": conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
        "products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
        "orders": conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        "order_items": conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0],
        "first_order": conn.execute("SELECT MIN(order_date) FROM orders").fetchone()[0][:10],
        "statuses": conn.execute("SELECT status, COUNT(*) FROM orders GROUP BY status ORDER BY COUNT(*) DESC").fetchall(),
        "no_orders": conn.execute("SELECT COUNT(*) FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)").fetchone()[0],
        "no_phone": conn.execute("SELECT COUNT(*) FROM customers WHERE phone IS NULL").fetchone()[0],
        "shared_phones": conn.execute("SELECT COUNT(*) FROM (SELECT phone FROM customers WHERE phone IS NOT NULL GROUP BY phone HAVING COUNT(*) > 1)").fetchone()[0],
        "revenue": conn.execute("SELECT ROUND(SUM(total - refunded_amount)) FROM orders").fetchone()[0],
    }
    conn.close()
    return failures, stats


STATUS_MEANING = {
    "pending_payment": "Bank transfer not received yet; nothing has shipped.",
    "processing": "Paid and being prepared; not shipped yet, so it can still be cancelled.",
    "shipped": "With the courier; `tracking_number` is set.",
    "ready_for_pickup": "Waiting at `pickup_branch`.",
    "delivered": "Delivered (or collected, for store pickup).",
    "cancelled": "Cancelled before shipping and refunded in full.",
    "returned": "Delivered, then returned and refunded.",
}


def write_readme(path, store, demos, stats, args, today):
    status_rows = "\n".join(f"| `{s}` | {n:,} | {STATUS_MEANING[s]} |" for s, n in stats["statuses"])

    def shown_email(email):
        return "*the `--instructor-email` address*" if email == args.instructor_email else f"`{email}`"

    demo_rows = []
    for title, customers, orders, note in demos:
        people = "<br>".join(f"#{c['id']} {c['first']} {c['last']}" for c in customers)
        emails = "<br>".join(shown_email(c["email"]) for c in customers)
        phones = "<br>".join(f"`{local_phone(c['phone'])}`" for c in customers)
        if orders:
            order_text = "<br>".join(f"{o['id']} ({o['status']})" for o in orders)
        elif customers[0]["orders"]:
            order_text = f"{len(customers[0]['orders'])} orders"
        else:
            order_text = "none"
        demo_rows.append(f"| {title} | {people} | {emails} | {phones} | {order_text} | {note} |")

    instructor_note = ""
    if args.instructor_email:
        instructor_note = (" `--instructor-email ...`. That real address belongs to the customer in complaint 07, so "
                           "**regenerate without it before sharing `store.sqlite` with students**")

    text = f"""# Store database (`store.sqlite`)

Synthetic data for the fictional electronics store used in the lesson. Every name, email, phone number, address, product and order is made up. Emails use the reserved `example.com`, `example.net` and `example.org` domains, so none of them can reach a real inbox.

Generated by `generate_store_db.py` with `--today {today.isoformat()} --seed {args.seed} --customers {args.customers}`{instructor_note}. Order dates and statuses are relative to that day, so regenerate the day before class to keep recent orders in progress:

```
python data/generate_store_db.py
```

Regenerating rewrites `store.sqlite` and this file. The demo records below keep their emails, phones and order numbers, so the test emails in `tests/emails/` stay valid; everything else (including customer IDs) changes.

## What's inside

| Table | Rows | Holds |
|---|---|---|
| `customers` | {stats['customers']:,} | People with an account: name, email, phone, address. {stats['no_orders']:,} never ordered, {stats['no_phone']:,} gave no phone, and {stats['shared_phones']:,} phone numbers are shared by two people in one household. |
| `products` | {stats['products']:,} | The catalog: phones, laptops, TVs, audio, accessories and more, all fictional brands. |
| `orders` | {stats['orders']:,} | Orders from {stats['first_order']} to {today.isoformat()}, one row per order. |
| `order_items` | {stats['order_items']:,} | The products in each order (an order has 1 to 6 lines). |

Order statuses:

| Status | Orders | Meaning |
|---|---|---|
{status_rows}

## Tables

### customers

| Column | Notes |
|---|---|
| `customer_id` | Integer key. |
| `first_name`, `last_name` | Names repeat across customers, so a name alone never identifies someone. |
| `email` | Unique, stored lowercase. |
| `phone` | Israeli mobile in E.164 form, e.g. `+972522223344`. `NULL` if not given. Not unique. |
| `street_address`, `city`, `postal_code` | Default delivery address. |
| `created_at` | When the account was created. |

### products

| Column | Notes |
|---|---|
| `product_id`, `sku` | Integer key and stock code such as `PHN-002`. |
| `name`, `brand`, `category` | e.g. `Pixelon P8 - 256GB`, `Pixelon`, `Smartphones`. |
| `unit_price` | Current list price. Orders keep the price that was paid at the time. |
| `warranty_months` | 12 or 24. |
| `is_active` | `0` for discontinued products, which still appear in old orders. |

### orders

| Column | Notes |
|---|---|
| `order_id` | The 6-digit order number customers quote, e.g. `304518`. Numbers are random, not sequential. Demo orders keep the same number every time the database is regenerated. |
| `customer_id` | The customer who placed it. |
| `order_date` | When it was placed. |
| `status` | See the table above. |
| `payment_method` | `credit_card`, `bit`, `paypal` or `bank_transfer`. |
| `payment_status` | `pending`, `paid`, `refunded` or `partially_refunded`. |
| `shipping_method` | `standard`, `express` or `store_pickup`. |
| `shipping_street`, `shipping_city`, `shipping_postal_code` | Where it ships. Usually the customer's address, sometimes another one (a gift or work address). `NULL` for store pickup. |
| `pickup_branch` | Branch for store pickup orders, otherwise `NULL`. |
| `carrier`, `tracking_number` | Set once a courier order ships: `SwiftShip` (standard) or `JetCourier` (express). |
| `estimated_delivery` | Date promised at checkout. |
| `shipped_at` | When it left the warehouse. For store pickup, when it became ready to collect. |
| `delivered_at` | When it was delivered or collected. |
| `cancelled_at` | When it was cancelled. |
| `subtotal` | Sum of the order lines. |
| `discount_code`, `discount_amount` | Coupon used, if any. |
| `shipping_cost` | Shipping fee charged. |
| `total` | `subtotal - discount_amount + shipping_cost`, the amount charged. |
| `refunded_amount`, `refunded_at` | Money returned to the customer, and when. |

### order_items

| Column | Notes |
|---|---|
| `order_item_id` | Integer key. |
| `order_id`, `product_id` | Which order, which product. |
| `quantity`, `unit_price`, `line_total` | What was bought and the price paid. |
| `returned_quantity` | How many units of this line were returned. |

## Conventions

- **Money** is in Israeli shekels (ILS, ₪), VAT included, with 2 decimals.
- **Times** are Israel local time, stored as text: `YYYY-MM-DD HH:MM:SS`. Business days are Sunday to Thursday.
- **Lookups:** emails are stored lowercase and phones in E.164 form, so tools should normalise input the same way. `052-222-3344`, `0522223344` and `+972 52-222-3344` all mean `+972522223344`.
- **Shipping:** standard costs ₪29.90 and is free when the amount after discount is ₪499 or more; it arrives in 3 to 5 business days. Express costs ₪59.90 and arrives in 1 to 2 business days. Store pickup is free and ready the next business day at the Tel Aviv, Jerusalem, Haifa or Beersheba branch.
- **Refunds:** cancelling before shipping refunds the full total. A return refunds the price paid for the returned items, after any discount, but not the shipping fee. All returns in the data happened within 14 days of delivery.
- **Discount codes:** `WELCOME10` (10% off a first order), `BLACKFRIDAY15` (15% off during Black Friday week), `VIP100` (₪100 off orders of ₪1,000+ for repeat customers).

Keep `policies/shipping.md` and `policies/refunds.md` consistent with these numbers.

## Demo records

Fixed customers for demos and tests. Their dates are relative to {today.isoformat()}.

| Scenario | Customer | Email | Phone | Orders | What it tests |
|---|---|---|---|---|---|
{chr(10).join(demo_rows)}

## Example queries

An order with its items:

```sql
SELECT o.order_id, o.status, o.order_date, o.total, p.name, i.quantity, i.unit_price
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
JOIN products p ON p.product_id = i.product_id
WHERE o.order_id = ?;
```

A customer's orders by email:

```sql
SELECT o.order_id, o.order_date, o.status, o.total
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE c.email = lower(trim(?))
ORDER BY o.order_date DESC;
```
"""
    path.write_text(text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate the synthetic store database.")
    parser.add_argument("--today", help="Date the data is relative to, YYYY-MM-DD (default: today).")
    parser.add_argument("--customers", type=int, default=5000, help="Number of random customers (default: 5000).")
    parser.add_argument("--seed", type=int, default=42, help="Random seed, for reproducible data (default: 42).")
    parser.add_argument("--instructor-email",
                        help="A real address to give the customer in complaints/07, so that complaint can be sent "
                             "from that inbox. Leave it out for a database you share with students.")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "store.sqlite")
    parser.add_argument("--readme", type=Path, default=DATA_DIR / "README.md")
    args = parser.parse_args()

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    if today < dt.date(2025, 3, 1):
        parser.error("--today must be 2025-03-01 or later (the store's history starts in 2024).")
    if args.instructor_email:
        args.instructor_email = args.instructor_email.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", args.instructor_email):
            parser.error("--instructor-email is not a valid email address.")
    now = dt.datetime.combine(today, dt.time(12, 0))
    rng = random.Random(args.seed)

    store = Store(rng, now)
    demos = build_demo_records(store, args.instructor_email)
    reserved_names = {(c["first"], c["last"]) for c in store.customers}
    demo_customers = list(store.customers)

    made = 0
    while made < args.customers:
        primary = store.random_customer(reserved_names)
        made += 1
        if made < args.customers and rng.random() < 0.015:
            store.household_member(primary, reserved_names)
            made += 1
    for c in store.customers:
        if not any(c is d for d in demo_customers):
            store.random_orders_for(c, order_count(rng, (now - c["created"]).days))

    for i, c in enumerate(sorted(store.customers, key=lambda c: c["created"]), 1):
        c["id"] = i
    # Order numbers are random 6-digit numbers. Demo orders keep fixed numbers, so sample
    # emails and tests that quote them still work after the database is regenerated.
    used_ids = {o["fixed_id"] for o in store.orders if o["fixed_id"]}
    for o in sorted(store.orders, key=lambda o: o["placed"]):
        if o["fixed_id"]:
            o["id"] = o["fixed_id"]
            continue
        while True:
            candidate = rng.randint(100000, 999999)
            if candidate not in used_ids:
                break
        used_ids.add(candidate)
        o["id"] = candidate

    write_database(args.output, store)
    failures, stats = run_checks(args.output, now)
    if failures:
        raise SystemExit("Data checks failed:\n  " + "\n  ".join(failures))
    write_readme(args.readme, store, demos, stats, args, today)

    size_mb = args.output.stat().st_size / 1024 / 1024
    print(f"Wrote {args.output} ({size_mb:.1f} MB), data relative to {today}")
    for table in ("customers", "products", "orders", "order_items"):
        print(f"  {table:<12} {stats[table]:>7,} rows")
    print("  statuses     " + ", ".join(f"{s} {n:,}" for s, n in stats["statuses"]))
    print(f"All {len(CHECKS)} data checks passed. Schema and demo records: {args.readme}")


if __name__ == "__main__":
    main()
