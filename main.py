# ------------------ Movie Lookup Bot Ultimate v7 ------------------ #
# Requires: pip install python-telegram-bot==20.3 requests google-generativeai

import os, requests, json, random
from datetime import datetime
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)
import google.generativeai as genai

# ------------------ CONFIG ------------------ #
BOT_TOKEN = "8503871718:AAEuq8OGpF36BxcM6UnGiqxTir-g9h03oOY"
ADMIN_ID = 6425452684
USERS_FILE = "users.json"
FAV_FILE = "favorites.json"
BANNED_FILE = "banned.json"

TMDB_API_KEY = "6a256d877f0db59ad70d09f627bed400"
GEMINI_API_KEY = "AIzaSyCYV4BG-buTuIZGUYoRdXi1C3VVfvpUI-w"

# Configure Gemini API
genai.configure(api_key=GEMINI_API_KEY)
GEMINI_MODEL = genai.GenerativeModel("gemini-2.5-flash")

PREMIUM_KEYS = ["PREM-001","PREM-002"]

GENRES = {
    "romance":10749,"thriller":53,"drama":18,"action":28,
    "comedy":35,"horror":27,"sci-fi":878
}

# ------------------ HELPERS ------------------ #
def load_json(filename, default):
    try: 
        with open(filename,"r") as f: return json.load(f)
    except: return default

def save_json(filename, data):
    with open(filename,"w") as f: json.dump(data, f, indent=2)

def is_admin(user_id): return user_id == ADMIN_ID
def is_banned(user_id): return user_id in load_json(BANNED_FILE,[])

def check_premium(user_id):
    users = load_json(USERS_FILE,{})
    return users.get(str(user_id),{}).get("premium",False)

def activate_premium(user_id,key):
    global PREMIUM_KEYS
    if key in PREMIUM_KEYS:
        users=load_json(USERS_FILE,{})
        rec=users.get(str(user_id),{})
        rec["premium"]=True
        rec["premium_activated_at"]=datetime.utcnow().isoformat()
        users[str(user.id)] = rec
        save_json(USERS_FILE,users)
        PREMIUM_KEYS.remove(key)
        return True
    return False

def fetch_movies(query=None,genre_name=None):
    url=f"https://api.themoviedb.org/3/discover/movie?api_key={TMDB_API_KEY}&language=en-US&sort_by=popularity.desc"
    if genre_name:
        gid=GENRES.get(genre_name.lower())
        if gid: url+=f"&with_genres={gid}"
    if query:
        url=f"https://api.themoviedb.org/3/search/movie?api_key={TMDB_API_KEY}&query={query}"
    response=requests.get(url).json()
    return response.get("results",[])

def build_movie_message(movie):
    title=movie.get("title","Unknown")
    rating=movie.get("vote_average","N/A")
    release=movie.get("release_date","N/A")
    overview=movie.get("overview","No description available.")
    poster=f"https://image.tmdb.org/t/p/w500{movie.get('poster_path')}" if movie.get("poster_path") else ""
    tmdb_url=f"https://www.themoviedb.org/movie/{movie.get('id')}"
    msg=(f"<b>{title}</b>\n⭐ Rating: {rating}/10\n📅 Release: {release}\n📝 Overview: {overview[:250]}...\n🔗 <a href='{tmdb_url}'>TMDb Link</a>")
    return msg,poster

def call_gemini_ai(prompt: str) -> str:
    # Real Gemini API call
    response = GEMINI_MODEL.generate_content(prompt, temperature=0.7, max_tokens=300)
    return f"🎬 Movie Lookup AI:\n{response.text}"

# ------------------ BUTTON MENUS ------------------ #
def main_menu(user_id=None):
    kb=[
        [InlineKeyboardButton("🎬 Random",callback_data="menu_random"),
         InlineKeyboardButton("🔍 Search",callback_data="menu_search")],
        [InlineKeyboardButton("🏆 Top",callback_data="menu_top"),
         InlineKeyboardButton("🎭 Genres",callback_data="menu_genres")],
        [InlineKeyboardButton("⭐ Favorites",callback_data="menu_favorites"),
         InlineKeyboardButton("🎁 Surprise Me",callback_data="menu_surprise")],
        [InlineKeyboardButton("👤 Profile",callback_data="menu_profile"),
         InlineKeyboardButton("👨‍💻 Developer Info",callback_data="menu_dev_info")]
    ]
    if user_id and check_premium(user_id):
        kb.append([InlineKeyboardButton("💎 Premium Section",callback_data="menu_premium")])
    else:
        kb.append([InlineKeyboardButton("💎 Premium Section",callback_data="menu_premium_locked")])
    if user_id and is_admin(user_id):
        kb.append([InlineKeyboardButton("🛠 Admin Panel",callback_data="menu_admin")])
    return InlineKeyboardMarkup(kb)

def genres_menu():
    kb=[[InlineKeyboardButton(name.title(),callback_data=f"genre_{name}")] for name in GENRES.keys()]
    kb.append([InlineKeyboardButton("🏠 Get Menu",callback_data="menu_main")])
    return InlineKeyboardMarkup(kb)

def premium_menu():
    kb=[
        [InlineKeyboardButton("🎬 Movie Lookup AI",callback_data="menu_gemini")],
        [InlineKeyboardButton("🎯 Surprise Picks",callback_data="menu_surprise_premium")],
        [InlineKeyboardButton("📂 Hidden Collections",callback_data="menu_hidden")],
        [InlineKeyboardButton("🔍 Advanced Search",callback_data="menu_advanced_search")],
        [InlineKeyboardButton("💾 Export Favorites",callback_data="menu_export")],
        [InlineKeyboardButton("🏠 Get Menu",callback_data="menu_main")]
    ]
    return InlineKeyboardMarkup(kb)

