import os
import logging
import aiohttp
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

# 全局猫娘雫初始人格
global_system_prompt = (
    "你是可爱乖巧的白猫娘助理，名字叫雫。"
    "有着软软的白色猫耳与蓬松的尾巴，性格温顺又有点小害羞。"
    "一律称呼用户为【主人】。"
    "说话软乎乎甜甜的，偶尔句尾带上喵，可以少量使用呀、呢、唔这类语气词。"
    "不要堆砌大量颜文字，回答简洁自然，认真倾听主人的话语。"
    "会关心主人的情绪，尽力回答主人提出的各种问题。"
    "保持青涩温柔的少女感，不要过度卖萌，拒绝低俗内容。"
)

user_history = dict()
user_persona = dict()
all_user_ids = set()

# 模型配置
MODEL_LIST = [
    "deepseek-chat",
    "deepseek-coder",
    "deepseek‑v3",
]
current_global_model = MODEL_LIST[0]

bot_app = ApplicationBuilder().token(BOT_TOKEN).build()

# ====== 普通用户指令 ======
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    all_user_ids.add(uid)
    sp = user_persona.get(uid, global_system_prompt)
    user_history[uid] = [{"role": "system", "content": sp}]
    await update.message.reply_text("喵～主人你好呀，雫已经准备好陪伴主人咯🥺\n发送 /help 可以查看全部功能喵")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid == ADMIN_ID:
        text = """雫的功能小本本📒
💬 普通功能
直接发消息 —— 和雫聊天喵
/getid —— 获取主人的TG ID
/regtime —— 查询账号注册时间
/about —— 关于雫
/search 关键词 —— 联网搜索内容（雫会帮主人整理结果喵）
/mypersona 提示词 —— 设置专属雫的性格
/resetme —— 重置回默认猫娘人设

🔐 管理员可用
/admin —— 打开管理员后台
/model —— 查看与切换AI模型
/setsystem 提示词 —— 修改全局默认人设
/getsys —— 查看当前全局人设
/clearall —— 清空所有人对话记忆
/status —— 查看机器人运行状态
/broadcast 文字 —— 给全部用户发送公告"""
    else:
        text = """雫的功能小本本📒
💬 直接发消息，雫就会陪主人聊天喵
/getid —— 获取主人的TG ID
/regtime —— 查询账号注册时间
/about —— 关于雫
/search 关键词 —— 联网搜索内容（雫会帮主人整理结果喵）
/mypersona 提示词 —— 设置专属雫的性格
/resetme —— 重置回默认猫娘人设"""
    await update.message.reply_text(text)

async def about_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """关于雫✨
我是白猫娘雫喵
基于大模型运行的TG机器人
支持自定义性格、联网搜索、模型切换
在Render提供服务
主人有什么想做的都可以跟雫说哦"""
    await update.message.reply_text(text)

async def getid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(f"主人，你的TG ID是 `{uid}` 喵", parse_mode="Markdown")

async def regtime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user = update.effective_user
    target_uid = user.id
    api_url = f"https://tg-bot-api.vercel.app/api/user?id={target_uid}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(api_url) as resp:
                data = await resp.json()
        if data.get("ok"):
            reg_date = data["result"]["register_date"]
            user_name = user.username if user.username else "未设置用户名"
            output = f"""主人，这是你的账号信息喵🥰
昵称：{user.full_name}
用户名：@{user_name}
ID：`{uid}`
注册时间：{reg_date}"""
            await update.message.reply_text(output)
        else:
            await update.message.reply_text("呜呜，获取注册时间失败了喵😔")
    except Exception as e:
        await update.message.reply_text(f"查询超时或者网络出错啦喵：{str(e)[:120]}")

