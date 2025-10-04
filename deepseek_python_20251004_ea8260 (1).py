import asyncio
import logging
import sqlite3
import random
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler, MessageHandler, filters

# ==================== 🔧 إعدادات المستخدم 🔧 ====================
TELEGRAM_BOT_TOKEN = "5154337552:AAF8rn1x38bNUS00iSd_eb5OueC8YgJIiyQ"
# ==================== 🔧 نهاية الإعدادات 🔧 ====================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BasketballNFTBot:
    def __init__(self):
        self.db_conn = sqlite3.connect('basketball_bot.db', check_same_thread=False)
        self.init_db()
    
    def init_db(self):
        cursor = self.db_conn.cursor()
        
        # جدول المستخدمين
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                stars INTEGER DEFAULT 0,
                free_throws INTEGER DEFAULT 2,
                total_throws INTEGER DEFAULT 0,
                successful_throws INTEGER DEFAULT 0,
                joined_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_throw TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # جدول NFT
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS nft_collection (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                nft_type TEXT,
                nft_rarity TEXT,
                nft_image TEXT,
                acquired_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_special BOOLEAN DEFAULT FALSE
            )
        ''')
        
        # جدول الإحالات
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referrer_id INTEGER,
                referred_id INTEGER,
                bonus_claimed BOOLEAN DEFAULT FALSE,
                referral_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.db_conn.commit()
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """بدء البوت"""
        user = update.effective_user
        
        # حفظ بيانات المستخدم
        self.save_user(user)
        
        # عرض القائمة الرئيسية
        await self.show_main_menu(update, user)
    
    def save_user(self, user):
        """حفظ بيانات المستخدم"""
        cursor = self.db_conn.cursor()
        cursor.execute('''
            INSERT OR IGNORE INTO users (user_id, username, first_name) 
            VALUES (?, ?, ?)
        ''', (user.id, user.username, user.first_name))
        self.db_conn.commit()
    
    async def show_main_menu(self, update: Update, user):
        """عرض القائمة الرئيسية"""
        user_data = self.get_user_data(user.id)
        
        # بناء واجهة اللعبة
        text = f"""
🏀 **كرة السلة - NFT Collection**

🎯 **الرصيد: {user_data['stars']} نجمة**
🔄 **الرميات المجانية: {user_data['free_throws']}**

⚡ **رميات مجانية:**
2 رمية • +24 ⭐ لكل صديق

🎮 **مستويات الرمية:**
• 8 كرات · 1 ⭐ 🏀🏀🏀
• 6 كرات · 5 ⭐ 🏀🏀🏀  
• 5 كرات · 15 ⭐ 🏀🏀🏀
• 4 كرات · 30 ⭐ 🏀🏀🏀
• 3 كرات · 100 ⭐ 🏀🏀🏀
• 2 كرة · 200 ⭐ 🏀🏀🏀

🏆 **مجموعة NFT**
اكتشف الكؤوس النادرة!
        """
        
        keyboard = [
            [InlineKeyboardButton("🎯 الرمية المجانية", callback_data="free_throw")],
            [InlineKeyboardButton("⭐ شراء نجوم", callback_data="buy_stars")],
            [InlineKeyboardButton("👥 دعوة الأصدقاء", callback_data="invite_friends")],
            [InlineKeyboardButton("🏆 مجموعتي NFT", callback_data="my_nft")],
            [InlineKeyboardButton("📊 الإحصائيات", callback_data="stats")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        if update.callback_query:
            await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')
        else:
            await update.message.reply_text(text, reply_markup=reply_markup, parse_mode='Markdown')
    
    def get_user_data(self, user_id):
        """الحصول على بيانات المستخدم"""
        cursor = self.db_conn.cursor()
        cursor.execute('SELECT stars, free_throws, total_throws, successful_throws FROM users WHERE user_id = ?', (user_id,))
        result = cursor.fetchone()
        
        return {
            'stars': result[0] if result else 0,
            'free_throws': result[1] if result else 2,
            'total_throws': result[2] if result else 0,
            'successful_throws': result[3] if result else 0
        }
    
    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """معالجة الأزرار"""
        query = update.callback_query
        await query.answer()
        
        user = query.from_user
        data = query.data
        
        if data == "free_throw":
            await self.handle_free_throw(query, user)
        elif data == "buy_stars":
            await self.show_buy_stars(query)
        elif data == "invite_friends":
            await self.show_invite_friends(query, user)
        elif data == "my_nft":
            await self.show_my_nft(query, user)
        elif data == "stats":
            await self.show_stats(query, user)
        elif data == "back_to_menu":
            await self.show_main_menu(update, user)
        elif data.startswith("throw_"):
            await self.process_throw(query, user, data)
    
    async def handle_free_throw(self, query, user):
        """معالجة الرمية المجانية"""
        user_data = self.get_user_data(user.id)
        
        if user_data['free_throws'] <= 0:
            await query.edit_message_text(
                "❌ لا توجد رميات مجانية متاحة!\n\n"
                "🔄 سيتم تجديد الرميات بعد 24 ساعة\n"
                "⭐ أو يمكنك شراء نجوم للاستمرار في اللعب",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("⭐ شراء نجوم", callback_data="buy_stars")],
                    [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="back_to_menu")]
                ])
            )
            return
        
        # عرض خيارات الرمية
        text = "🎯 **اختر مستوى الصعوبة:**\n\n"
        levels = [
            ("8 كرات", 1, "throw_8"),
            ("6 كرات", 5, "throw_6"), 
            ("5 كرات", 15, "throw_5"),
            ("4 كرات", 30, "throw_4"),
            ("3 كرات", 100, "throw_3"),
            ("كرتان", 200, "throw_2")
        ]
        
        keyboard = []
        for level_name, stars, callback in levels:
            keyboard.append([InlineKeyboardButton(f"{level_name} · {stars} ⭐", callback_data=callback)])
        
        keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back_to_menu")])
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def process_throw(self, query, user, data):
        """معالجة الرمية"""
        level_map = {
            "throw_8": (8, 1, 0.8),   # 8 كرات، 1 نجمة، نسبة نجاح 80%
            "throw_6": (6, 5, 0.7),   # 6 كرات، 5 نجوم، نسبة نجاح 70%
            "throw_5": (5, 15, 0.6),  # 5 كرات، 15 نجمة، نسبة نجاح 60%
            "throw_4": (4, 30, 0.5),  # 4 كرات، 30 نجمة، نسبة نجاح 50%
            "throw_3": (3, 100, 0.3), # 3 كرات، 100 نجمة، نسبة نجاح 30%
            "throw_2": (2, 200, 0.2)  # كرتان، 200 نجمة، نسبة نجاح 20%
        }
        
        balls, stars, success_rate = level_map[data]
        
        # التحقق من الرميات المجانية
        user_data = self.get_user_data(user.id)
        if user_data['free_throws'] <= 0:
            await query.answer("❌ لا توجد رميات مجانية!", show_alert=True)
            return
        
        # محاكاة الرمية
        success = random.random() < success_rate
        success_count = sum(1 for _ in range(balls) if random.random() < success_rate)
        
        # تحديث بيانات المستخدم
        cursor = self.db_conn.cursor()
        
        if success_count > 0:
            # نجح في بعض الرميات
            earned_stars = stars * success_count // balls
            cursor.execute('''
                UPDATE users SET 
                stars = stars + ?,
                free_throws = free_throws - 1,
                total_throws = total_throws + ?,
                successful_throws = successful_throws + ?,
                last_throw = CURRENT_TIMESTAMP
                WHERE user_id = ?
            ''', (earned_stars, balls, success_count, user.id))
            
            # فرصة الحصول على NFT
            nft_earned = await self.check_nft_drop(user.id, success_count)
            
            result_text = f"""
✅ **نجاح!**

🎯 نجحت في {success_count} من أصل {balls} رمية
⭐ ربحت: {earned_stars} نجمة
💰 رصيدك الجديد: {user_data['stars'] + earned_stars} نجمة

{"🎁 **مبروك! حصلت على NFT جديد!**" if nft_earned else ""}
            """
        else:
            # فشل في جميع الرميات
            cursor.execute('''
                UPDATE users SET 
                free_throws = free_throws - 1,
                total_throws = total_throws + ?,
                last_throw = CURRENT_TIMESTAMP
                WHERE user_id = ?
            ''', (balls, user.id))
            
            result_text = f"""
❌ **لم تنجح أي رمية**

🎯 حاولت {balls} رمية
💡 حاول مرة أخرى!

🔄 الرميات المتبقية: {user_data['free_throws'] - 1}
            """
        
        self.db_conn.commit()
        
        keyboard = [
            [InlineKeyboardButton("🎯 رمية أخرى", callback_data="free_throw")],
            [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="back_to_menu")]
        ]
        
        await query.edit_message_text(
            result_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def check_nft_drop(self, user_id, success_count):
        """التحقق من حصول المستخدم على NFT"""
        if success_count >= 3 and random.random() < 0.1:  # 10% فرصة للحصول على NFT
            nft_types = ["كأس برونزي", "كأس فضي", "كأس ذهبي", "كأس ماسي"]
            nft_rarities = ["نادر", "نادر جداً", "أسطوري", "أسطوري نادر"]
            
            nft_type = random.choice(nft_types)
            nft_rarity = random.choice(nft_rarities)
            
            cursor = self.db_conn.cursor()
            cursor.execute('''
                INSERT INTO nft_collection (user_id, nft_type, nft_rarity)
                VALUES (?, ?, ?)
            ''', (user_id, nft_type, nft_rarity))
            
            self.db_conn.commit()
            return True
        return False
    
    async def show_buy_stars(self, query):
        """عرض خيارات شراء النجوم"""
        text = """
⭐ **شراء النجوم**

اختر عدد النجوم التي تريد شراءها:

💎 **الباقات المتاحة:**
• 100 نجمة - 1$
• 500 نجمة - 4$ (توفير 20%)
• 1000 نجمة - 7$ (توفير 30%)
• 5000 نجمة - 30$ (توفير 40%)

🔔 **لشراء النجوم، راسل الدعم الفني:**
@SupportBot
        """
        
        keyboard = [
            [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="back_to_menu")]
        ]
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def show_invite_friends(self, query, user):
        """عرض نظام الإحالات"""
        referral_link = f"https://t.me/{context.bot.username}?start={user.id}"
        
        text = f"""
👥 **دعوة الأصدقاء**

📧 **رابط الدعوة:**
`{referral_link}`

🎁 **المكافآت:**
• +24 ⭐ لكل صديق يدخل عبر رابطك
• +100 ⭐ عند وصول 5 أصدقاء
• NFT خاص عند وصول 10 أصدقاء

📊 **عدد الأصدقاء المدعوين: 0**

🚀 **انسخ الرابط وأرسله لأصدقائك!**
        """
        
        keyboard = [
            [InlineKeyboardButton("📤 مشاركة الرابط", url=f"https://t.me/share/url?url={referral_link}")],
            [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="back_to_menu")]
        ]
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def show_my_nft(self, query, user):
        """عرض مجموعة NFT الخاصة بالمستخدم"""
        cursor = self.db_conn.cursor()
        cursor.execute('SELECT nft_type, nft_rarity, acquired_date FROM nft_collection WHERE user_id = ? ORDER BY acquired_date DESC', (user.id,))
        nfts = cursor.fetchall()
        
        if not nfts:
            text = """
🏆 **مجموعة NFT**

❌ **لا تمتلك أي NFT حتى الآن**

💡 **كيفية الحصول على NFT:**
• أحرز نتائج جيدة في الرميات
• ادعُ أصدقاء جدد
• احصل على كؤوس نادرة

🎯 **استمر في اللعب لاكتشاف NFT نادر!**
            """
        else:
            text = "🏆 **مجموعة NFT الخاصة بك:**\n\n"
            for i, (nft_type, nft_rarity, date) in enumerate(nfts, 1):
                text += f"{i}. **{nft_type}** - {nft_rarity}\n"
        
        keyboard = [
            [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="back_to_menu")]
        ]
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def show_stats(self, query, user):
        """عرض إحصائيات المستخدم"""
        user_data = self.get_user_data(user.id)
        
        cursor = self.db_conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM nft_collection WHERE user_id = ?', (user.id,))
        nft_count = cursor.fetchone()[0]
        
        text = f"""
📊 **إحصائياتك**

👤 **المستخدم:** {user.first_name}
⭐ **النجوم:** {user_data['stars']}
🎯 **إجمالي الرميات:** {user_data['total_throws']}
✅ **الرميات الناجحة:** {user_data['successful_throws']}
📈 **نسبة النجاح:** {round((user_data['successful_throws']/user_data['total_throws'])*100, 1) if user_data['total_throws'] > 0 else 0}%
🏆 **عدد NFT:** {nft_count}
        """
        
        keyboard = [
            [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="back_to_menu")]
        ]
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )

def main():
    """الدالة الرئيسية"""
    if TELEGRAM_BOT_TOKEN == "ضع_توكن_البوت_هنا":
        print("❌ يرجى إضافة توكن البوت")
        return
    
    bot = BasketballNFTBot()
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # إضافة handlers
    application.add_handler(CommandHandler("start", bot.start_command))
    application.add_handler(CallbackQueryHandler(bot.handle_callback))
    
    print("✅ تم تشغيل بوت كرة السلة بنجاح!")
    application.run_polling()

if __name__ == "__main__":
    main()
