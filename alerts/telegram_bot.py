import os
import logging
from datetime import datetime, time
import httpx
from zoneinfo import ZoneInfo
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_KEY = os.getenv("OPENALGO_API_KEY")
HOST = os.getenv("OPENALGO_HOST", "http://10.10.10.1:5000").rstrip('/')
API_BASE_URL = f"{HOST}/api/v1"

IST = ZoneInfo("Asia/Kolkata")
ALLOWED_CHAT_IDS = os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "").split(",")
ALLOWED_CHAT_IDS = {int(x.strip()) for x in ALLOWED_CHAT_IDS if x.strip()}
seen_trade_ids = set()
_initial_load_done = False

async def oa_post(endpoint: str, payload: dict = None) -> dict:
    if payload is None:
        payload = {}
    payload["apikey"] = API_KEY
    url = f"{API_BASE_URL}/{endpoint}"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload, timeout=10.0)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error calling {endpoint}: {e}")
            return {"status": "error", "message": str(e)}

def extract_data(response: dict):
    """OpenAlgo API responses can be nested."""
    data = response.get("data", [])
    if isinstance(data, dict) and "data" in data:
        data = data.get("data", [])
    return data

async def positions_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    res = await oa_post("positionbook")
    if res.get("status") == "error":
        await update.message.reply_text(f"Error fetching positions: {res.get('message')}")
        return
    
    positions = extract_data(res)
    if not positions:
        await update.message.reply_text("No open positions.")
        return

    msg = "📊 *Open Positions*\n"
    for p in positions:
        symbol = p.get("tradingsymbol", p.get("symbol", "UNKNOWN"))
        qty = p.get("netqty", p.get("quantity", 0))
        pnl = float(p.get("pnl", p.get("realized_pnl", 0) + p.get("unrealized_pnl", 0)))
        msg += f"• {symbol}: {qty} Qty | PnL: ₹{pnl:.2f}\n"
    
    await update.message.reply_text(msg, parse_mode='Markdown')

async def funds_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    res = await oa_post("funds")
    if res.get("status") == "error":
        await update.message.reply_text(f"Error fetching funds: {res.get('message')}")
        return
        
    data = extract_data(res)
    msg = f"💰 *Funds*\n```json\n{data}\n```"
    await update.message.reply_text(msg, parse_mode='Markdown')

async def orders_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    res = await oa_post("orderbook")
    orders = extract_data(res)
    if not orders:
        await update.message.reply_text("No orders found.")
        return
    
    msg = "📋 *Recent Orders*\n"
    for o in orders[:15]:
        symbol = o.get("tradingsymbol", "UNKNOWN")
        status = o.get("status", "UNKNOWN")
        side = o.get("transaction_type", "UNKNOWN")
        msg += f"• {side} {symbol} - {status}\n"
    await update.message.reply_text(msg, parse_mode='Markdown')

async def killswitch_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if ALLOWED_CHAT_IDS and update.message.chat_id not in ALLOWED_CHAT_IDS:
        await update.message.reply_text("Unauthorized. Your chat ID is not allowed to use killswitch.")
        logger.warning("Unauthorized killswitch attempt from chat_id=%s", update.message.chat_id)
        return
    await update.message.reply_text("🛑 *KILLSWITCH ACTIVATED*\nCancelling all orders...", parse_mode='Markdown')
    res_cancel = await oa_post("cancelallorder")
    await update.message.reply_text(f"Cancel All Orders Result:\n```json\n{res_cancel}\n```", parse_mode='Markdown')
    
    await update.message.reply_text("Closing all positions...", parse_mode='Markdown')
    res_close = await oa_post("closeposition")
    await update.message.reply_text(f"Close Positions Result:\n```json\n{res_close}\n```", parse_mode='Markdown')

async def pnl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    res = await oa_post("positionbook")
    positions = extract_data(res)
    
    total_realized = 0.0
    total_unrealized = 0.0
    total_pnl = 0.0
    
    if positions:
        for p in positions:
            r = float(p.get("realized_pnl", p.get("rpnl", 0)))
            u = float(p.get("unrealized_pnl", p.get("urmtom", 0)))
            t = float(p.get("pnl", p.get("m2m", r + u)))
            total_realized += r
            total_unrealized += u
            total_pnl += t

    msg = (f"💵 *Today's P&L*\n"
           f"Realized: ₹{total_realized:.2f}\n"
           f"Unrealized: ₹{total_unrealized:.2f}\n"
           f"**Total: ₹{total_pnl:.2f}**")
           
    await update.message.reply_text(msg, parse_mode='Markdown')

async def poll_trades(context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now(IST)
    market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
    
    if now < market_open or now > market_close:
        return
        
    res = await oa_post("tradebook")
    trades = extract_data(res)
    
    if not trades:
        return
        
    global _initial_load_done
    new_trades = []
    for t in trades:
        t_id = t.get("trade_id", t.get("order_id", str(t)))
        if t_id and t_id not in seen_trade_ids:
            seen_trade_ids.add(t_id)
            # Only notify after the initial load is complete (don't spam on startup)
            if _initial_load_done:
                new_trades.append(t)
    if not _initial_load_done:
        _initial_load_done = True
            
    if new_trades and context.job.chat_id:
        for nt in new_trades:
            symbol = nt.get("tradingsymbol", "UNKNOWN")
            qty = nt.get("quantity", 0)
            price = nt.get("average_price", nt.get("price", 0))
            side = nt.get("transaction_type", "UNKNOWN")
            msg = f"⚡ *TRADE FILLED*\n{side} {qty} {symbol} @ ₹{price}"
            await context.bot.send_message(chat_id=context.job.chat_id, text=msg, parse_mode='Markdown')

async def send_daily_summary(context: ContextTypes.DEFAULT_TYPE):
    res = await oa_post("positionbook")
    positions = extract_data(res)
        
    total_pnl = sum(float(p.get("pnl", p.get("m2m", 0))) for p in positions) if positions else 0.0
    
    msg = f"🌅 *Daily Summary (4:00 PM)*\nTotal P&L: ₹{total_pnl:.2f}\nMarket Closed."
    if context.job.chat_id:
         await context.bot.send_message(chat_id=context.job.chat_id, text=msg, parse_mode='Markdown')

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    await update.message.reply_text("KalamIQ Bot started! Send /help for commands. I will monitor trades and send alerts here.")
    
    for job in context.job_queue.jobs():
        job.schedule_removal()
        
    context.job_queue.run_repeating(poll_trades, interval=30, first=5, chat_id=chat_id, name="poll_trades")
    
    summary_time = time(hour=16, minute=0, tzinfo=IST)
    context.job_queue.run_daily(send_daily_summary, summary_time, chat_id=chat_id, name="daily_summary")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = """
🤖 *KalamIQ Trade Monitor*
/positions - View open positions
/funds - View available funds
/orders - View recent orders
/pnl - View today's P&L
/killswitch - Cancel orders & close positions
/start - Subscribe to trade alerts
"""
    await update.message.reply_text(msg, parse_mode='Markdown')

def main():
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        return
    if not API_KEY:
        logger.warning("OPENALGO_API_KEY not set! API calls will fail.")
        
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("positions", positions_command))
    app.add_handler(CommandHandler("funds", funds_command))
    app.add_handler(CommandHandler("orders", orders_command))
    app.add_handler(CommandHandler("killswitch", killswitch_command))
    app.add_handler(CommandHandler("pnl", pnl_command))
    
    logger.info("Starting Telegram Bot...")
    app.run_polling()

if __name__ == "__main__":
    main()
