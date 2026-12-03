import os
from fastapi import FastAPI, Request
from openai import OpenAI
from telegram.ext import ApplicationBuilder
from telegram import Update

# ========== 读取环境变量（不用改这里的名字！） ==========
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_BASE = os.getenv("FOXO_API_BASE")
API_KEY = os.getenv("FOXO_API_KEY")
MODEL = "deepseek-chat"

# 初始化 DeepSeek 客户端
ai_client = OpenAI(
    base_url=API_BASE,
    api_key=API_KEY
)

# FastAPI 服务
app = FastAPI(title="TG DeepSeek Bot")
WEBHOOK_ROUTE = "/webhook"
# Render自带内置变量 RENDER_SERVICE_NAME，自动拼接你的网址，不用手动填域名
WEBHOOK_FULL_URL = f"https://{os.getenv('RENDER_SERVICE_NAME')}.onrender.com{WEBHOOK_ROUTE}"

# TG Bot 实例
tg_bot = ApplicationBuilder().token(BOT_TOKEN).build()


async def msg_handler(update: Update):
    """接收用户消息，调用DeepSeek，返回回答"""
    user_msg = update.effective_message.text
    try:
        result = ai_client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": user_msg}]
        )
        reply_text = result.choices[0].message.content
    except Exception as err:
        reply_text = f"❌ 请求失败：\n{str(err)}"
    await update.effective_message.reply_text(reply_text)


@app.on_event("startup")
async def bot_start():
    """服务启动时初始化机器人+注册webhook"""
    await tg_bot.initialize()
    await tg_bot.bot.set_webhook(url=WEBHOOK_FULL_URL)


@app.post(WEBHOOK_ROUTE)
async def receive_tg_msg(req: Request):
    """TG推送消息的入口"""
    raw = await req.json()
    update_obj = Update.de_json(raw, tg_bot.bot)
    await msg_handler(update_obj)
    return {"ok": True}


@app.get("/")
async def home_page():
    """主页测试，打开链接看是否正常运行"""
    return {"status": "online", "bot": "DeepSeek TG bot"}
