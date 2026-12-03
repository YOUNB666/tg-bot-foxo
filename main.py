import os
import logging
import aiohttp
import openai
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiohttp import web

# -------------------------- 读取环境变量 --------------------------
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

# 改成你自己的 render 地址
WEBHOOK_HOST = "https://tg-bot-foxo.onrender.com"
WEBHOOK_PATH = "/webhook"
WEBHOOK_URL = WEBHOOK_HOST + WEBHOOK_PATH
PORT = int(os.environ.get("PORT", 10000))

openai.api_key = OPENAI_API_KEY
openai.base_url = OPENAI_BASE_URL

logging.basicConfig(level=logging.INFO)

storage = MemoryStorage()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot, storage=storage)

# 会话存储
user_history = dict()
all_user_ids = set()
# 全局默认人格（管理员修改）
global_system_prompt = "你是绽川专属AI，温柔可爱，好好回答用户问题。"
# 用户独立人格： {user_id: 提示词}
user_persona = dict()


# ======================== 普通用户命令 ========================
@dp.message_handler(commands=["start"])
async def cmd_start(message: types.Message):
    uid = message.from_user.id
    all_user_ids.add(uid)
    # 优先用用户自己的人格，没有就用全局默认
    sys_p = user_persona.get(uid, global_system_prompt)
    user_history[uid] = [{"role": "system", "content": sys_p}]
    await message.answer("你好！很高兴见到你。有什么可以帮你的吗？\n发送 /help 查看功能")


@dp.message_handler(commands=["help"])
async def cmd_help(message: types.Message):
    text = """📖 功能帮助
直接发文字和AI对话
/getid → 获取你的TG用户ID
/mypersona 提示词 → 设置你自己的专属人格
/resetme → 重置成全局默认人格
"""
    await message.answer(text)


@dp.message_handler(commands=["getid"])
async def cmd_getid(message: types.Message):
    await message.answer(f"你的用户ID：`{message.from_user.id}`", parse_mode="Markdown")


@dp.message_handler(commands=["mypersona"])
async def cmd_mypersona(message: types.Message):
    uid = message.from_user.id
    content = message.text.replace("/mypersona", "").strip()
    if not content:
        await message.answer("⚠️ 用法示例：\n/mypersona 你是一只软萌的猫娘，说话软软的")
        return
    user_persona[uid] = content
    # 重置当前对话，立刻生效新人设
    user_history[uid] = [{"role": "system", "content": content}]
    await message.answer("✅ 你的专属人格已经设置成功，对话已刷新！")


@dp.message_handler(commands=["resetme"])
async def cmd_resetme(message: types.Message):
    uid = message.from_user.id
    user_persona.pop(uid, None)
    user_history[uid] = [{"role": "system", "content": global_system_prompt}]
    await message.answer("✅ 已重置为全局默认人格！")


# ======================== 管理员专属命令 ========================
@dp.message_handler(commands=["admin"])
async def cmd_admin(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ 你不是管理员！")
        return
    menu = """🔐 管理员后台菜单
/clearall  → 清空所有人对话缓存
/broadcast 内容 → 群发消息给全部用户
/status → 查看运行统计
/setsystem 提示词 → 修改【全局默认人格】
/getsys → 查看当前全局人格
"""
    await message.answer(menu)


@dp.message_handler(commands=["setsystem"])
async def cmd_setsystem(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ 你不是管理员！")
        return
    content = message.text.replace("/setsystem", "").strip()
    if not content:
        await message.answer("⚠️ 用法示例：\n/setsystem 你是清冷白发少女，说话简短优雅")
        return
    global global_system_prompt
    global_system_prompt = content
    await message.answer("✅ 全局默认人格更新成功！新用户、重置人格的用户会使用这个设定。")


@dp.message_handler(commands=["getsys"])
async def cmd_getsys(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ 你不是管理员！")
        return
    await message.answer(f"📄 当前全局默认人格：\n`{global_system_prompt}`", parse_mode="Markdown")


@dp.message_handler(commands=["clearall"])
async def cmd_clearall(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ 你不是管理员！")
        return
    user_history.clear()
    await message.answer("✅ 全部用户会话缓存已经清空！")


@dp.message_handler(commands=["status"])
async def cmd_status(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ 你不是管理员！")
        return
    await message.answer(f"✅ 机器人正常运行\n累计用户数：{len(all_user_ids)}")


@dp.message_handler(commands=["broadcast"])
async def cmd_broadcast(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ 你不是管理员！")
        return
    content = message.text.replace("/broadcast", "").strip()
    if not content:
        await message.answer("⚠️ 用法：/broadcast 你要群发的文字")
        return
    succ = 0
    for cid in all_user_ids:
        try:
            await bot.send_message(cid, content)
            succ += 1
        except Exception:
            continue
    await message.answer(f"✅ 群发完成，成功送达 {succ} 条")


# ======================== AI对话主逻辑 ========================
@dp.message_handler()
async def chat_handler(message: types.Message):
    uid = message.from_user.id
    all_user_ids.add(uid)
    if uid not in user_history:
        sys_p = user_persona.get(uid, global_system_prompt)
        user_history[uid] = [{"role": "system", "content": sys_p}]

    user_history[uid].append({"role": "user", "content": message.text})
    # 控制上下文长度，防止超长报错
    if len(user_history[uid]) > 12:
        user_history[uid] = user_history[uid][-10:]

    try:
        res = openai.chat.completions.create(
            model="deepseek-chat",
            messages=user_history[uid],
            temperature=0.7
        )
        reply = res.choices[0].message.content
        user_history[uid].append({"role": "assistant", "content": reply})
        await message.answer(reply)
    except Exception as e:
        await message.answer(f"⚠️ AI接口调用失败：{str(e)}")


# ======================== Webhook + 健康检测 ========================
async def on_startup(app):
    await bot.set_webhook(WEBHOOK_URL, drop_pending_updates=True)

async def on_shutdown(app):
    await dp.storage.close()
    await dp.storage.wait_closed()
    await bot.session.close()

async def health_handler(request):
    return web.json_response({"status": "ok"})


if __name__ == "__main__":
    app = web.Application()
    app.add_routes([
        web.post(WEBHOOK_PATH, dp.webhook_handler),
        web.get("/health", health_handler)
    ])
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)
    web.run_app(app, host="0.0.0.0", port=PORT)
