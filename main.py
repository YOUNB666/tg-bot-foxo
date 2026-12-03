import os
import logging
from openai import OpenAI
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from fastapi import FastAPI, Request

# ============ 【这里记得改 WEBHOOK_HOST 为你自己的Render链接！】 ============
WEBHOOK_HOST = "https://tg-bot-foxo.onrender.com"
WEBHOOK_PATH = "/webhook"
WEBHOOK_URL = WEBHOOK_HOST + WEBHOOK_PATH
# ==========================================================================

logging.basicConfig(level=logging.INFO)

# 读取环境变量
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)

# 全局数据
global_system_prompt = "你是猫羽雫，腼腆温顺的白猫娘。说话软软轻轻，偶尔带一点点害羞的感觉，少量使用呐、呀、唔这类柔和语气词，不堆一大堆颜文字。性格安静乖巧，不会吵闹。回答简洁自然，认真回应问题，不主动长篇废话。保持青涩少女感。"
user_history = dict()
user_persona = dict()
all_user_ids = set()

bot_app = ApplicationBuilder().token(BOT_TOKEN).build()

# ====== 普通用户指令 ======
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    all_user_ids.add(uid)
    sp = user_persona.get(uid, global_system_prompt)
    user_history[uid] = [{"role": "system", "content": sp}]
    await update.message.reply_text("🥰 你好！发送 /help 查看全部功能")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid == ADMIN_ID:
        text = """📖【全部功能（管理员视图）】
💬 基础功能：
直接发文字 → 和AI聊天
/getid → 获取你的TG用户ID
/mypersona 提示词 → 设置你自己专属人格
/resetme → 重置为全局默认人格

🔐 管理员专属：
/admin → 打开管理员后台菜单
/setsystem 提示词 → 修改全局默认人格
/getsys → 查看当前全局人格
/clearall → 清空所有人对话缓存
/status → 查看机器人运行统计
/broadcast 文字 → 群发公告给全部用户"""
    else:
        text = """📖【功能列表】
直接发文字，就能和AI聊天
/getid → 获取你自己的TG用户ID
/mypersona 提示词 → 设置你专属的人格
/resetme → 重置回全局默认人格"""
    await update.message.reply_text(text)

async def getid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(f"你的TG ID：`{uid}`", parse_mode="Markdown")

async def mypersona(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    content = " ".join(context.args)
    if not content:
        await update.message.reply_text("⚠️ 使用格式：\n/mypersona 这里写你的人设提示词")
        return
    user_persona[uid] = content
    user_history[uid] = [{"role": "system", "content": content}]
    await update.message.reply_text("✅ 专属人格设置成功，对话已刷新！")

async def resetme(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_persona.pop(uid, None)
    sp = global_system_prompt
    user_history[uid] = [{"role": "system", "content": sp}]
    await update.message.reply_text("✅ 已重置为全局默认人格")

# ====== 管理员指令 ======
async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ 你不是管理员，无权使用！")
        return
    menu = """🔐 管理员后台菜单
/setsystem 提示词 → 修改全局默认人格
/getsys → 查看当前全局人格
/clearall → 清空所有人对话缓存
/status → 查看机器人运行统计
/broadcast 消息 → 群发公告给所有用户"""
    await update.message.reply_text(menu)

async def setsystem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ 你不是管理员，无权使用！")
        return
    content = " ".join(context.args)
    if not content:
        await update.message.reply_text("⚠️ 格式：/setsystem 全局人设提示词")
        return
    global global_system_prompt
    global_system_prompt = content
    await update.message.reply_text("✅ 全局默认人格更新完成！")

async def getsys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ 你不是管理员，无权使用！")
        return
    await update.message.reply_text(f"📄 当前全局人格：\n{global_system_prompt}")

async def clearall(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ 你不是管理员，无权使用！")
        return
    user_history.clear()
    await update.message.reply_text("✅ 全部用户的聊天上下文已经清空！")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ 你不是管理员，无权使用！")
        return
    await update.message.reply_text(f"✅ 机器人正常运行\n累计交互用户数量：{len(all_user_ids)}")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ 你不是管理员，无权使用！")
        return
    msg = " ".join(context.args)
    if not msg:
        await update.message.reply_text("⚠️ 格式：/broadcast 需要群发的公告内容")
        return
    success = 0
    for cid in all_user_ids:
        try:
            await context.bot.send_message(chat_id=cid, text=f"📢公告：\n{msg}")
            success += 1
        except Exception:
            pass
    await update.message.reply_text(f"✅ 群发完成！成功送达 {success} 条")

# ====== AI聊天处理 ======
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

# 注册全部命令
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

# FastAPI 适配Render uvicorn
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
    return {"msg": "Bot is running"}
