import random
import os
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# -------------------------
# نقش‌ها
town_roles = ["دکتر شهر", "ساحره", "شهردار", "کارآگاه", "شهروند ساده"]
mafia_roles = ["دکتر لکتر", "مافیا ساده", "پدرخوانده"]

# -------------------------
# اطلاعات بازیکنان و بازی
MAX_PLAYERS = 8
players = {}  # {user_id: {"name": str, "role": str, "alive": bool}}
waiting_for_name = set()
game_phase = "waiting"  # waiting / night / day
night_actions = {}      # ذخیره اقدامات شب
day_votes = {}          # ذخیره رأی‌ها

# -------------------------
# توکن امن: مستقیم یا Environment Variable
DIRECT_TOKEN= "7901193630:AAGT4u5xuPxu1N1ZNF0Nllg_H-pt8nYz5MA"  # ← اینجا توکن واقعی از BotFather وارد شود
BOT_TOKEN = os.environ.get("BOT_TOKEN") or DIRECT_TOKEN

if not BOT_TOKEN:
    raise ValueError("توکن ربات وارد نشده! مستقیم یا Environment Variable را تنظیم کن.")

# -------------------------
# دستورات بات

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سلام! خوش آمدید به بازی مافیا.\n"
        "برای پیوستن از دستور /join استفاده کنید."
    )

async def join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global players, waiting_for_name
    user_id = update.message.from_user.id

    if user_id in players or user_id in waiting_for_name:
        await update.message.reply_text("شما قبلاً در بازی ثبت‌نام کرده‌اید.")
        return

    if len(players) + len(waiting_for_name) >= MAX_PLAYERS:
        await update.message.reply_text("ظرفیت بازی تکمیل شده است. منتظر بمانید بازی بعدی.")
        return

    waiting_for_name.add(user_id)
    await update.message.reply_text("لطفاً نام خود را وارد کنید:")

async def receive_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global players, waiting_for_name, game_phase
    user_id = update.message.from_user.id

    if user_id not in waiting_for_name:
        return

    name = update.message.text.strip()
    if not name:
        await update.message.reply_text("نام معتبر وارد کنید.")
        return

    players[user_id] = {"name": name, "role": None, "alive": True}
    waiting_for_name.remove(user_id)

    # تعداد فعلی بازیکنان
    current_count = len(players)

    # پیام برای همه بازیکنان فعلی
    join_message = f"{current_count}-{name} به بازی پیوست!"
    for uid in players:
        try:
            await context.bot.send_message(uid, join_message)
        except:
            pass

    # اگر ظرفیت پر شد، بازی شروع شود
    if current_count == MAX_PLAYERS:
        await start_game(update, context)

# -------------------------
# شروع بازی و تخصیص نقش‌ها

async def start_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global players, game_phase
    all_roles = town_roles + mafia_roles
    shuffled_roles = random.sample(all_roles, len(players))
    for i, user_id in enumerate(players):
        players[user_id]["role"] = shuffled_roles[i]
        try:
            await context.bot.send_message(user_id, f"نقش شما: {players[user_id]['role']}")
        except:
            pass

    game_phase = "night"
    for uid in players:
        try:
            await context.bot.send_message(uid, "بازی شروع شد! شب آغاز شد. مافیا و دکترها اقدامات خود را انجام دهند.")
        except:
            pass

# -------------------------
# شب و روز بازی

