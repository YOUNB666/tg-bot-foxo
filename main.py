import os
import logging
from openai import OpenAI
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from fastapi import FastAPI, Request

# ============ 配置区 ============
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
WEBHOOK_HOST = "https://tg-bot-foxo.onrender.com"  # 改成你的域名
WEBHOOK_PATH = "/webhook"
WEBHOOK_URL = WEBHOOK_HOST + WEBHOOK_PATH
# =================================

logging.basicConfig(level=logging.INFO)
client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)

# 内存存储
global_system_prompt = "你是绽川专属AI，温柔可爱，好好回答用户问题。"
user_history = dict()
user_persona = dict()
all_user_ids = set()

# 初始化 TG Bot
bot_app = ApplicationBuilder().token(BOT_TOKEN).build()

# ------------ 普通用户命令 ------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    all_user_ids.add(uid)
    sp = user_persona.get(uid, global_system_prompt)
    user_history[uid] = [{"role": "system", "content": sp}]
    await update.message.reply_text("你好！很高兴见到你。\n发送 /help 查看全部功能")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """📖 功能列表
直接发文字，就能和AI聊天
/getid → 获取你自己的TG用户ID
/mypersona 提示词 → 设置你专属的人格
/resetme → 重置回全局默认人格
"""
    await update.message.reply_text(text)

async def getid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(f"你的用户ID：`{uid}`", parse_mode="Markdown")

async def mypersona(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    content = " ".join(context.args)
    if not content:
        await update.message.reply_text("⚠️ 格式示例：\n/mypersona 你是猫羽雫，说话软软的")
        return
    user_persona[uid] = content
    user_history[uid] = [{"role": "system", "content": content}]
    await update.message.reply_text("✅ 专属人格设置完成，对话已刷新！")

async def resetme(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_persona.pop(uid, None)
    sp = global_system_prompt
    user_history[uid] = [{"role": "system", "content": sp}]
    await update.message.reply_text("✅ 已重置为全局默认人格")

# ------------ 管理员命令 ------------
async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ 你不是管理员！")
        return
    menu = """🔐 管理员后台菜单
/setsystem 提示词 → 修改全局默认人格
/getsys → 查看当前全局人格
/clearall → 清空所有人对话缓存
/status → 查看运行统计
/broadcast 文字 → 群发通知给全部用户
"""
    await update.message.reply_text(menu)

async def setsystem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        return
    content = " ".join(context.args)
    if not content:
        await update.message.reply_text("⚠️ 示例：/setsystem 你是绽川专属AI，温柔可爱")
        return
    global global_system_prompt
    global_system_prompt = content
    await update.message.reply_text("✅ 全局默认人格更新成功！")

async def getsys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        return
    await update.message.reply_text(f"📄 当前全局人格：\n{global_system_prompt}")

async def clearall(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        return
    user_history.clear()
    await update.message.reply_text("✅ 所有人的对话缓存全部清空！")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        return
    await update.message.reply_text(f"✅ 机器人正常运行\n已交互用户数量：{len(all_user_ids)}")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        return
    msg = " ".join(context.args)
    if not msg:
        await update.message.reply_text("⚠️ 用法：/broadcast 这里写通知内容")
        return
    success = 0
    for chat_id in all_user_ids:
        try:
            await context.bot.send_message(chat_id=chat_id, text=msg)
            success += 1
        except Exception:
            pass
    await update.message.reply_text(f"✅ 群发完毕，发送成功：{success} 条")

# ------------ AI对话 ------------
async def chat_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    all_user_ids.add(uid)
    text = update.message.text
    if uid not in user_history:
        sp = user_persona.get(uid, global_system_prompt)
        user_history[uid] = [{"role": "system", "content": sp}]
    user_history[uid].append({"role": "user", "content": text})
    if len(user_history[uid]) > 12:
        user_history[uid] = user_history[uid][-10:]
    try:
        res = client.chat.completions.create(
            model="deepseek-chat",
            messages=user_history[uid],
            temperature=0.7
        )
        reply = res.choices[0].message.content
        user_history[uid].append({"role": "assistant", "content": reply})
        await update.message.reply_text(reply)
    except Exception as e:
        await update.message.reply_text(f"⚠️ 请求出错：{str(e)}")

# 注册处理器
bot_app.add_handler(CommandHandler("start", start))
bot_app.add_handler(CommandHandler("help", help_cmd))
bot_app.add_handler(CommandHandler("getid", getid))
bot_app.add_handler(CommandHandler("mypersona", mypersona))
bot_app.add_handler(CommandHandler("resetme", resetme))
bot_app.add_handler(CommandHandler("admin", admin))
bot_app.add_handler(CommandHandler("setsystem", setsystem))
bot_app.add_handler(CommandHandler("getsys", getsys))
bot_app.add_handler(CommandHandler("clearall", clearall))
bot_app.add_handler(CommandHandler("status", status))
bot_app.add_handler(CommandHandler("broadcast", broadcast))
bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_text))

# FastAPI 主服务，适配 uvicorn main:app
app = FastAPI()

@app.on_event("startup")
async def startup():
    await bot_app.initialize()
    await bot_app.bot.set_webhook(WEBHOOK_URL, drop_pending_updates=True)

@app.on_event("shutdown")
async def shutdown():
    await bot_app.shutdown()

@app.post(WEBHOOK_PATH)
async def webhook(request: Request):
    raw = await request.json()
    update = Update.de_json(raw, bot_app.bot)
    await bot_app.process_update(update)
    return {"ok": True}

@app.get("/")
async def root():
    return {"msg": "Bot running"}