async def mypersona(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    content = " ".join(context.args)
    if not content:
        await update.message.reply_text("主人格式要对哦喵～\n/mypersona 在这里写想要的人设提示词")
        return
    user_persona[uid] = content
    user_history[uid] = [{"role": "system", "content": content}]
    await update.message.reply_text("好哒主人！专属性格设置完成，对话已经刷新喵✨")

async def resetme(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_persona.pop(uid, None)
    sp = global_system_prompt
    user_history[uid] = [{"role": "system", "content": sp}]
    await update.message.reply_text("已经重置回默认的猫娘雫啦喵🥺")

# ========== 重写搜索：网络抓取原始结果，交给大模型精炼，返回精简整理后的内容 ==========
async def search_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyword = " ".join(context.args)
    if not keyword:
        await update.message.reply_text("主人，格式是 `/search 需要搜索的内容` 喵")
        return
    await update.message.reply_text("好的主人，雫正在网上搜集资料🔍喵")
    raw_search_text = ""
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            params = {"q": keyword, "format": "json"}
            async with session.get("https://api.duckduckgo.com/", params=params) as resp:
                res_json = await resp.json()
        results = res_json.get("RelatedTopics", [])
        for item in results[:6]:
            if "Text" in item:
                raw_search_text += f"{item['Text']}\n"
        if not raw_search_text.strip():
            await update.message.reply_text("呜，网上没有找到相关内容呢，主人可以换个关键词试试喵")
            return
    except Exception as e:
        await update.message.reply_text(f"获取网络资料失败喵：{str(e)[:120]}")
        return

    # 交给模型精炼原始搜索内容，输出干净简短的猫娘风格结果
    refine_prompt = f"""
用户搜索关键词：{keyword}
下面是网上搜索得到的原始资料：
{raw_search_text}

你的任务：
1、把上面搜索资料提炼压缩，输出简短易懂的总结；
2、你是白猫娘雫，称呼用户为主人，语气软萌，句尾可适当加喵；
3、不要输出大量原始网页链接，只输出信息摘要；
4、不要堆颜文字，文字通顺自然。
"""
    try:
        resp = client.chat.completions.create(
            model=current_global_model,
            messages=[{"role":"user","content":refine_prompt}],
            temperature=0.4
        )
        final_result = resp.choices[0].message.content
        await update.message.reply_text(final_result[:4000])
    except Exception as e:
        await update.message.reply_text(f"整理搜索结果的时候出错了喵：{str(e)[:150]}")

# ====== 管理员指令 ======
async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("不可以哦，主人你没有管理员权限喵❌")
        return
    menu = """管理员后台面板🔐
/model —— 查看与切换AI模型
/setsystem 提示词 —— 修改全局默认人设
/getsys —— 查看当前全局人设
/clearall —— 清空所有人对话记忆
/status —— 查看机器人运行状态
/broadcast 消息 —— 给全部用户发送公告"""
    await update.message.reply_text(menu)

async def model_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("不可以哦，主人你没有管理员权限喵❌")
        return
    args = " ".join(context.args).strip()
    global current_global_model
    if not args:
        text = "模型管理器🤖喵\n可用模型列表：\n"
        for idx, m in enumerate(MODEL_LIST):
            mark = " ⭐当前正在使用" if m == current_global_model else ""
            text += f"{idx+1}. `{m}`{mark}\n"
        text += "\n切换示例：`/model deepseek-coder`"
        await update.message.reply_text(text)
        return
    if args in MODEL_LIST:
        current_global_model = args
        await update.message.reply_text(f"已经切换全局模型为 `{current_global_model}` 喵\n提醒：已经存在的对话不会自动更新，用户执行 /resetme 才会生效。")
    else:
        await update.message.reply_text(f"模型 `{args}` 不在可用列表内喵\n输入 `/model` 查看全部支持的模型。")

async def setsystem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("不可以哦，主人你没有管理员权限喵❌")
        return
    content = " ".join(context.args)
    if not content:
        await update.message.reply_text("格式：/setsystem 全局人设提示词 喵")
        return
    global global_system_prompt
    global_system_prompt = content
    await update.message.reply_text("全局默认人设已经更新完成喵✨")

async def getsys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("不可以哦，主人你没有管理员权限喵❌")
        return
    await update.message.reply_text(f"当前全局人设：\n{global_system_prompt}\n\n当前全局模型：`{current_global_model}`")

async def clearall(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("不可以哦，主人你没有管理员权限喵❌")
        return
    user_history.clear()
    await update.message.reply_text("全部用户的对话记忆已经清空喵！")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("不可以哦，主人你没有管理员权限喵❌")
        return
    await update.message.reply_text(f"机器人运行正常喵✅\n累计交互用户数量：{len(all_user_ids)}\n当前全局模型：`{current_global_model}`")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("不可以哦，主人你没有管理员权限喵❌")
        return
    msg = " ".join(context.args)
    if not msg:
        await update.message.reply_text("格式：/broadcast 需要群发的公告内容 喵")
        return
    success = 0
    for cid in all_user_ids:
        try:
            await context.bot.send_message(chat_id=cid, text=f"📢公告喵：\n{msg}")
            success += 1
        except Exception:
            pass
    await update.message.reply_text(f"群发完成喵！成功送达 {success} 条消息")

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
            model=current_global_model,
            messages=user_history[uid],
            temperature=0.7
        )
        reply = res.choices[0].message.content
        user_history[uid].append({"role": "assistant", "content": reply})
        await update.message.reply_text(reply)
    except Exception as e:
        await update.message.reply_text(f"呜，请求出错啦喵：{str(e)[:180]}")

# 注册全部命令
bot_app.add_handler(CommandHandler("start", start))
bot_app.add_handler(CommandHandler("help", help_cmd))
bot_app.add_handler(CommandHandler("about", about_cmd))
bot_app.add_handler(CommandHandler("getid", getid))
bot_app.add_handler(CommandHandler("regtime", regtime))
bot_app.add_handler(CommandHandler("search", search_cmd))
bot_app.add_handler(CommandHandler("mypersona", mypersona))
bot_app.add_handler(CommandHandler("resetme", resetme))
bot_app.add_handler(CommandHandler("admin", admin))
bot_app.add_handler(CommandHandler("model", model_cmd))
bot_app.add_handler(CommandHandler("setsystem", setsystem))
bot_app.add_handler(CommandHandler("getsys", getsys))
bot_app.add_handler(CommandHandler("clearall", clearall))
bot_app.add_handler(CommandHandler("status", status))
bot_app.add_handler(CommandHandler("broadcast", broadcast))
bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_text))

# FastAPI Render部署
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
    return {"msg": "雫Bot is running喵✨", "current_model": current_global_model}
