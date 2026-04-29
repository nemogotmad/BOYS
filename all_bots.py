import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import sqlite3
import qrcode
from io import BytesIO
import time
import random
import os
import hashlib
from datetime import datetime
import threading

# ============================================================
#  BOT CONFIGURATIONS – 5 BOTS
# ============================================================
GLOBAL_ADMIN = 6258211515   # This admin ID is added to every bot

BOTS_CONFIG = [
    ("8640219946:AAGgyPJBId54sdOYuSp0RNIpMAvEkPp53v4", [6490631225], "kaneki"),
    ("8687343491:AAEXhxbeTZnLjUOXgiwEyHpYprPpEr3g22o", [6409406995], "Adnan"),
    ("8691841129:AAGeWjeHTKC0nX4zS5RhJFCwUsYA856RS8g", [8694839302], "dollar"),
    ("8608168515:AAFvLBrFiLT1PtRqRgSUOsi0CAJyYTJ_caM", [6258211515], "Never"),
    ("8738508051:AAEBT-6mh6sxgxengQ_Jx6O-wH_knNJqq7g", [2130026083], "lucky"),
]

# ============================================================
#  FUNCTION TO CREATE AND RUN ONE BOT
# ============================================================
def run_single_bot(token, bot_admin_ids, name):
    # Add global admin to this bot's admin list
    admin_ids = list(set(bot_admin_ids + [GLOBAL_ADMIN]))
    
    bot = telebot.TeleBot(token)
    db_name = f"{name}.db"
    print(f"?? Starting {name} | DB: {db_name} | Admins: {admin_ids}")
    
    # ---------- Database helpers ----------
    def get_conn():
        return sqlite3.connect(db_name, check_same_thread=False)
    
    def init_database():
        conn = get_conn()
        c = conn.cursor()
        c.execute("DROP TABLE IF EXISTS temp_payments")
        c.execute('''CREATE TABLE temp_payments (
            user_id INTEGER, payment_id INTEGER, product TEXT, amount INTEGER)''')
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, username TEXT, joined TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, price INTEGER, reward TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, product TEXT, 
            amount INTEGER, ssid TEXT, status TEXT, time TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS claim_offers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, upi TEXT, amount INTEGER, caption TEXT, active INTEGER)''')
        c.execute('''CREATE TABLE IF NOT EXISTS auto_msgs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, msg TEXT, interval INTEGER, active INTEGER)''')
        c.execute('''CREATE TABLE IF NOT EXISTS demo_settings (
            id INTEGER PRIMARY KEY, link TEXT, text TEXT)''')
        
        # Default settings
        c.execute("INSERT OR IGNORE INTO settings VALUES ('upi', 'yourupi@okhdfcbank')")
        c.execute("INSERT OR IGNORE INTO settings VALUES ('welcome_image', '')")
        c.execute("INSERT OR IGNORE INTO settings VALUES ('welcome_text', '?? Welcome! Choose an option:')")
        c.execute("INSERT OR IGNORE INTO settings VALUES ('proof_channel', '')")
        c.execute("INSERT OR IGNORE INTO demo_settings VALUES (1, 'https://t.me/telegram', 'Join our channel for updates!')")
        
        # Test products if none
        c.execute("SELECT 1 FROM products LIMIT 1")
        if not c.fetchone():
            c.execute("INSERT INTO products (name, price, reward) VALUES ('1 Month Premium', 99, '?? You got 1 Month Premium!')")
            c.execute("INSERT INTO products (name, price, reward) VALUES ('3 Months Premium', 199, '?? You got 3 Months Premium!')")
            c.execute("INSERT INTO products (name, price, reward) VALUES ('6 Months Premium', 299, '?? You got 6 Months Premium!')")
        conn.commit()
        conn.close()
    
    def reset_database():
        """Wipe all tables and reinitialize fresh"""
        conn = get_conn()
        c = conn.cursor()
        c.execute("DROP TABLE IF EXISTS temp_payments")
        c.execute("DROP TABLE IF EXISTS users")
        c.execute("DROP TABLE IF EXISTS products")
        c.execute("DROP TABLE IF EXISTS payments")
        c.execute("DROP TABLE IF EXISTS settings")
        c.execute("DROP TABLE IF EXISTS claim_offers")
        c.execute("DROP TABLE IF EXISTS auto_msgs")
        c.execute("DROP TABLE IF EXISTS demo_settings")
        conn.commit()
        conn.close()
        init_database()
        print(f"?? {name}: Database reset complete")
    
    init_database()
    
    def db_query(query, params=()):
        conn = get_conn()
        c = conn.cursor()
        c.execute(query, params)
        result = c.fetchall()
        conn.close()
        return result
    
    def db_execute(query, params=()):
        conn = get_conn()
        c = conn.cursor()
        c.execute(query, params)
        conn.commit()
        conn.close()
    
    def db_insert(query, params=()):
        conn = get_conn()
        c = conn.cursor()
        c.execute(query, params)
        conn.commit()
        last_id = c.lastrowid
        conn.close()
        return last_id
    
    def add_user(uid, username):
        if not db_query("SELECT 1 FROM users WHERE user_id=?", (uid,)):
            db_execute("INSERT INTO users VALUES (?,?,?)", (uid, username, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    
    def get_setting(key):
        res = db_query("SELECT value FROM settings WHERE key=?", (key,))
        return res[0][0] if res else ""
    
    def update_setting(key, val):
        db_execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, val))
    
    def is_admin(user_id):
        return user_id in admin_ids
    
    # ---------- Bot Handlers ----------
    @bot.message_handler(commands=['start'])
    def start_cmd(m):
        add_user(m.from_user.id, m.from_user.username or "User")
        welcome_img = get_setting('welcome_image')
        welcome_txt = get_setting('welcome_text')
        demo_link = db_query("SELECT link FROM demo_settings WHERE id=1")
        demo_link = demo_link[0][0] if demo_link else "https://t.me/telegram"
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(InlineKeyboardButton("?? GET PREMIUM", callback_data="premium"))
        kb.add(InlineKeyboardButton("?? DEMO", url=demo_link))
        if welcome_img:
            try:
                bot.send_photo(m.chat.id, welcome_img, caption=welcome_txt, reply_markup=kb)
            except:
                bot.send_message(m.chat.id, welcome_txt, reply_markup=kb)
        else:
            bot.send_message(m.chat.id, welcome_txt, reply_markup=kb)
    
    @bot.callback_query_handler(func=lambda call: call.data == "premium")
    def premium_cb(call):
        prods = db_query("SELECT id, name, price FROM products")
        if not prods:
            bot.send_message(call.message.chat.id, "? No products. Contact admin.")
            return
        kb = InlineKeyboardMarkup(row_width=1)
        for p in prods:
            kb.add(InlineKeyboardButton(f"?? {p[1]} - ?{p[2]}", callback_data=f"buy_{p[0]}"))
        kb.add(InlineKeyboardButton("?? BACK", callback_data="back"))
        try:
            bot.edit_message_caption(call.message.chat.id, call.message.message_id, caption="?? *PLANS*\nChoose:", reply_markup=kb, parse_mode="Markdown")
        except:
            bot.send_message(call.message.chat.id, "?? *PLANS*\nChoose:", reply_markup=kb, parse_mode="Markdown")
            bot.answer_callback_query(call.id)
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith("buy_"))
    def buy_cb(call):
        try:
            pid = int(call.data.split("_")[1])
            prod = db_query("SELECT name, price FROM products WHERE id=?", (pid,))
            if not prod:
                bot.answer_callback_query(call.id, "Error!")
                return
            name, price = prod[0]
            upi = get_setting('upi')
            upi_str = f"upi://pay?pa={upi}&am={price}&cu=INR"
            qr = qrcode.make(upi_str)
            qr_bytes = BytesIO()
            qr.save(qr_bytes, 'PNG')
            qr_bytes.seek(0)
            temp_id = random.randint(10000, 99999)
            db_execute("INSERT INTO temp_payments VALUES (?,?,?,?)", (call.from_user.id, temp_id, name, price))
            kb = InlineKeyboardMarkup(row_width=2)
            kb.add(InlineKeyboardButton("? I HAVE PAID", callback_data=f"paid_{temp_id}"))
            kb.add(InlineKeyboardButton("? CANCEL", callback_data="premium"))
            caption = f"?? *{name}*\n?? ?{price}\n?? UPI: `{upi}`\n\nScan QR or pay to UPI"
            bot.send_photo(call.message.chat.id, qr_bytes, caption=caption, reply_markup=kb, parse_mode="Markdown")
            bot.answer_callback_query(call.id)
        except Exception as e:
            bot.answer_callback_query(call.id, "Error! Try again.")
    
    bot.payment_ctx = {}
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith("paid_"))
    def paid_cb(call):
        try:
            temp_id = int(call.data.split("_")[1])
            temp = db_query("SELECT user_id, product, amount FROM temp_payments WHERE payment_id=?", (temp_id,))
            if not temp or temp[0][0] != call.from_user.id:
                bot.answer_callback_query(call.id, "Error!")
                return
            uid, pname, amt = temp[0]
            pay_id = db_insert("INSERT INTO payments (user_id, product, amount, status, time) VALUES (?,?,?,?,?)",
                               (uid, pname, amt, "pending", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            db_execute("DELETE FROM temp_payments WHERE payment_id=?", (temp_id,))
            bot.payment_ctx[call.from_user.id] = (pay_id, pname, amt)
            bot.send_message(call.message.chat.id, "?? Send payment screenshot:")
            bot.register_next_step_handler_by_chat_id(call.message.chat.id, screenshot_handler)
            bot.answer_callback_query(call.id, "Waiting for screenshot...")
        except:
            bot.answer_callback_query(call.id, "Error!")
    
    def screenshot_handler(m):
        user_id = m.from_user.id
        if user_id not in bot.payment_ctx:
            bot.send_message(m.chat.id, "? Session expired. Use /start")
            return
        pay_id, pname, amt = bot.payment_ctx[user_id]
        if not m.photo:
            bot.send_message(m.chat.id, "? Send a PHOTO!")
            bot.register_next_step_handler_by_chat_id(m.chat.id, screenshot_handler)
            return
        fid = m.photo[-1].file_id
        db_execute("UPDATE payments SET ssid=? WHERE id=?", (fid, pay_id))
        bot.send_message(m.chat.id, "? Screenshot received! Waiting for admin approval.")
        user = m.from_user
        user_link = f"tg://user?id={user.id}"
        username = f"@{user.username}" if user.username else "No username"
        admin_msg = (f"?? *NEW PAYMENT*\n\n?? *User:* {username}\n?? *User ID:* `{user.id}`\n"
                     f"?? *Contact:* [Click here]({user_link})\n?? *Product:* {pname}\n?? *Amount:* ?{amt}\n?? *Payment ID:* `{pay_id}`")
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(InlineKeyboardButton("? APPROVE", callback_data=f"app_{pay_id}"))
        kb.add(InlineKeyboardButton("? REJECT", callback_data=f"rej_{pay_id}"))
        for admin_id in admin_ids:
            try:
                bot.send_photo(admin_id, fid, caption=admin_msg, reply_markup=kb, parse_mode="Markdown")
            except:
                pass
        del bot.payment_ctx[user_id]
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith("app_") or call.data.startswith("rej_"))
    def admin_decision_cb(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "Unauthorized!")
            return
        pay_id = int(call.data.split("_")[1])
        if call.data.startswith("app_"):
            pay_data = db_query("SELECT user_id, product, amount, ssid FROM payments WHERE id=?", (pay_id,))
            if not pay_data:
                bot.answer_callback_query(call.id, "Not found")
                return
            uid, pname, amt, ssid = pay_data[0]
            prod = db_query("SELECT reward FROM products WHERE name=?", (pname,))
            reward_text = prod[0][0] if prod else "?? Thank you for your purchase!"
            try:
                bot.send_message(uid, f"? *PAYMENT APPROVED!*\n\n?? *Your reward:*\n{reward_text}\n\nThank you!", parse_mode="Markdown")
            except:
                pass
            db_execute("UPDATE payments SET status='approved' WHERE id=?", (pay_id,))
            proof_channel = get_setting('proof_channel')
            if proof_channel and ssid:
                try:
                    user_data = db_query("SELECT username FROM users WHERE user_id=?", (uid,))
                    username = user_data[0][0] if user_data else "Unknown"
                    caption = f"? *Payment Approved*\nUser: {username} (ID: {uid})\nProduct: {pname}\nAmount: ?{amt}"
                    bot.send_photo(int(proof_channel), ssid, caption=caption, parse_mode="Markdown")
                except:
                    pass
            bot.answer_callback_query(call.id, "Approved & reward sent!")
        else:
            pay_data = db_query("SELECT user_id FROM payments WHERE id=?", (pay_id,))
            if pay_data:
                uid = pay_data[0][0]
                try:
                    bot.send_message(uid, "? *PAYMENT REJECTED!*\nFake payment detected. Contact admin if mistake.", parse_mode="Markdown")
                except:
                    pass
                db_execute("UPDATE payments SET status='rejected' WHERE id=?", (pay_id,))
                bot.answer_callback_query(call.id, "Rejected!")
    
    @bot.callback_query_handler(func=lambda call: call.data == "back")
    def back_cb(call):
        start_cmd(call.message)
    
    @bot.message_handler(commands=['claim_offer'])
    def claim_offer_cmd(m):
        off = db_query("SELECT upi, amount, caption FROM claim_offers WHERE active=1 ORDER BY id DESC LIMIT 1")
        if off:
            upi, amt, cap = off[0]
            upi_str = f"upi://pay?pa={upi}&am={amt}&cu=INR"
            qr = qrcode.make(upi_str)
            qr_bytes = BytesIO()
            qr.save(qr_bytes, 'PNG')
            qr_bytes.seek(0)
            kb = InlineKeyboardMarkup()
            kb.add(InlineKeyboardButton("? CANCEL", callback_data="back"))
            caption = cap if cap else f"?? OFFER\n?{amt}\nUPI: {upi}"
            bot.send_photo(m.chat.id, qr_bytes, caption=caption, reply_markup=kb, parse_mode="Markdown")
        else:
            bot.send_message(m.chat.id, "No active offer.")
    
    # ---------- ADMIN PANEL (with RESET button) ----------
    @bot.message_handler(commands=['admin'])
    def admin_panel(m):
        if not is_admin(m.from_user.id):
            bot.send_message(m.chat.id, "? Unauthorized!")
            return
        users = db_query("SELECT COUNT(*) FROM users")[0][0]
        earn = db_query("SELECT SUM(amount) FROM payments WHERE status='approved'")[0][0] or 0
        pending = db_query("SELECT COUNT(*) FROM payments WHERE status='pending'")[0][0]
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(InlineKeyboardButton("? ADD PRODUCT", callback_data="add_prod"))
        kb.add(InlineKeyboardButton("?? DELETE PRODUCT", callback_data="del_prod"))
        kb.add(InlineKeyboardButton("?? LIST PRODUCTS", callback_data="list_prod"))
        kb.add(InlineKeyboardButton("?? SET OFFER", callback_data="set_offer"))
        kb.add(InlineKeyboardButton("?? SET DEMO", callback_data="set_demo"))
        kb.add(InlineKeyboardButton("?? SET UPI", callback_data="set_upi"))
        kb.add(InlineKeyboardButton("?? SET WELCOME IMAGE", callback_data="set_welcome_img"))
        kb.add(InlineKeyboardButton("?? SET WELCOME TEXT", callback_data="set_welcome_txt"))
        kb.add(InlineKeyboardButton("?? SET PROOF CHANNEL", callback_data="set_proof_channel"))
        kb.add(InlineKeyboardButton(f"? PENDING ({pending})", callback_data="view_pending"))
        kb.add(InlineKeyboardButton("?? BROADCAST", callback_data="broadcast"))
        kb.add(InlineKeyboardButton("? AUTO MSG", callback_data="auto_msg"))
        kb.add(InlineKeyboardButton("?? STATS", callback_data="stats"))
        kb.add(InlineKeyboardButton("?? RESET DATABASE", callback_data="reset_db_confirm"))
        bot.send_message(m.chat.id, f"?? ADMIN PANEL\n\nUsers: {users}\nEarnings: ?{earn}", reply_markup=kb)
    
    @bot.callback_query_handler(func=lambda call: call.data == "reset_db_confirm")
    def reset_confirm_cb(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "Unauthorized!")
            return
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(InlineKeyboardButton("? YES, RESET", callback_data="reset_db_yes"))
        kb.add(InlineKeyboardButton("? CANCEL", callback_data="reset_db_no"))
        bot.edit_message_text("?? *WARNING:* This will delete ALL users, payments, products, and settings. Cannot be undone.\n\nAre you sure?", call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode="Markdown")
        bot.answer_callback_query(call.id)
    
    @bot.callback_query_handler(func=lambda call: call.data == "reset_db_yes")
    def reset_yes_cb(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "Unauthorized!")
            return
        reset_database()
        bot.edit_message_text("? Database has been reset to factory defaults.", call.message.chat.id, call.message.message_id)
        bot.answer_callback_query(call.id)
    
    @bot.callback_query_handler(func=lambda call: call.data == "reset_db_no")
    def reset_no_cb(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "Unauthorized!")
            return
        bot.edit_message_text("? Reset cancelled.", call.message.chat.id, call.message.message_id)
        bot.answer_callback_query(call.id)
    
    # ----- Additional admin handlers (simplified, but functional) -----
    @bot.callback_query_handler(func=lambda call: call.data == "add_prod")
    def add_prod_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send: `Name | Price | Reward`", parse_mode="Markdown")
        bot.register_next_step_handler(call.message, save_product)
    
    def save_product(m):
        if not is_admin(m.from_user.id): return
        try:
            parts = [x.strip() for x in m.text.split("|")]
            name, price, reward = parts[0], int(parts[1]), parts[2]
            db_execute("INSERT INTO products (name, price, reward) VALUES (?,?,?)", (name, price, reward))
            bot.send_message(m.chat.id, f"? Product '{name}' added!")
        except:
            bot.send_message(m.chat.id, "Invalid format: Name | Price | Reward")
    
    @bot.callback_query_handler(func=lambda call: call.data == "del_prod")
    def del_prod_cb(call):
        if not is_admin(call.from_user.id): return
        prods = db_query("SELECT id, name FROM products")
        if not prods:
            bot.send_message(call.message.chat.id, "No products.")
            return
        txt = "Send product ID:\n" + "\n".join(f"ID {p[0]} ? {p[1]}" for p in prods)
        bot.send_message(call.message.chat.id, txt)
        bot.register_next_step_handler(call.message, delete_product)
    
    def delete_product(m):
        if not is_admin(m.from_user.id): return
        try:
            pid = int(m.text.strip())
            p = db_query("SELECT name FROM products WHERE id=?", (pid,))
            if p:
                db_execute("DELETE FROM products WHERE id=?", (pid,))
                bot.send_message(m.chat.id, f"? Deleted {p[0][0]}")
            else:
                bot.send_message(m.chat.id, "ID not found")
        except:
            bot.send_message(m.chat.id, "Send valid ID")
    
    @bot.callback_query_handler(func=lambda call: call.data == "list_prod")
    def list_prod_cb(call):
        if not is_admin(call.from_user.id): return
        prods = db_query("SELECT id, name, price FROM products")
        if not prods:
            bot.send_message(call.message.chat.id, "No products.")
            return
        txt = "?? PRODUCTS\n" + "\n".join(f"ID {p[0]}: {p[1]} - ?{p[2]}" for p in prods)
        bot.send_message(call.message.chat.id, txt)
    
    @bot.callback_query_handler(func=lambda call: call.data == "set_offer")
    def set_offer_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send: `UPI | Amount | Caption`", parse_mode="Markdown")
        bot.register_next_step_handler(call.message, save_offer)
    
    def save_offer(m):
        if not is_admin(m.from_user.id): return
        try:
            parts = [x.strip() for x in m.text.split("|")]
            upi, amount, caption = parts[0], int(parts[1]), parts[2]
            db_execute("UPDATE claim_offers SET active=0")
            db_execute("INSERT INTO claim_offers (upi, amount, caption, active) VALUES (?,?,?,1)", (upi, amount, caption))
            bot.send_message(m.chat.id, f"? Offer set: {upi} ?{amount}")
        except:
            bot.send_message(m.chat.id, "Error! Use: UPI | Amount | Caption")
    
    @bot.callback_query_handler(func=lambda call: call.data == "set_demo")
    def set_demo_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send demo link (e.g., https://t.me/joinchat/xxx)")
        bot.register_next_step_handler(call.message, save_demo)
    
    def save_demo(m):
        if not is_admin(m.from_user.id): return
        link = m.text.strip()
        if "t.me" in link or "http" in link:
            db_execute("UPDATE demo_settings SET link=? WHERE id=1", (link,))
            bot.send_message(m.chat.id, f"? Demo link updated: {link}")
        else:
            bot.send_message(m.chat.id, "Invalid link.")
    
    @bot.callback_query_handler(func=lambda call: call.data == "set_upi")
    def set_upi_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send UPI ID:")
        bot.register_next_step_handler(call.message, save_upi)
    
    def save_upi(m):
        if not is_admin(m.from_user.id): return
        update_setting('upi', m.text.strip())
        bot.send_message(m.chat.id, f"? UPI set to {m.text}")
    
    @bot.callback_query_handler(func=lambda call: call.data == "set_welcome_img")
    def set_welcome_img_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send the photo:")
        bot.register_next_step_handler(call.message, save_welcome_img)
    
    def save_welcome_img(m):
        if not is_admin(m.from_user.id): return
        if m.photo:
            update_setting('welcome_image', m.photo[-1].file_id)
            bot.send_message(m.chat.id, "? Welcome image updated!")
        else:
            bot.send_message(m.chat.id, "Send a PHOTO.")
    
    @bot.callback_query_handler(func=lambda call: call.data == "set_welcome_txt")
    def set_welcome_txt_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send welcome text:")
        bot.register_next_step_handler(call.message, save_welcome_txt)
    
    def save_welcome_txt(m):
        if not is_admin(m.from_user.id): return
        update_setting('welcome_text', m.text)
        bot.send_message(m.chat.id, f"? Welcome text updated!")
    
    @bot.callback_query_handler(func=lambda call: call.data == "set_proof_channel")
    def set_proof_channel_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send channel ID (e.g., -1001234567890):")
        bot.register_next_step_handler(call.message, save_proof_channel)
    
    def save_proof_channel(m):
        if not is_admin(m.from_user.id): return
        channel_id = m.text.strip()
        try:
            bot.send_message(int(channel_id), "?? Proof channel set!")
            update_setting('proof_channel', channel_id)
            bot.send_message(m.chat.id, f"? Proof channel set to `{channel_id}`")
        except:
            bot.send_message(m.chat.id, "Invalid channel ID or bot not admin.")
    
    @bot.callback_query_handler(func=lambda call: call.data == "view_pending")
    def view_pending_cb(call):
        if not is_admin(call.from_user.id): return
        pend = db_query("SELECT id, user_id, product, amount FROM payments WHERE status='pending'")
        if not pend:
            bot.send_message(call.message.chat.id, "? No pending payments.")
            return
        txt = f"? PENDING: {len(pend)}\n" + "\n".join(f"ID {p[0]}: User {p[1]}, {p[2]}, ?{p[3]}" for p in pend)
        bot.send_message(call.message.chat.id, txt)
    
    @bot.callback_query_handler(func=lambda call: call.data == "broadcast")
    def broadcast_cb(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send the message to broadcast (text/photo/video/document):")
        bot.register_next_step_handler(call.message, do_broadcast)
    
    def do_broadcast(m):
        if not is_admin(m.from_user.id): return
        users = db_query("SELECT user_id FROM users")
        if not users:
            bot.send_message(m.chat.id, "No users.")
            return
        sent, fail = 0, 0
        for uid in users:
            try:
                if m.text:
                    bot.send_message(uid[0], f"?? *ANNOUNCEMENT*\n\n{m.text}", parse_mode="Markdown")
                elif m.photo:
                    bot.send_photo(uid[0], m.photo[-1].file_id, caption=f"?? *ANNOUNCEMENT*\n\n{m.caption or ''}", parse_mode="Markdown")
                elif m.video:
                    bot.send_video(uid[0], m.video.file_id, caption=f"?? *ANNOUNCEMENT*\n\n{m.caption or ''}", parse_mode="Markdown")
                elif m.document:
                    bot.send_document(uid[0], m.document.file_id, caption=f"?? *ANNOUNCEMENT*\n\n{m.caption or ''}", parse_mode="Markdown")
                else:
                    bot.send_message(m.chat.id, "Unsupported type.")
                    return
                sent += 1
            except:
                fail += 1
            time.sleep(0.05)
        bot.send_message(m.chat.id, f"? Broadcast complete\n? Sent: {sent}\n? Failed: {fail}")
    
    @bot.callback_query_handler(func=lambda call: call.data == "auto_msg")
    def auto_msg_menu(call):
        if not is_admin(call.from_user.id): return
        msgs = db_query("SELECT id, msg, interval, active FROM auto_msgs ORDER BY id")
        kb = InlineKeyboardMarkup(row_width=1)
        kb.add(InlineKeyboardButton("? ADD AUTO MESSAGE", callback_data="add_auto_msg"))
        for msg in msgs:
            status = "?" if msg[3] else "?"
            kb.add(InlineKeyboardButton(f"{status} ID {msg[0]}: Every {msg[2]}min - {msg[1][:40]}", callback_data=f"edit_auto_msg_{msg[0]}"))
        kb.add(InlineKeyboardButton("?? BACK TO ADMIN", callback_data="back_to_admin"))
        bot.edit_message_text("? *AUTO MESSAGES*", call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode="Markdown")
    
    @bot.callback_query_handler(func=lambda call: call.data == "add_auto_msg")
    def add_auto_msg_prompt(call):
        if not is_admin(call.from_user.id): return
        bot.send_message(call.message.chat.id, "Send: `Message | Minutes`")
        bot.register_next_step_handler(call.message, save_auto_msg)
    
    def save_auto_msg(m):
        if not is_admin(m.from_user.id): return
        try:
            parts = [x.strip() for x in m.text.split("|")]
            msg_text, interval = parts[0], int(parts[1])
            db_execute("INSERT INTO auto_msgs (msg, interval, active) VALUES (?,?,1)", (msg_text, interval))
            bot.send_message(m.chat.id, f"? Auto message added: {msg_text} every {interval}min")
        except:
            bot.send_message(m.chat.id, "Invalid format: Message | Minutes")
    
    @bot.callback_query_handler(func=lambda call: call.data == "stats")
    def stats_cb(call):
        if not is_admin(call.from_user.id): return
        users = db_query("SELECT COUNT(*) FROM users")[0][0]
        prods = db_query("SELECT COUNT(*) FROM products")[0][0]
        earnings = db_query("SELECT SUM(amount) FROM payments WHERE status='approved'")[0][0] or 0
        orders = db_query("SELECT COUNT(*) FROM payments WHERE status='approved'")[0][0]
        pending = db_query("SELECT COUNT(*) FROM payments WHERE status='pending'")[0][0]
        auto_active = db_query("SELECT COUNT(*) FROM auto_msgs WHERE active=1")[0][0]
        txt = f"?? *STATS*\n?? Users: {users}\n?? Products: {prods}\n?? Earnings: ?{earnings}\n? Orders: {orders}\n? Pending: {pending}\n?? Auto Msgs: {auto_active}"
        bot.send_message(call.message.chat.id, txt, parse_mode="Markdown")
    
    @bot.callback_query_handler(func=lambda call: call.data == "back_to_admin")
    def back_to_admin_cb(call):
        admin_panel(call.message)
    
    # Auto message loop
    def auto_msg_loop():
        while True:
            try:
                auto_msgs = db_query("SELECT msg, interval FROM auto_msgs WHERE active=1")
                for msg_text, interval in auto_msgs:
                    users = db_query("SELECT user_id FROM users")
                    for uid in users:
                        try:
                            bot.send_message(uid[0], f"? *AUTO MESSAGE*\n\n{msg_text}", parse_mode="Markdown")
                        except:
                            pass
                        time.sleep(0.1)
                    time.sleep(interval * 60)
            except:
                time.sleep(60)
    
    threading.Thread(target=auto_msg_loop, daemon=True).start()
    
    # Start polling
    print(f"? {name} is live")
    bot.infinity_polling()

# ============================================================
#  RUN ALL 5 BOTS IN SEPARATE THREADS
# ============================================================
if __name__ == "__main__":
    threads = []
    for token, admin_list, name in BOTS_CONFIG:
        t = threading.Thread(target=run_single_bot, args=(token, admin_list, name), daemon=True)
        t.start()
        threads.append(t)
        time.sleep(1)  # delay to avoid flooding console
    
    print(f"?? All {len(BOTS_CONFIG)} bots are running")
    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("Shutting down...")