async def start_night(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global game_phase, night_actions
    if game_phase != "day":
        await update.message.reply_text("الان شب نیست یا بازی هنوز شروع نشده!")
        return
    game_phase = "night"
    night_actions = {}
    for uid in players:
        if players[uid]["alive"]:
            try:
                await context.bot.send_message(uid, "شب آغاز شد! مافیا و دکترها اقدامات خود را انجام دهند.")
            except:
                pass

async def mafia_kill(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global night_actions, game_phase
    if game_phase != "night":
        await update.message.reply_text("الان شب نیست!")
        return
    if len(context.args) == 0:
        await update.message.reply_text("لطفاً نام بازیکن را وارد کنید، مثال: /mafia_kill نام")
        return
    target_name = context.args[0]
    night_actions["mafia"] = target_name
    await update.message.reply_text(f"انتخاب مافیا ثبت شد: {target_name}")

async def doctor_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global night_actions, game_phase
    if game_phase != "night":
        await update.message.reply_text("الان شب نیست!")
        return
    if len(context.args) == 0:
        await update.message.reply_text("لطفاً نام بازیکن را وارد کنید، مثال: /doctor_save نام")
        return
    target_name = context.args[0]
    night_actions["doctor"] = target_name
    await update.message.reply_text(f"انتخاب دکتر ثبت شد: {target_name}")

async def end_night(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global game_phase
    if game_phase != "night":
        await update.message.reply_text("الان شب نیست!")
        return

    killed_name = night_actions.get("mafia")
    saved_name = night_actions.get("doctor")
    victim_found = False

    if killed_name and killed_name != saved_name:
        for uid, info in players.items():
            if info["alive"] and info["name"] == killed_name:
                players[uid]["alive"] = False
                victim_found = True
                try:
                    await context.bot.send_message(uid, "شما در شب کشته شدید!")
                except:
                    pass
                break

    if victim_found:
        await update.message.reply_text(f"{killed_name} توسط مافیا کشته شد!")
    else:
        await update.message.reply_text("هیچ کس در این شب کشته نشد!")

    game_phase = "day"
    for uid in players:
        if players[uid]["alive"]:
            try:
                await context.bot.send_message(uid, "روز آغاز شد! بازیکنان رأی دهند چه کسی حذف شود.")
            except:
                pass

# -------------------------
# رأی‌گیری روزانه

async def day_vote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global day_votes, game_phase
    if game_phase != "day":
        await update.message.reply_text("الان روز نیست!")
        return
    if len(context.args) == 0:
        await update.message.reply_text("لطفاً نام بازیکن را وارد کنید، مثال: /day_vote نام")
        return

    voter_id = update.message.from_user.id
    if not players.get(voter_id, {}).get("alive", False):
        await update.message.reply_text("شما مرده‌اید و نمی‌توانید رأی دهید.")
        return

    target_name = context.args[0]
    day_votes[voter_id] = target_name
    await update.message.reply_text(f"رأی شما برای حذف {target_name} ثبت شد.")

async def end_day(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global game_phase, day_votes
    if game_phase != "day":
        await update.message.reply_text("الان روز نیست!")
        return

    if not day_votes:
        await update.message.reply_text("هیچ رأیی ثبت نشد!")
        game_phase = "night"
        return

    vote_count = {}
    for vote in day_votes.values():
        vote_count[vote] = vote_count.get(vote, 0) + 1

    removed_name = max(vote_count, key=vote_count.get)
    removed_found = False
    for uid, info in players.items():
        if info["alive"] and info["name"] == removed_name:
            players[uid]["alive"] = False
            removed_found = True
            try:
                await context.bot.send_message(uid, "شما توسط رأی مردم حذف شدید!")
            except:
                pass
            break

    if removed_found:
        await update.message.reply_text(f"{removed_name} حذف شد!")
    else:
        await update.message.reply_text(f"{removed_name} پیدا نشد، هیچ کس حذف نشد!")

    day_votes = {}
    game_phase = "night"
    for uid in players:
        if players[uid]["alive"]:
            try:
                await context.bot.send_message(uid, "شب آغاز شد! مافیا و دکترها اقدامات خود را انجام دهند.")
            except:
                pass

# -------------------------
# راه‌اندازی بات

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # دستورات اصلی
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("join", join))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_name))

    # شب و روز
    app.add_handler(CommandHandler("start_night", start_night))
    app.add_handler(CommandHandler("mafia_kill", mafia_kill))
    app.add_handler(CommandHandler("doctor_save", doctor_save))
    app.add_handler(CommandHandler("end_night", end_night))
    app.add_handler(CommandHandler("day_vote", day_vote))
    app.add_handler(CommandHandler("end_day", end_day))

    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
