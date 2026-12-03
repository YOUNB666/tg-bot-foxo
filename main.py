import os
from fastapi import FastAPI, Request
from openai import OpenAI
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters
from telegram import Update

app = FastAPI()

# 读取环境变量（Render后台环境变量里填）
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
FOXO_BASE = os.getenv("FOXO_API_BASE")
FOXO_KEY = os.getenv("FOXO_API_KEY")

client = OpenAI(
    api_key=FOXO_KEY,
    base_url=FOXO_BASE
)

# 消息处理逻辑
async def chat_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.effective_message.text
    resp = client.chat.completions.create(
        model="auto",
        messages=[{"role": "user", "content": user_text}]
    )
    reply = resp.choices[0].message.content
    await update.message.reply_text(reply)

# 初始化TG bot
bot_app = ApplicationBuilder().token(BOT_TOKEN).build()
bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_handler))

# webhook接口
@app.post("/webhook")
async def webhook(req: Request):
    data = await req.json()
    update = Update.de_json(data, bot_app.bot)
    await bot_app.process_update(update)
    return {"ok": True}

# 启动时设置webhook
@app.on_event("startup")
async def hook_setup():
    url = "https://tg-bot-foxo.onrender.com/webhook"
    await bot_app.bot.set_webhook(url=url)

@app.get("/")
async def index():
    return {"msg": "FOXO TG bot running"}
