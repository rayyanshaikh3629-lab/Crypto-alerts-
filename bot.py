 
import requests
import threading
import time
import sqlite3
import json
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, CallbackQueryHandler

# --------------------
# CONFIG
# --------------------
TOKEN = "8106519244:AAHDzmf1JBYQJYnVYiBL_t4RA-K72x0WSHE"
ADMIN_ID = "987654321"  # Your Telegram ID for payments

# Database setup
def init_db():
    conn = sqlite3.connect('crypto_bot.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY, is_premium INTEGER, premium_until TEXT, alerts TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS payments
                 (user_id INTEGER, amount REAL, currency TEXT, status TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

init_db()

# --------------------
# HELPER FUNCTIONS
# --------------------
def get_user_data(user_id):
    conn = sqlite3.connect('crypto_bot.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = c.fetchone()
    conn.close()
    
    if user:
        return {
            'user_id': user[0],
            'is_premium': bool(user[1]),
            'premium_until': user[2],
            'alerts': json.loads(user[3]) if user[3] else []
        }
    return None

def save_user_data(user_data):
    conn = sqlite3.connect('crypto_bot.db')
    c = conn.cursor()
    c.execute('''INSERT OR REPLACE INTO users 
                 (user_id, is_premium, premium_until, alerts) 
                 VALUES (?, ?, ?, ?)''',
              (user_data['user_id'], int(user_data['is_premium']), 
               user_data['premium_until'], json.dumps(user_data['alerts'])))
    conn.commit()
    conn.close()

def is_premium(user_id):
    user_data = get_user_data(user_id)
    if user_data and user_data['is_premium']:
        if user_data['premium_until']:
            premium_until = datetime.fromisoformat(user_data['premium_until'])
            if premium_until > datetime.now():
                return True
        # Auto remove expired premium
        user_data['is_premium'] = False
        user_data['premium_until'] = None
        save_user_data(user_data)
    return False

def get_price(symbol):
    """Fetch live price from Binance"""
    try:
        url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol.upper()}USDT"
        response = requests.get(url, timeout=5).json()
        return float(response.get("price", 0))
    except:
        return 0

def get_multiple_prices(symbols):
    """Fetch multiple prices at once"""
    prices = {}
    for symbol in symbols:
        prices[symbol] = get_price(symbol)
    return prices

def get_market_stats(symbol):
    """Get market statistics"""
    try:
        url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol.upper()}USDT"
        response = requests.get(url, timeout=5).json()
        return {
            'price': float(response.get('lastPrice', 0)),
            'change': float(response.get('priceChange', 0)),
            'change_percent': float(response.get('priceChangePercent', 0)),
            'high': float(response.get('highPrice', 0)),
            'low': float(response.get('lowPrice', 0)),
            'volume': float(response.get('volume', 0))
        }
    except:
        return None

# --------------------
# FREE FEATURES (4)
# --------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_data = get_user_data(user_id)
    if not user_data:
        user_data = {
            'user_id': user_id,
            'is_premium': False,
            'premium_until': None,
            'alerts': []
        }
        save_user_data(user_data)
    
    keyboard = [
        [InlineKeyboardButton("💰 Buy Premium", callback_data="buy_premium")],
        [InlineKeyboardButton("📊 Free Features", callback_data="free_features"),
         InlineKeyboardButton("⭐ Premium Features", callback_data="premium_features")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"👋 Welcome to Crypto Bot!\n"
        f"🆔 Your ID: {user_id}\n"
        f"⭐ Premium: {'✅ Active' if is_premium(user_id) else '❌ Inactive'}\n\n"
        "Use /help to see all commands",
        reply_markup=reply_markup
    )

async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free Feature 1: Check single price"""
    symbol = context.args[0] if context.args else "BTC"
    price_val = get_price(symbol)
    await update.message.reply_text(f"💰 {symbol.upper()} Price: ${price_val:,.2f}")

async def market_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free Feature 2: Market statistics"""
    symbol = context.args[0] if context.args else "BTC"
    stats = get_market_stats(symbol)
    
    if stats:
        message = (
            f"📊 {symbol.upper()} Market Stats:\n"
            f"💰 Price: ${stats['price']:,.2f}\n"
            f"📈 24h Change: ${stats['change']:,.2f} ({stats['change_percent']:.2f}%)\n"
            f"⬆️ 24h High: ${stats['high']:,.2f}\n"
            f"⬇️ 24h Low: ${stats['low']:,.2f}\n"
            f"📦 24h Volume: {stats['volume']:,.0f}"
        )
    else:
        message = "❌ Error fetching market data"
    await update.message.reply_text(message)

async def top_coins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free Feature 3: Top cryptocurrencies"""
    top_symbols = ['BTC', 'ETH', 'BNB', 'ADA', 'DOT', 'LTC', 'LINK', 'BCH']
    prices = get_multiple_prices(top_symbols)
    
    message = "🏆 Top Cryptocurrencies:\n"
    for symbol, price in prices.items():
        message += f"• {symbol}: ${price:,.2f}\n"
    
    await update.message.reply_text(message)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free Feature 4: Help command"""
    message = (
        "🤖 *Crypto Bot Commands*\n\n"
        "*FREE FEATURES:*\n"
        "• /start - Start bot & check status\n"
        "• /price [SYMBOL] - Check price\n"
        "• /stats [SYMBOL] - Market statistics\n"
        "• /top - Top cryptocurrencies\n"
        "• /help - This help message\n\n"
        "*PREMIUM FEATURES:*\n"
        "• /alert SYMBOL PRICE - Set price alert\n"
        "• /myalerts - View your alerts\n"
        "• /removealert SYMBOL - Remove alert\n"
        "• /multiple SYM1 PRICE1 SYM2 PRICE2 - Multiple alerts\n\n"
        "💎 /buypremium - Get premium features"
    )
    await update.message.reply_text(message, parse_mode='Markdown')

# --------------------
# PREMIUM FEATURES (4)
# --------------------
async def alert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Premium Feature 1: Set price alert"""
    user_id = update.effective_user.id
    
    if not is_premium(user_id):
        await update.message.reply_text(
            "❌ Premium feature! Use /buypremium to unlock alerts and more!"
        )
        return

    if len(context.args) != 2:
        await update.message.reply_text("Usage: /alert SYMBOL PRICE\nExample: /alert BTC 50000")
        return

    symbol = context.args[0].upper()
    try:
        target = float(context.args[1])
    except:
        await update.message.reply_text("Please enter a valid price number.")
        return

    user_data = get_user_data(user_id)
    user_data['alerts'].append({'symbol': symbol, 'target': target, 'active': True})
    save_user_data(user_data)
    
    await update.message.reply_text(f"✅ Alert set! I'll notify when {symbol} reaches ${target:,.2f}")

async def myalerts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Premium Feature 2: View alerts"""
    user_id = update.effective_user.id
    
    if not is_premium(user_id):
        await update.message.reply_text("❌ Premium feature! Use /buypremium to unlock.")
        return

    user_data = get_user_data(user_id)
    alerts = user_data['alerts']
    
    if not alerts:
        await update.message.reply_text("📭 You have no active alerts.")
        return
    
    message = "🔔 Your Active Alerts:\n"
    for i, alert in enumerate(alerts, 1):
        if alert['active']:
            current_price = get_price(alert['symbol'])
            message += f"{i}. {alert['symbol']} - Target: ${alert['target']:,.2f} (Current: ${current_price:,.2f})\n"
    
    await update.message.reply_text(message)

async def removealert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Premium Feature 3: Remove alert"""
    user_id = update.effective_user.id
    
    if not is_premium(user_id):
        await update.message.reply_text("❌ Premium feature! Use /buypremium to unlock.")
        return

    if not context.args:
        await update.message.reply_text("Usage: /removealert SYMBOL\nExample: /removealert BTC")
        return

    symbol = context.args[0].upper()
    user_data = get_user_data(user_id)
    
    # Remove alerts for this symbol
    user_data['alerts'] = [alert for alert in user_data['alerts'] if alert['symbol'] != symbol]
    save_user_data(user_data)
    
    await update.message.reply_text(f"✅ Removed all alerts for {symbol}")

async def multiple(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Premium Feature 4: Set multiple alerts"""
    user_id = update.effective_user.id
    
    if not is_premium(user_id):
        await update.message.reply_text("❌ Premium feature! Use /buypremium to unlock.")
        return

    if len(context.args) % 2 != 0 or len(context.args) == 0:
        await update.message.reply_text("Usage: /multiple SYM1 PRICE1 SYM2 PRICE2...\nExample: /multiple BTC 50000 ETH 3000")
        return

    user_data = get_user_data(user_id)
    alerts_added = 0
    
    for i in range(0, len(context.args), 2):
        symbol = context.args[i].upper()
        try:
            target = float(context.args[i+1])
            user_data['alerts'].append({'symbol': symbol, 'target': target, 'active': True})
            alerts_added += 1
        except:
            continue
    
    save_user_data(user_data)
    await update.message.reply_text(f"✅ Added {alerts_added} alerts successfully!")

# --------------------
# PAYMENT SYSTEM
# --------------------
async def buypremium(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Buy premium subscription"""
    keyboard = [
        [InlineKeyboardButton("1 Month - $10", callback_data="premium_1")],
        [InlineKeyboardButton("3 Months - $25", callback_data="premium_3")],
        [InlineKeyboardButton("1 Year - $80", callback_data="premium_12")],
        [InlineKeyboardButton("Cancel", callback_data="cancel")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "💎 *Premium Subscription Plans*\n\n"
        "• 1 Month: $10\n"
        "• 3 Months: $25 (Save $5)\n" 
        "• 1 Year: $80 (Save $40)\n\n"
        "⭐ *Premium Features:*\n"
        "• Price alerts with notifications\n"
        "• Multiple alerts at once\n"
        "• Alert management\n"
        "• Priority support\n\n"
        "Select your plan:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def handle_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle payment callback queries"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    if query.data == "cancel":
        await query.edit_message_text("❌ Payment cancelled.")
        return
    
    if query.data.startswith("premium_"):
        months = int(query.data.split("_")[1])
        prices = {1: 10, 3: 25, 12: 80}
        amount = prices[months]
        
        # In a real implementation, you would integrate with payment gateway
        # For demo, we'll simulate payment
        keyboard = [
            [InlineKeyboardButton("✅ Confirm Payment", callback_data=f"confirm_{months}")],
            [InlineKeyboardButton("❌ Cancel", callback_data="cancel")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            f"💳 *Payment Details*\n\n"
            f"Plan: {months} Month{'s' if months > 1 else ''}\n"
            f"Amount: ${amount}\n"
            f"User ID: {user_id}\n\n"
            f"Please send ${amount} to our payment address and click confirm.\n"
            f"*Demo Mode:* Click 'Confirm Payment' to activate premium.",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    elif query.data.startswith("confirm_"):
        months = int(query.data.split("_")[1])
        user_data = get_user_data(user_id)
        
        # Activate premium
        premium_until = datetime.now() + timedelta(days=30*months)
        user_data['is_premium'] = True
        user_data['premium_until'] = premium_until.isoformat()
        save_user_data(user_data)
        
        # Save payment record
        conn = sqlite3.connect('crypto_bot.db')
        c = conn.cursor()
        c.execute("INSERT INTO payments (user_id, amount, currency, status, timestamp) VALUES (?, ?, ?, ?, ?)",
                 (user_id, amount, 'USD', 'completed', datetime.now().isoformat()))
        conn.commit()
        conn.close()
        
        await query.edit_message_text(
            f"🎉 *Premium Activated!*\n\n"
            f"⭐ You now have premium access for {months} month{'s' if months > 1 else ''}!\n"
            f"Valid until: {premium_until.strftime('%Y-%m-%d %H:%M')}\n\n"
            f"Now you can use:\n"
            f"• /alert - Set price alerts\n"
            f"• /myalerts - Manage alerts\n"
            f"• /multiple - Set multiple alerts\n"
            f"• /removealert - Remove alerts",
            parse_mode='Markdown'
        )
    
    elif query.data == "free_features":
        await query.edit_message_text(
            "🆓 *Free Features:*\n\n"
            "• /price - Check cryptocurrency prices\n"
            "• /stats - Market statistics\n" 
            "• /top - Top cryptocurrencies\n"
            "• /help - Help message\n\n"
            "💎 Use /buypremium to unlock premium features!",
            parse_mode='Markdown'
        )
    
    elif query.data == "premium_features":
        await query.edit_message_text(
            "⭐ *Premium Features:*\n\n"
            "• /alert - Set price alerts with notifications\n"
            "• /myalerts - View and manage your alerts\n"
            "• /removealert - Remove specific alerts\n"
            "• /multiple - Set multiple alerts at once\n\n"
            "💎 Use /buypremium to get access!",
            parse_mode='Markdown'
        )

# --------------------
# AUTOMATED ALERT SYSTEM
# --------------------
def check_alerts_continuously(app):
    """Background thread to check alerts automatically"""
    while True:
        try:
            # Get all users from database
            conn = sqlite3.connect('crypto_bot.db')
            c = conn.cursor()
            c.execute("SELECT user_id, alerts FROM users")
            users = c.fetchall()
            conn.close()
            
            for user_id, alerts_json in users:
                if alerts_json:
                    alerts = json.loads(alerts_json)
                    for alert in alerts.copy():
                        if alert['active']:
                            symbol = alert['symbol']
                            target = alert['target']
                            current_price = get_price(symbol)
                            
                            if current_price >= target:
                                # Send alert
                                async def send_alert():
                                    try:
                                        await app.bot.send_message(
                                            chat_id=user_id,
                                            text=f"🚨 *PRICE ALERT!*\n\n{symbol} has reached ${current_price:,.2f}\nTarget: ${target:,.2f}",
                                            parse_mode='Markdown'
                                        )
                                    except:
                                        pass  # User might have blocked bot
                                
                                app.create_task(send_alert())
                                
                                # Deactivate alert
                                alert['active'] = False
                    
                    # Save updated alerts
                    user_data = get_user_data(user_id)
                    if user_data:
                        user_data['alerts'] = alerts
                        save_user_data(user_data)
                        
        except Exception as e:
            print(f"Alert checking error: {e}")
        
        time.sleep(30)  # Check every 30 seconds

# --------------------
# MAIN FUNCTION
# --------------------
def main():
    app = ApplicationBuilder().token(TOKEN).build()

    # Free features
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("stats", market_stats))
    app.add_handler(CommandHandler("top", top_coins))
    app.add_handler(CommandHandler("help", help_command))

    # Premium features  
    app.add_handler(CommandHandler("alert", alert))
    app.add_handler(CommandHandler("myalerts", myalerts))
    app.add_handler(CommandHandler("removealert", removealert))
    app.add_handler(CommandHandler("multiple", multiple))
    
    # Payment system
    app.add_handler(CommandHandler("buypremium", buypremium))
    app.add_handler(CallbackQueryHandler(handle_payment_callback))

    # Start automated alert checking
    alert_thread = threading.Thread(target=check_alerts_continuously, args=(app,), daemon=True)
    alert_thread.start()

    print("🤖 Crypto Bot Started - Running 24/7 with Automation!")
    app.run_polling()

if __name__ == "__main__":
    main()