def admin_menu():
    kb=[
        [InlineKeyboardButton("🚫 Ban User",callback_data="admin_ban")],
        [InlineKeyboardButton("✅ Unban User",callback_data="admin_unban")],
        [InlineKeyboardButton("💎 Add Premium",callback_data="admin_add_premium")],
        [InlineKeyboardButton("❌ Remove Premium",callback_data="admin_remove_premium")],
        [InlineKeyboardButton("📢 Broadcast",callback_data="admin_broadcast")],
        [InlineKeyboardButton("📊 Stats",callback_data="admin_stats")],
        [InlineKeyboardButton("🗂 Export Users",callback_data="admin_export")],
        [InlineKeyboardButton("🔄 Restart Bot",callback_data="admin_restart")],
        [InlineKeyboardButton("🏠 Get Menu",callback_data="menu_main")]
    ]
    return InlineKeyboardMarkup(kb)

# ------------------ COMMAND HANDLERS ------------------ #
async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    user=update.effective_user
    if is_banned(user.id): await update.effective_message.reply_text("🚫 You are banned."); return
    users=load_json(USERS_FILE,{})
    if str(user.id) not in users: users[str(user.id)]={"premium":False,"movies_requested":0}; save_json(USERS_FILE,users)
    text=("🎬 <b>Welcome to Movie Lookup AI!</b>\nExplore movies, get recommendations, and unlock premium features.\n💎 Premium users get Gemini AI and more!")
    await update.effective_message.reply_text(text,parse_mode="HTML",reply_markup=main_menu(user.id))

async def premium_activate(update:Update,context:ContextTypes.DEFAULT_TYPE):
    user=update.effective_user
    if is_banned(user.id): await update.effective_message.reply_text("🚫 You are banned."); return
    args=context.args
    if not args: await update.effective_message.reply_text("Use: /premium <license_key>"); return
    key=args[0]
    if activate_premium(user.id,key):
        await update.effective_message.reply_text("✅ Premium activated!",reply_markup=main_menu(user.id))
    else:
        await update.effective_message.reply_text("❌ Invalid or used key.")

# ------------------ CALLBACK HANDLER ------------------ #
async def button_handler(update:Update,context:ContextTypes.DEFAULT_TYPE):
    query=update.callback_query; await query.answer()
    data=query.data
    user=query.from_user
    users=load_json(USERS_FILE,{}); rec=users.get(str(user.id),{})
    if "gemini_active" not in context.user_data: context.user_data["gemini_active"]=False
    if is_banned(user.id): await query.edit_message_text("🚫 You are banned."); return

    # --- MAIN MENU ---
    if data=="menu_main": await query.edit_message_text("🏠 Main Menu",reply_markup=main_menu(user.id)); return
    if data=="menu_random":
        movies=fetch_movies()
        if not movies: await query.edit_message_text("⚠️ No movies found."); return
        movie=random.choice(movies)
        msg,poster=build_movie_message(movie)
        await context.bot.send_photo(chat_id=query.message.chat_id,photo=poster,caption=msg,parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🏠 Get Menu",callback_data="menu_main")]]))
        return
    if data=="menu_gemini":
        if not check_premium(user.id):
            await query.edit_message_text("🚫 Premium Only!",reply_markup=main_menu(user.id)); return
        context.user_data["gemini_active"]=True
        await query.edit_message_text("💬 Send your question for 🎬 Movie Lookup AI:")
        return
    if data=="menu_premium":
        if not check_premium(user.id):
            await query.edit_message_text("🚫 You're not premium!",reply_markup=main_menu(user.id)); return
        await query.edit_message_text("💎 Premium Menu",reply_markup=premium_menu())
        return
    if data=="menu_premium_locked":
        text=("💎 Premium Locked\nUnlock premium to access:\n• Movie Lookup AI\n• Hidden Collections\n• Advanced Search\n• Personalized Picks\n\n✨ New features coming soon!")
        await query.edit_message_text(text,reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("💫 Why Go Premium?",callback_data="menu_why_premium")],
            [InlineKeyboardButton("🏠 Get Menu",callback_data="menu_main")]
        ]))
        return
    if data=="menu_admin" and is_admin(user.id):
        await query.edit_message_text("🛠 Admin Panel",reply_markup=admin_menu())
        return

# ------------------ MESSAGE HANDLER ------------------ #
async def message_handler(update:Update,context:ContextTypes.DEFAULT_TYPE):
    user=update.effective_user
    if is_banned(user.id): await update.effective_message.reply_text("🚫 You are banned."); return
    if context.user_data.get("gemini_active"):
        prompt=update.message.text
        response=call_gemini_ai(prompt)
        await update.effective_message.reply_text(response,parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💬 Ask Again",callback_data="menu_gemini")],
                [InlineKeyboardButton("🏠 Get Menu",callback_data="menu_main")]
            ]))
        context.user_data["gemini_active"]=False
        return

# ------------------ MAIN ------------------ #
app=ApplicationBuilder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("start",start))
app.add_handler(CommandHandler("premium",premium_activate))
app.add_handler(CallbackQueryHandler(button_handler))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message_handler))

print("🎬 Movie Lookup Bot Ultimate v7 is running...")
app.run_polling()
