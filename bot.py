import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Updater, CommandHandler, CallbackContext, CallbackQueryHandler, MessageHandler, Filters
import sqlite3
import hashlib
import secrets
from flask import Flask, request, jsonify, render_template_string
import threading
import requests
import json
import datetime
import os

# ⚠️ إعدادات البوت - سيتم تغييرها لاحقاً
BOT_TOKEN = "8227291696:AAGOEXO9PGWB3mgU6OrbN5JSet70pqR-iPI"
ADMIN_ID = 7604667042
WEB_SERVER_URL = "https://your-app.onrender.com"  # سيتم تغييره

# إعداد logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

class KingKutaibaBot:
    def __init__(self):
        self.updater = Updater(BOT_TOKEN, use_context=True)
        self.dispatcher = self.updater.dispatcher
        self.setup_database()
        self.setup_handlers()
        
    def setup_database(self):
        """إنشاء قاعدة بيانات للمستخدمين والروابط"""
        self.conn = sqlite3.connect('king_kutaiba.db', check_same_thread=False)
        self.cursor = self.conn.cursor()
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS tracking_links (
                link_id TEXT PRIMARY KEY,
                user_id INTEGER,
                target_name TEXT,
                created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                click_count INTEGER DEFAULT 0,
                is_active BOOLEAN DEFAULT TRUE,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS collected_data (
                data_id INTEGER PRIMARY KEY AUTOINCREMENT,
                link_id TEXT,
                ip_address TEXT,
                user_agent TEXT,
                country TEXT,
                city TEXT,
                device_info TEXT,
                screen_info TEXT,
                location_data TEXT,
                collected_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (link_id) REFERENCES tracking_links (link_id)
            )
        ''')
        
        self.conn.commit()

    def setup_handlers(self):
        """إعداد أوامر البوت"""
        # الأوامر الأساسية
        self.dispatcher.add_handler(CommandHandler("start", self.start_command))
        self.dispatcher.add_handler(CommandHandler("create", self.create_link))
        self.dispatcher.add_handler(CommandHandler("mylinks", self.my_links))
        self.dispatcher.add_handler(CommandHandler("stats", self.show_stats))
        
        # معالجة الرسائل
        self.dispatcher.add_handler(MessageHandler(Filters.text & ~Filters.command, self.handle_message))
        
        # معالجة الردود
        self.dispatcher.add_handler(CallbackQueryHandler(self.button_handler))

    def start_command(self, update: Update, context: CallbackContext):
        """أمر /start"""
        user_id = update.effective_user.id
        username = update.effective_user.username
        
        # إضافة المستخدم للقاعدة
        self.cursor.execute(
            "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
            (user_id, username)
        )
        self.conn.commit()
        
        welcome_text = """
        🏰 **أهلاً بك في King Kutaiba!** 🏰

        🤖 **البوت الأقوى لجمع المعلومات عن طريق الروابط**

        📊 **الميزات المتاحة:**
        • 🌐 إنشاء روابط تتبع فريدة
        • 📍 جمع الموقع والدولة
        • 📱 معلومات الجهاز والمتصفح
        • 🕵️ تتبع النشاط والسلوك
        • 📈 إحصائيات مفصلة

        🚀 **الأوامر:**
        /create - إنشاء رابط تتبع جديد
        /mylinks - عرض روابطك
        /stats - إحصائيات الروابط

        ⚠️ **تحذير: استخدامك لهذا البوت تحت مسؤوليتك الخاصة**
        """
        
        keyboard = [
            [InlineKeyboardButton("🆕 إنشاء رابط", callback_data="create_link")],
            [InlineKeyboardButton("📊 روابطي", callback_data="my_links")],
            [InlineKeyboardButton("ℹ️ المساعدة", callback_data="help")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

    def create_link(self, update: Update, context: CallbackContext):
        """إنشاء رابط تتبع جديد"""
        user_id = update.effective_user.id
        
        # طلب اسم الهدف
        update.message.reply_text(
            "🎯 **أدخل اسم للهدف (مثال: أحمد، جهاز العمل، إلخ):**\n"
            "سيتم استخدام هذا الاسم لتسهيل التعرف على البيانات المجمعة.",
            parse_mode='Markdown'
        )
        
        # حفظ حالة المستخدم
        context.user_data['waiting_for_target_name'] = True

    def handle_message(self, update: Update, context: CallbackContext):
        """معالجة الرسائل النصية"""
        user_id = update.effective_user.id
        text = update.message.text
        
        if context.user_data.get('waiting_for_target_name'):
            # إنشاء الرابط
            link_id = self.generate_link_id()
            target_name = text
            
            # حفظ الرابط في القاعدة
            self.cursor.execute(
                "INSERT INTO tracking_links (link_id, user_id, target_name) VALUES (?, ?, ?)",
                (link_id, user_id, target_name)
            )
            self.conn.commit()
            
            # إنشاء الرابط الكامل
            tracking_url = f"{WEB_SERVER_URL}/track/{link_id}"
            
            # إرسال الرابط للمستخدم
            response_text = f"""
            ✅ **تم إنشاء رابط التتبع بنجاح!**

            🎯 **الهدف:** {target_name}
            🌐 **رابط التتبع:** 
            `{tracking_url}`

            📋 **طريقة الاستخدام:**
            1. أرسل هذا الرابط للهدف
            2. عندما يفتح الرابط، سيتم جمع المعلومات تلقائياً
            3. ستصل البيانات مباشرة إلى هذه المحادثة

            ⚠️ **ملاحظة:** الرابط صالح لمدة 30 يوماً
            """
            
            update.message.reply_text(response_text, parse_mode='Markdown')
            context.user_data['waiting_for_target_name'] = False

    def generate_link_id(self):
        """إنشاء معرف فريد للرابط"""
        return secrets.token_urlsafe(16)

    def button_handler(self, update: Update, context: CallbackContext):
        """معالجة الضغط على الأزرار"""
        query = update.callback_query
        query.answer()
        
        data = query.data
        
        if data == "create_link":
            self.create_link(update, context)
        elif data == "my_links":
            self.show_user_links(update, context)

    def show_user_links(self, update: Update, context: CallbackContext):
        """عرض روابط المستخدم"""
        user_id = update.effective_user.id
        
        self.cursor.execute(
            "SELECT link_id, target_name, created_date, click_count FROM tracking_links WHERE user_id = ? ORDER BY created_date DESC",
            (user_id,)
        )
        links = self.cursor.fetchall()
        
        if not links:
            update.callback_query.message.reply_text("❌ لم تقم بإنشاء أي روابط بعد.")
            return
        
        links_text = "📊 **روابطك النشطة:**\n\n"
        
        for link in links:
            link_id, target_name, created_date, clicks = link
            tracking_url = f"{WEB_SERVER_URL}/track/{link_id}"
            
            links_text += f"🎯 **{target_name}**\n"
            links_text += f"🔗 `{tracking_url}`\n"
            links_text += f"👥 النقرات: {clicks}\n"
            links_text += f"📅 {created_date[:10]}\n\n"
        
        update.callback_query.message.reply_text(links_text, parse_mode='Markdown')

    def start_bot(self):
        """بدء تشغيل البوت"""
        print("🚀 بدء تشغيل King Kutaiba Bot...")
        self.updater.start_polling()
        self.updater.idle()

# تشغيل البوت
if __name__ == "__main__":
    bot = KingKutaibaBot()
    bot.start_bot()
