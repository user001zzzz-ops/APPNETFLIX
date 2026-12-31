import logging
import random
import string
import json
import os
import io
import html
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaVideo, LabeledPrice, InputFile
from telegram.ext import ContextTypes
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, PreCheckoutQueryHandler, filters

# Importamos los módulos personalizados de cuentas, países e importación
from accounts_module import (
    get_country_selection_text, 
    build_country_keyboard, 
    pop_account_for_country, 
    build_account_panel_text,
    save_working_account,
    load_accounts_db,
    save_accounts_db
)
from account_importer import import_cookies_from_folder, handle_zip_upload

# =====================================================================
# CONFIGURACIÓN
# =====================================================================
BOT_TOKEN = "9249088101:AAGH8QXXxE3oKfW8dZKkKf0IZTVPVAz1Iwg"
ADMIN_USER_ID = 8728554448  # ⚠️ Tu ID de administrador / Owner
BOT_USERNAME = "@ZzzzNetflixBot_bot"

REQUIRED_CHANNEL = "-1004334363336"  # CANAL
REQUIRED_GROUP = "-1003842026562"    # GRUPO
LOGS_CHANNEL_ID = "-1003932975398"   # 🟢 CANAL ACTUALIZADO PARA CAPTURAS Y LOGS

INVITE_CHANNEL = "https://t.me/+t-Fzexja6hE3YTFh"
INVITE_GROUP = "https://t.me/+ynoxchsby4YxMGEx"
DEV_HANDLE = "@Zzzz_0400"
BUG_REPORT_HANDLE = "https://t.me/Zzzz_0400"

# Carpeta persistente para Railway
DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."

KEYS_FILE = os.path.join(DATA_DIR, "keys_database.json")
SUBS_FILE = os.path.join(DATA_DIR, "subscriptions_database.json")
USERS_FILE = os.path.join(DATA_DIR, "users_database.json") # 🟢 Archivo para guardar usuarios de difusión
CLAIMED_USERS_FILE = os.path.join(DATA_DIR, "claimed_users_database.json") # 🟢 Candado: 1 key por usuario
LOCAL_VIDEO_PATH = "banner.mp4" 

# PEGA AQUÍ EL file_id QUE TELEGRAM TE DE AL INICIAR PARA MÁXIMA VELOCIDAD
CACHED_VIDEO_FILE_ID = None

known_users = set()          
user_leaving_history = {}    
last_bot_messages = {}       
user_languages = {}          

user_pending_verification = {} 
user_waiting_for_action = {}    

# =====================================================================
# GESTIÓN DE KEYS, SUSCRIPCIONES Y USUARIOS (Persistente en JSON)
# =====================================================================
def load_keys():
    if not os.path.exists(KEYS_FILE):
        return {}
    try:
        with open(KEYS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_keys(keys_dict):
    with open(KEYS_FILE, "w", encoding="utf-8") as f:
        json.dump(keys_dict, f, indent=4, ensure_ascii=False)

def load_subscriptions():
    if not os.path.exists(SUBS_FILE):
        return {}
    try:
        with open(SUBS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
            return {int(k): datetime.fromisoformat(v) for k, v in raw.items()}
    except Exception:
        return {}

def save_subscriptions(subs_dict):
    raw = {str(k): v.isoformat() for k, v in subs_dict.items()}
    with open(SUBS_FILE, "w", encoding="utf-8") as f:
        json.dump(raw, f, indent=4, ensure_ascii=False)

def load_users():
    if not os.path.exists(USERS_FILE):
        return []
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_users(users_list):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users_list, f, indent=4, ensure_ascii=False)

def load_claimed_users():
    if not os.path.exists(CLAIMED_USERS_FILE):
        return {}
    try:
        with open(CLAIMED_USERS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
            return {int(k): v for k, v in raw.items()}
    except Exception:
        return {}

def save_claimed_users(claimed_dict):
    raw = {str(k): v for k, v in claimed_dict.items()}
    with open(CLAIMED_USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(raw, f, indent=4, ensure_ascii=False)

user_active_subscriptions = load_subscriptions()
registered_users = set(load_users())
claimed_users_db = load_claimed_users()

def generate_batch_keys(amount: int, days: int) -> list:
    keys_db = load_keys()
    generated_list = []
    
    for _ in range(amount):
        random_numbers = ''.join(random.choices(string.digits, k=9))
        key_code = f"NK-{random_numbers}-{days}D"
        
        keys_db[key_code] = {
            "days": days,
            "used": False,
            "used_by": None,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        generated_list.append(key_code)
        
    save_keys(keys_db)
    return generated_list

# =====================================================================
# EMOJIS CUSTOM PREMIUM DE TELEGRAM
# =====================================================================
POPCORN_EMOJI = '<tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji>'
WARNING_GEN_EMOJI = '<tg-emoji emoji-id="5420323339723881652">⚠️</tg-emoji>'
WAVE_EMOJI = '<tg-emoji emoji-id="5319007286004299794">👋</tg-emoji>'
SPARKLE_EMOJI = '<tg-emoji emoji-id="5316698440434989602">✨</tg-emoji>'
THUMBS_DOWN_EMOJI = '<tg-emoji emoji-id="5316660455744223443">👎</tg-emoji>'
DEV_EMOJI = '<tg-emoji emoji-id="5846169660654886186">👩‍💻</tg-emoji>'

RED_CIRCLE_EMOJI = '<tg-emoji emoji-id="5069081919279334693">🔴</tg-emoji>'
AUTH_CHECK_EMOJI = '<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji>'
MEMBERSHIP_CHECK_EMOJI = '<tg-emoji emoji-id="5357587572769967599">✅</tg-emoji>'
USER_PLANE_EMOJI = '<tg-emoji emoji-id="5316823376738663082">✈️</tg-emoji>'
PHONE_DEV_EMOJI = '<tg-emoji emoji-id="5843539826409740402">📱</tg-emoji>'

RESTRICTED_EMOJI = '<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji>'
TV_EMOJI = '<tg-emoji emoji-id="5355012477883004708">📺</tg-emoji>'
WORLD_EMOJI = '<tg-emoji emoji-id="6089102352470512120">🌐</tg-emoji>'

KEY_TITLE_EMOJI = '<tg-emoji emoji-id="5454386656628991407">🔑</tg-emoji>'
EDIT_EMOJI = '<tg-emoji emoji-id="5395444784611480792">✏️</tg-emoji>'
FORMAT_CHECK_EMOJI = '<tg-emoji emoji-id="5206607081334906820">✔️</tg-emoji>'
HELP_EMOJI = '<tg-emoji emoji-id="5436113877181941026">❓</tg-emoji>'
WARNING_KEY_EMOJI = '<tg-emoji emoji-id="5447644880824181073">⚠️</tg-emoji>'
DOUBLE_EXCLAMATION_EMOJI = '<tg-emoji emoji-id="5440660757194744323">‼️</tg-emoji>'
POINT_DOWN_EMOJI = '<tg-emoji emoji-id="5316815985099946114">👇</tg-emoji>'

LANGUAGES = {
    "es": {"lang_heading": "SELECCIONA TU IDIOMA", "lang_desc": "Idioma detectado automáticamente por Telegram. Puedes cambiarlo cuando quieras:"},
    "en": {"lang_heading": "SELECT YOUR LANGUAGE", "lang_desc": "Language automatically detected by Telegram. You can change it whenever you want:"},
    "pt": {"lang_heading": "SELECIONE SEU IDIOMA", "lang_desc": "Idioma detectado automaticamente pelo Telegram. Você pode alterá-lo quando quiser:"},
    "tl": {"lang_heading": "PILIIN ANG IYONG WIKA", "lang_desc": "Kusang nakita ng Telegram ang wika. Maaari mo itong baguhin anumang oras:"},
    "id": {"lang_heading": "PILIH BAHASA ANDA", "lang_desc": "Bahasa terdeteksi secara otomatis oleh Telegram. Anda dapat mengubahnya kapan saja:"}
}

async def safe_delete_message(chat, message_id):
    try:
        await chat.delete_messages(message_ids=[message_id])
    except Exception:
        pass

async def send_or_update_video_panel(bot, chat_id: int, user_id: int, caption: str, reply_markup=None, message_id_to_edit: int = None):
    global CACHED_VIDEO_FILE_ID

    if message_id_to_edit:
        try:
            if CACHED_VIDEO_FILE_ID:
                media = InputMediaVideo(media=CACHED_VIDEO_FILE_ID, caption=caption, parse_mode="HTML")
                msg = await bot.edit_message_media(chat_id=chat_id, message_id=message_id_to_edit, media=media, reply_markup=reply_markup)
                last_bot_messages[user_id] = msg.message_id
                return
        except Exception:
            pass
        
        try:
            await bot.delete_message(chat_id=chat_id, message_id=message_id_to_edit)
        except Exception:
            pass

    try:
        if CACHED_VIDEO_FILE_ID:
            msg = await bot.send_video(chat_id=chat_id, video=CACHED_VIDEO_FILE_ID, caption=caption, parse_mode="HTML", reply_markup=reply_markup)
        else:
            if os.path.exists(LOCAL_VIDEO_PATH):
                with open(LOCAL_VIDEO_PATH, "rb") as vf:
                    msg = await bot.send_video(chat_id=chat_id, video=vf, caption=caption, parse_mode="HTML", reply_markup=reply_markup)
                if msg.video:
                    CACHED_VIDEO_FILE_ID = msg.video.file_id
                    print(f"\n[EXITO] Video subido correctamente. Tu file_id es:\nCACHED_VIDEO_FILE_ID = \"{CACHED_VIDEO_FILE_ID}\"\n")
            else:
                msg = await bot.send_message(chat_id=chat_id, text=caption, parse_mode="HTML", reply_markup=reply_markup)
        
        last_bot_messages[user_id] = msg.message_id
    except Exception as e:
        print(f"❌ Error al enviar video: {e}")
        msg = await bot.send_message(chat_id=chat_id, text=caption, parse_mode="HTML", reply_markup=reply_markup)
        last_bot_messages[user_id] = msg.message_id

async def is_member(bot, chat_id: str, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status not in ["left", "kicked"]
    except Exception:
        return False

async def check_full_membership(bot, user_id: int) -> bool:
    channel_ok = await is_member(bot, REQUIRED_CHANNEL, user_id)
    group_ok = await is_member(bot, REQUIRED_GROUP, user_id)
    return channel_ok and group_ok

def has_active_access(user_id: int) -> bool:
    if user_id == ADMIN_USER_ID:
        return True
    if user_id in user_active_subscriptions:
        if user_active_subscriptions[user_id] > datetime.now():
            return True
    return False

def build_verification_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🌐 Unete ネク - Streaming Logs", url=INVITE_CHANNEL, api_kwargs={"style": "primary"})],
        [InlineKeyboardButton("🌋 Unete Nexus Projects", url=INVITE_GROUP, api_kwargs={"style": "primary"})],
        [InlineKeyboardButton("✅ Me he unido - Verificar", callback_data="verify_join", api_kwargs={"style": "success"})]
    ])

# 1. Menú para usuarios con membresía (Limpio, sin el botón de comprar)
def build_main_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("GENERAR CUENTA", callback_data="menu_generar", api_kwargs={"style": "primary"})],
        [
            InlineKeyboardButton("IDIOMA", callback_data="menu_idioma", api_kwargs={"style": "success"}),
            InlineKeyboardButton("REPORTAR BUGS ↗", url=BUG_REPORT_HANDLE, api_kwargs={"style": "danger"})
        ]
    ])

# 2. Menú para usuarios SIN membresía (Aquí aparece el botón de COMPRAR VIP 🌟)
def build_key_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛒 COMPRAR VIP 🌟", callback_data="menu_comprar", api_kwargs={"style": "success"})],
        [
            InlineKeyboardButton("IDIOMA", callback_data="menu_idioma", api_kwargs={"style": "primary"}),
            InlineKeyboardButton("REPORTAR BUGS ↗", url=BUG_REPORT_HANDLE, api_kwargs={"style": "danger"})
        ]
    ])

def build_language_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇪🇸 ESPAÑOL", callback_data="set_lang_es", api_kwargs={"style": "primary"}),
            InlineKeyboardButton("🇬🇧 INGLES", callback_data="set_lang_en", api_kwargs={"style": "primary"})
        ],
        [
            InlineKeyboardButton("🇧🇷 PORTUGUES", callback_data="set_lang_pt", api_kwargs={"style": "primary"}),
            InlineKeyboardButton("🇵🇭 TAGALO", callback_data="set_lang_tl", api_kwargs={"style": "primary"})
        ],
        [InlineKeyboardButton("🇮🇩 INDONESIO", callback_data="set_lang_id", api_kwargs={"style": "primary"})],
        [InlineKeyboardButton("🔙 VOLVER", callback_data="back_to_menu", api_kwargs={"style": "danger"})]
    ])

def build_back_to_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 VOLVER AL MENÚ", callback_data="back_to_menu", api_kwargs={"style": "danger"})]
    ])

def build_denied_message(username: str, user_id: int, is_new: bool) -> str:
    if is_new:
        return (
            f"{POPCORN_EMOJI} <b>BIENVENIDO A ネク NETFLIX PREMIUM</b> {POPCORN_EMOJI}\n"
            f"{WARNING_GEN_EMOJI} <b>¡Unete a nuestra comunidad!</b>\n"
            "-------------------------\n\n"
            f"{WAVE_EMOJI} | Bienvenido, @{username}\n"
            f"{SPARKLE_EMOJI} | Llegaste: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
            "🏠 | ネク - Streaming Logs ( Canal )\n"
            f"{PHONE_DEV_EMOJI} | Nexus Projects ( Grupo )\n"
            "___________________\n\n"
            f"{AUTH_CHECK_EMOJI} Unete a todos y luego haz clic en Verificar a continuacion.\n"
            f"{THUMBS_DOWN_EMOJI} Salir = acceso perdido.\n"
            f"{DEV_EMOJI} | Desarrollador: {DEV_HANDLE}"
        )
    else:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        time_left = user_leaving_history.get(user_id, now_str)
        return (
            f"{POPCORN_EMOJI} <b>BIENVENIDO A ネク NETFLIX PREMIUM</b> {POPCORN_EMOJI}\n"
            "❌ <b>¡Has abandonado un canal!</b>\n"
            "-------------------------\n\n"
            f"{WAVE_EMOJI} | Bienvenido de nuevo, @{username}\n"
            f"📅 | Te fuiste: {time_left}\n\n"
            "🏠 | ネク - Streaming Logs ( Canal )\n"
            f"{PHONE_DEV_EMOJI} | Nexus Projects ( Grupo )\n"
            "___________________\n\n"
            f"{AUTH_CHECK_EMOJI} Unete a todos y luego haz clic en Verificar a continuacion.\n"
            f"{THUMBS_DOWN_EMOJI} Salir = acceso perdido.\n"
            f"{DEV_EMOJI} | Desarrollador: {DEV_HANDLE}"
        )

def build_authorized_panel(user_id: int) -> str:
    if user_id == ADMIN_USER_ID:
        membership_str = "Ilimitado ♾️"
    elif user_id in user_active_subscriptions:
        expiration = user_active_subscriptions[user_id]
        remaining = expiration - datetime.now()
        if remaining.total_seconds() > 0:
            days = remaining.days
            hours = remaining.seconds // 3600
            minutes = (remaining.seconds % 3600) // 60
            membership_str = f"{days}d {hours}h {minutes}m"
        else:
            membership_str = "Expirada"
    else:
        membership_str = "Sin membresía"

    return (
        f"{POPCORN_EMOJI} <b>BIENVENIDO A ネク NETFLIX PREMIUM</b> {POPCORN_EMOJI}\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"{RED_CIRCLE_EMOJI} <b>Tu acceso ha sido completamente autorizado</b> {AUTH_CHECK_EMOJI}\n\n"
        f"{MEMBERSHIP_CHECK_EMOJI} | Membresia: {membership_str}\n"
        f"{USER_PLANE_EMOJI} | Usuario ID: {user_id}\n"
        f"{PHONE_DEV_EMOJI} | Desarrollador: {DEV_HANDLE}\n\n"
        "<b>Selecciona generar cuenta:</b>\n\n"
        f"{POINT_DOWN_EMOJI} <b>Haz clic en el boton deseado:</b>"
    )

def build_language_menu_text(user_id: int) -> str:
    lang = user_languages.get(user_id, "es")
    t = LANGUAGES[lang]
    return f"{WORLD_EMOJI} <b>{t['lang_heading']}</b>\n────────────────────────\n\n{t['lang_desc']}"

def build_key_panel_text() -> str:
    return (
        f"{KEY_TITLE_EMOJI}  𝗖𝗔𝗡𝗝𝗘𝗔 𝗧𝗨 𝗟𝗟𝗔𝗩𝗘 𝗗𝗘 𝗔𝗖𝗖𝗘𝗦𝗢 𝗗𝗘 𝗣𝗥𝗨𝗘𝗕𝗔\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"{EDIT_EMOJI} 𝖨𝗇𝗀𝗋𝖾𝗌𝖺 𝗍𝗎 𝗅𝗅𝖺𝗏𝖾 𝖽𝖾 𝖺𝖼𝖈𝖾𝗌𝗈:\n\n"
        f"{FORMAT_CHECK_EMOJI} | 𝗙𝗼𝗿𝗺𝗮𝘁𝗼: NK-123456789-10D\n\n\n"
        f"{HELP_EMOJI} | ¿𝗖𝗼𝗺𝗼 𝗰𝗮𝗻𝗷𝗲𝗮𝗿?\n\n"
        "𝖤𝗃𝖾𝗆𝗉𝗅𝗈: /claim NK-XXXXXXXXX-10D\n\n\n"
        f"{WARNING_KEY_EMOJI} 𝗘𝗻𝘃𝗶𝗮𝗹𝗮 𝗰𝗼𝗺𝗼 𝗺𝗲𝗻𝘀𝗮𝗷𝗲 𝗱𝗲 𝘁𝗲𝘅𝘁𝗼 ( 𝗖𝗼𝗺𝗮𝗻𝗱𝗼 + 𝗞𝗲𝘆 )"
    )

# =====================================================================
# DESCARGA DE COOKIE EN .TXT
# =====================================================================
async def handle_cookie_txt_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id

    pending = user_pending_verification.get(user_id)
    if not pending or not pending.get("account"):
        await query.answer("⚠️ No hay una cookie activa para descargar.", show_alert=True)
        return

    await query.answer("🍪 Generando archivo .txt...")
    account_content = pending["account"]
    country = pending.get("country", "XX").upper()

    cookie_body = account_content
    if "Cookie:" in account_content:
        cookie_body = account_content.split("Cookie:", 1)[1].strip()

    buf = io.BytesIO(cookie_body.encode("utf-8"))
    buf.name = f"netflix_cookie_{country}.txt"

    caption = (
        f"🍪 <b>Cookie Netflix ({country})</b>\n"
        "Impórtala en tu extensión en modo incógnito y luego envía <code>/working</code> o <code>/notworking</code> con captura."
    )
    await context.bot.send_document(
        chat_id=query.message.chat.id,
        document=InputFile(buf, filename=buf.name),
        caption=caption,
        parse_mode="HTML",
    )

# =====================================================================
# LÓGICA DE PAGOS CON TELEGRAM STARS (XTR)
# =====================================================================
async def handle_menu_comprar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    chat_id = query.message.chat_id
    
    # 15 Stars por 30 días VIP
    prices = [LabeledPrice("Membresía VIP Netflix (30 Días)", 15)]
    
    await context.bot.send_invoice(
        chat_id=chat_id,
        title="🍿 SUSCRIPCIÓN NETFLIX VIP (30 DÍAS)",
        description="Acceso ilimitado para generar cuentas automáticas de Netflix durante 30 días.",
        payload="vip_netflix_30d",
        provider_token="",  # Vacío para Stars
        currency="XTR",     
        prices=prices,
        start_parameter="buy-netflix-vip",
        max_tip_amount=0,
        suggested_tip_amounts=[]
    )

async def pre_checkout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    if query.payload == "vip_netflix_30d":
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Error al procesar el pago. Inténtalo de nuevo.")

async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    full_name = html.escape(user.full_name)
    user_mention = f"@{user.username}" if user.username else "Sin username"
    
    days_granted = 30
    stars_paid = update.message.successful_payment.total_amount
    
    # Sumar los 30 días automáticamente al sistema
    now = datetime.now()
    current_expiry = user_active_subscriptions.get(user_id)
    if current_expiry and current_expiry > now:
        new_expiry = current_expiry + timedelta(days=days_granted)
    else:
        new_expiry = now + timedelta(days=days_granted)

    user_active_subscriptions[user_id] = new_expiry
    save_subscriptions(user_active_subscriptions)
    expires_str = new_expiry.strftime("%Y-%m-%d %H:%M")

    # Reporte automático al canal de logs
    log_msg_payment = (
        f'<tg-emoji emoji-id="5316698440434989602">🌟</tg-emoji> <b>COMPRA AUTOMÁTICA (TELEGRAM STARS)</b>\n'
        "═══════════════════════\n"
        f'<tg-emoji emoji-id="5319007286004299794">👤</tg-emoji> <b>Cliente:</b> {full_name} <code>({user_mention})</code>\n'
        f'<tg-emoji emoji-id="5843539826409740402">📌</tg-emoji> <b>Telegram ID:</b> <code>{user_id}</code>\n'
        f'<tg-emoji emoji-id="5454386656628991407">💰</tg-emoji> <b>Pagado:</b> <b>{stars_paid} Stars 🌟</b>\n'
        f'<tg-emoji emoji-id="5408850391154569842">⏳</tg-emoji> <b>Plan:</b> <b>{days_granted} Días VIP</b>\n'
        f'<tg-emoji emoji-id="5206607081334906820">🔒</tg-emoji> <b>Vence:</b> <code>{expires_str}</code>\n'
        "═══════════════════════"
    )
    try:
        await context.bot.send_message(chat_id=LOGS_CHANNEL_ID, text=log_msg_payment, parse_mode="HTML")
    except Exception as e:
        print(f"Error enviando log de pago Stars: {e}")

    # Confirmación al cliente
    success_text = (
        f'<tg-emoji emoji-id="5316698440434989602">🌟</tg-emoji> <b>¡PAGO RECIBIDO CON ÉXITO!</b> <tg-emoji emoji-id="5398124642340717588">✅</tg-emoji>\n'
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Se han activado <b>{days_granted} días VIP</b> automáticamente en tu cuenta.\n"
        f"⏳ <b>Válido hasta:</b> <code>{expires_str}</code>\n\n"
        f"👇 <i>Ya puedes generar tus cuentas Netflix desde el menú principal.</i>"
    )
    chat = update.effective_chat
    await safe_delete_message(chat, update.message.message_id)
    prev_msg_id = last_bot_messages.get(user_id)
    await send_or_update_video_panel(context.bot, chat.id, user_id, success_text, build_back_to_menu_keyboard(), prev_msg_id)

# =====================================================================
# COMANDO /difusion (Mensaje masivo con soporte de Emojis Custom HTML)
# =====================================================================
async def cmd_difusion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return

    message_text = " ".join(context.args)
    if not message_text:
        await update.message.reply_text(
            "⚠️ <b>Uso correcto:</b>\n<code>/difusion Tu mensaje aquí con emojis custom...</code>",
            parse_mode="HTML"
        )
        return

    users = load_users()
    if not users:
        await update.message.reply_text("❌ No hay usuarios registrados en la base de datos todavía.")
        return

    exitosos_count = 0
    bloqueados = 0

    status_msg = await update.message.reply_text(f"🚀 Iniciando difusión a <code>{len(users)}</code> usuarios...", parse_mode="HTML")

    for uid in users:
        try:
            await context.bot.send_message(
                chat_id=int(uid),
                text=message_text,
                parse_mode="HTML"
            )
            exitosos_count += 1
        except Exception:
            bloqueados += 1

    await status_msg.edit_text(
        f"✅ <b>¡Difusión completada!</b>\n\n"
        f"📨 Enviados con éxito: <b>{exitosos_count}</b>\n"
        f"🚫 Bloqueados / Inactivos: <b>{bloqueados}</b>",
        parse_mode="HTML"
    )

# =====================================================================
# COMANDO /stats (Panel rápido de administración)
# =====================================================================
async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return

    now = datetime.now()
    total_users = len(set(load_users()) | known_users)
    active_vip = sum(1 for exp in user_active_subscriptions.values() if exp > now)

    keys_db = load_keys()
    keys_free = sum(1 for data in keys_db.values() if not data.get("used", False))
    keys_used = sum(1 for data in keys_db.values() if data.get("used", False))

    accounts_db = load_accounts_db()
    total_slots = 0
    total_accounts = 0
    for accs in accounts_db.values():
        total_accounts += len(accs)
        for acc in accs:
            total_slots += 2 if isinstance(acc, str) else acc.get("slots_left", 2)

    claimed_count = len(claimed_users_db)

    stats_text = (
        f"{POPCORN_EMOJI} <b>PANEL RÁPIDO — TEAM NEXUS</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 <b>Usuarios registrados:</b> <code>{total_users}</code>\n"
        f"🌟 <b>VIP activos:</b> <code>{active_vip}</code>\n"
        f"🎟️ <b>Usuarios con key canjeada:</b> <code>{claimed_count}</code>\n\n"
        f"🔑 <b>Keys libres:</b> <code>{keys_free}</code> | <b>Usadas:</b> <code>{keys_used}</code>\n"
        f"📦 <b>Stock cuentas:</b> <code>{total_accounts}</code> (<b>{total_slots}</b> slots)"
    )
    await update.message.reply_text(stats_text, parse_mode="HTML")

# =====================================================================
# COMANDO /claim (Canjear Key de Acceso - Máximo 1 por usuario)
# =====================================================================
async def claim_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username or user.first_name
    full_name = html.escape(user.full_name)
    user_mention = f"@{user.username}" if user.username else "Sin username"

    if user_id != ADMIN_USER_ID and user_id in claimed_users_db:
        prev_key = html.escape(str(claimed_users_db[user_id].get("key", "N/A")))
        await update.message.reply_text(
            f'{RESTRICTED_EMOJI} <b>Solo puedes canjear una key por cuenta.</b>\n'
            f'Ya utilizaste <code>{prev_key}</code>. Si necesitas otro acceso, pide a soporte o compra VIP.',
            parse_mode="HTML"
        )
        return

    args = context.args
    if not args:
        await update.message.reply_text(
            '<tg-emoji emoji-id="5420323339723881652">⚠️</tg-emoji> <b>Debes ingresar una key.</b>\n'
            '<i>Ejemplo:</i> <code>/claim NK-123456789-10D</code>',
            parse_mode="HTML"
        )
        return

    key_code = args[0].strip()
    keys_db = load_keys()

    if key_code not in keys_db:
        await update.message.reply_text(
            '<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji> <b>La key ingresada no existe.</b> Verifica que esté escrita correctamente.',
            parse_mode="HTML"
        )
        return

    key_data = keys_db[key_code]
    if key_data.get("used", False):
        await update.message.reply_text(
            '<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji> <b>Esta key ya fue utilizada anteriormente.</b>',
            parse_mode="HTML"
        )
        return

    # Marcar key como usada y registrar candado de 1 key por usuario
    days_granted = key_data.get("days", 10)
    used_at_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    key_data["used"] = True
    key_data["used_by"] = username
    key_data["used_by_id"] = user_id
    key_data["used_at"] = used_at_str
    save_keys(keys_db)

    if user_id != ADMIN_USER_ID:
        claimed_users_db[user_id] = {"key": key_code, "claimed_at": used_at_str}
        save_claimed_users(claimed_users_db)

    # Calcular expiración de la suscripción
    now = datetime.now()
    current_expiry = user_active_subscriptions.get(user_id)
    if current_expiry and current_expiry > now:
        new_expiry = current_expiry + timedelta(days=days_granted)
    else:
        new_expiry = now + timedelta(days=days_granted)

    user_active_subscriptions[user_id] = new_expiry
    save_subscriptions(user_active_subscriptions)

    expires_str = new_expiry.strftime("%Y-%m-%d %H:%M")

    # 🚀 REPORTE AL CANAL DE LOGS CON EMOJIS ID VARIADOS
    log_msg_key = (
        f'<tg-emoji emoji-id="5454386656628991407">🎟️</tg-emoji> <b>𝗣𝗔𝗦𝗘 𝗗𝗘 𝗔𝗖𝗖𝗘𝗦𝗢 𝗔𝗖𝗧𝗜𝗩𝗔𝗗𝗢</b> <tg-emoji emoji-id="5316698440434989602">✨</tg-emoji>\n'
        "═══════════════════════\n"
        f'<tg-emoji emoji-id="5319007286004299794">👤</tg-emoji> <b>Usuario:</b> {full_name} <code>({user_mention})</code>\n'
        f'<tg-emoji emoji-id="5843539826409740402">📌</tg-emoji> <b>Telegram ID:</b> <code>{user_id}</code>\n'
        f'<tg-emoji emoji-id="5408850391154569842">⏳</tg-emoji> <b>Duración:</b> <b>{days_granted} Días</b>\n'
        f'<tg-emoji emoji-id="5206607081334906820">🔒</tg-emoji> <b>Expiración:</b> <code>{expires_str}</code>\n'
        "═══════════════════════\n"
        f'<tg-emoji emoji-id="5398124642340717588">🚀</tg-emoji> <i>Suscripción enlazada con éxito al núcleo.</i>'
    )

    try:
        await context.bot.send_message(chat_id=LOGS_CHANNEL_ID, text=log_msg_key, parse_mode="HTML")
    except Exception as e:
        print(f"Error enviando log de key al canal: {e}")

    # Respuesta de éxito al usuario
    success_text = (
        f'<tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji> <b>¡MEMBRESÍA ACTIVADA EXITOSAMENTE!</b> <tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji>\n'
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f'<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji> Se han acreditado <b>{days_granted} días</b> a tu cuenta.\n'
        f'<tg-emoji emoji-id="5395444784611480792">⏳</tg-emoji> <b>Válido hasta:</b> <code>{expires_str}</code>\n\n'
        f'<tg-emoji emoji-id="5316815985099946114">👇</tg-emoji> Ya puedes generar tus cuentas desde el menú principal.'
    )
    
    chat = update.effective_chat
    await safe_delete_message(chat, update.message.message_id)
    prev_msg_id = last_bot_messages.get(user_id)
    await send_or_update_video_panel(context.bot, chat.id, user_id, success_text, build_back_to_menu_keyboard(), prev_msg_id)

# =====================================================================
# COMANDO /limpiar (Elimina todo el stock de cuentas de golpe)
# =====================================================================
async def cmd_limpiar_stock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        await update.message.reply_text(
            f'<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji> <b>Este comando es exclusivo para el administrador.</b>', 
            parse_mode="HTML"
        )
        return

    db = load_accounts_db()
    total_borradas = sum(len(accs) for accs in db.values())
    save_accounts_db({})

    await update.message.reply_text(
        f'<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji> <b>¡STOCK REINICIADO POR COMPLETO!</b>\n'
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f'🗑️ Se han eliminado <code>{total_borradas}</code> cuentas de la base de datos.\n\n'
        '📦 <i>Ya puedes volver a subir tu archivo .zip con cuentas nuevas y frescas.</i>',
        parse_mode="HTML"
    )

# =====================================================================
# COMANDO /stock y /testlog
# =====================================================================
async def stock_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        await update.message.reply_text(f'<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji> <b>Este comando es exclusivo para el administrador.</b>', parse_mode="HTML")
        return

    accounts_db = load_accounts_db()
    if not accounts_db:
        await update.message.reply_text(f'<tg-emoji emoji-id="5355012477883004708">📺</tg-emoji> <b>STOCK DE CUENTAS</b>\n━━━━━━━━━━━━━━━━━━━━\n\n{WARNING_GEN_EMOJI} No hay cuentas cargadas actualmente.', parse_mode="HTML")
        return

    stock_lines = []
    total_accounts = 0

    for country_code in sorted(accounts_db.keys()):
        count = len(accounts_db[country_code])
        if count > 0:
            total_accounts += count
            country_name = country_code.upper()
            stock_lines.append(f'<tg-emoji emoji-id="6089102352470512120">🌐</tg-emoji> <b>{country_name}:</b> <tg-emoji emoji-id="5454017890736945389">🧧</tg-emoji> <code>{count}</code> cuentas')

    stock_output = "\n".join(stock_lines) if stock_lines else f'{WARNING_GEN_EMOJI} Sin stock disponible.'
    
    response_msg = (
        f'<tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji> <b>STOCK DE CUENTAS POR PAÍS</b> <tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji>\n'
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"{stock_output}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f'{AUTH_CHECK_EMOJI} <b>Total disponible:</b> <code>{total_accounts}</code>'
    )
    await update.message.reply_text(response_msg, parse_mode="HTML")

async def cmd_testlog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return
    
    try:
        await context.bot.send_message(
            chat_id=LOGS_CHANNEL_ID, 
            text="🧪 <b>PRUEBA DE LOG DIRECTA</b>\nSi lees esto, el bot tiene acceso perfecto al canal.", 
            parse_mode="HTML"
        )
        await update.message.reply_text("✅ ¡Mensaje de prueba enviado al canal con éxito!")
    except Exception as e:
        await update.message.reply_text(f"❌ FALLÓ EL ENVÍO:\n<code>{e}</code>", parse_mode="HTML")

# =====================================================================
# OTROS COMANDOS DE ADMIN (/llaves, /limpiar, /genkey, /importar, /revocar)
# =====================================================================
async def cmd_llaves(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        await update.message.reply_text(f'<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji> <b>Este comando es exclusivo para el administrador.</b>', parse_mode="HTML")
        return

    keys_db = load_keys()
    if not keys_db:
        await update.message.reply_text(f'<tg-emoji emoji-id="5355012477883004708">📺</tg-emoji> <b>BASE DE KEYS</b>\n━━━━━━━━━━━━━━━━━━━━\n\n{WARNING_GEN_EMOJI} No hay keys registradas.', parse_mode="HTML")
        return

    available_lines, used_lines = [], []
    for key_code, data in keys_db.items():
        days = data.get("days", 10)
        if not data.get("used", False):
            available_lines.append(f'<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji> <code>{key_code}</code> ({days}d)')
        else:
            used_by = data.get("used_by", "Desconocido")
            used_lines.append(f'<tg-emoji emoji-id="6100512908049911009">⚠️</tg-emoji> <code>{key_code}</code> ➔ 👤 <b>{used_by}</b>')

    avail_text = "\n".join(available_lines) if available_lines else "<i>Ninguna disponible</i>"
    used_text = "\n".join(used_lines) if used_lines else "<i>Ninguna usada todavía</i>"

    report_msg = (
        f'<tg-emoji emoji-id="5454386656628991407">🔑</tg-emoji> <b>ESTADO DE KEYS - SISTEMA</b>\n'
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f'🟢 <b>DISPONIBLES ({len(available_lines)}):</b>\n{avail_text}\n\n'
        "━━━━━━━━━━━━━━━━━━━━\n"
        f'🔴 <b>USADAS ({len(used_lines)}):</b>\n{used_text}'
    )
    await update.message.reply_text(report_msg, parse_mode="HTML")

async def cmd_genkey(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global CACHED_VIDEO_FILE_ID
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID: return
    
    args = context.args
    amount = int(args[0]) if len(args) >= 1 and args[0].isdigit() else 1
    days = int(args[1]) if len(args) >= 2 and args[1].isdigit() else 10
        
    keys_generated = generate_batch_keys(amount, days)
    pub_date = datetime.now().strftime("%B %d, %Y")
    keys_text_block = "\n".join([f"{AUTH_CHECK_EMOJI}  <code>{k}</code>" for k in keys_generated])
    
    response_message = (
        f"{KEY_TITLE_EMOJI} ネク 𝗡𝗘𝗧𝗙𝗟𝗜𝗫 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 — 𝗔𝗖𝗖𝗘𝗦𝗦 𝗞𝗘𝗬𝗦\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📦 | 𝗔𝗺𝗼𝘂𝗻𝘁: {amount} 𝖪𝖾𝗒𝗌\n"
        f"📅 | 𝗠𝗲𝗺𝗯𝗲𝗿𝘀𝗵𝗶𝗽:   {days} 𝖣𝖺𝗒𝗌\n"
        f"⏰ | 𝗣𝘂𝗯𝗹𝗶𝘀𝗵𝗲𝗱: {pub_date}\n\n"
        f"{keys_text_block}\n\n"
        f"{TV_EMOJI} 𝗕𝗼𝘁: {BOT_USERNAME}\n"
        f"𝗘𝘅𝗮𝗺𝗽𝗹𝗲 : /claim  NK-XXXXXXXXX-{days}D"
    )
    
    if CACHED_VIDEO_FILE_ID:
        await update.message.reply_video(video=CACHED_VIDEO_FILE_ID, caption=response_message, parse_mode="HTML")
    elif os.path.exists(LOCAL_VIDEO_PATH):
        with open(LOCAL_VIDEO_PATH, "rb") as vf:
            msg = await update.message.reply_video(video=vf, caption=response_message, parse_mode="HTML")
            if msg.video: CACHED_VIDEO_FILE_ID = msg.video.file_id
    else:
        await update.message.reply_text(response_message, parse_mode="HTML")

async def cmd_importar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_USER_ID: return
    count, message = import_cookies_from_folder()
    await update.message.reply_text(f"📦 <b>RESULTADO:</b>\n\n{message}", parse_mode="HTML")

async def handle_document_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_USER_ID: return
    document = update.message.document
    if not document.file_name.endswith('.zip'): return
    file = await context.bot.get_file(document.file_id)
    if not os.path.exists("uploaded_cookies"): os.makedirs("uploaded_cookies")
    zip_path = os.path.join("uploaded_cookies", document.file_name)
    await file.download_to_drive(zip_path)
    success, message = handle_zip_upload(zip_path)
    await update.message.reply_text(message, parse_mode="HTML")

async def cmd_revocar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_USER_ID:
        return

    if not context.args:
        await update.message.reply_text("⚠️ <b>Uso correcto:</b> <code>/revocar &lt;Telegram_ID&gt;</code>", parse_mode="HTML")
        return

    target_id_str = context.args[0].strip()
    
    try:
        target_id = int(target_id_str)
    except ValueError:
        await update.message.reply_text("❌ El ID de Telegram debe ser numérico.", parse_mode="HTML")
        return

    keys_db = load_keys()
    revoked_count = 0

    for key_code, key_data in keys_db.items():
        if str(key_data.get("used_by_id")) == str(target_id) or str(key_data.get("used_by")) == target_id_str:
            key_data["used"] = False
            key_data.pop("used_by", None)
            key_data.pop("used_by_id", None)
            key_data.pop("used_at", None)
            revoked_count += 1

    if revoked_count > 0:
        save_keys(keys_db)

    claimed_removed = False
    if target_id in claimed_users_db:
        del claimed_users_db[target_id]
        save_claimed_users(claimed_users_db)
        claimed_removed = True

    sub_removed = False
    if target_id in user_active_subscriptions:
        del user_active_subscriptions[target_id]
        save_subscriptions(user_active_subscriptions)
        sub_removed = True

    if revoked_count > 0 or sub_removed or claimed_removed:
        await update.message.reply_text(
            f"🚫 <b>Acceso Revocado Correctamente</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"Telegram ID: <code>{target_id}</code>\n"
            f"Keys restablecidas: <b>{revoked_count}</b>\n"
            f"Candado de 1 key liberado: <b>{'Sí' if claimed_removed else 'No'}</b>\n"
            f"Suscripción activa eliminada: <b>{'Sí' if sub_removed else 'No'}</b>",
            parse_mode="HTML"
        )
    else:
        await update.message.reply_text(
            f"❌ El usuario <code>{target_id}</code> no tiene keys canjeadas ni suscripciones activas registradas.", 
            parse_mode="HTML"
        )

# =====================================================================
# COMANDOS DE VALIDACIÓN OBLIGATORIA (/working y /notworking + Captura)
# =====================================================================
async def working_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat, user_id = update.effective_chat, update.effective_user.id
    await safe_delete_message(chat, update.message.message_id)
    
    if user_id not in user_pending_verification:
        await update.message.reply_text('<tg-emoji emoji-id="5420323339723881652">⚠️</tg-emoji> No tienes ninguna cuenta pendiente por verificar.')
        return

    user_waiting_for_action[user_id] = "working"
    prev_msg_id = last_bot_messages.get(user_id)
    
    working_text = (
        f'<tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji> <b>VERIFICACIÓN DE CUENTA PREMIUM</b> <tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji>\n'
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f'<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji> <b>¡Excelente! Has indicado que la cuenta funciona al 100%.</b>\n\n'
        f'<tg-emoji emoji-id="5395444784611480792">✏️</tg-emoji> <b>Paso OBLIGATORIO:</b> Envía una <b>CAPTURA DE PANTALLA (FOTO)</b> dentro de la plataforma para registrar tu éxito.\n\n'
        f'<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji> <i>No podrás generar otra cuenta ni moverte de esta pantalla hasta enviar la foto.</i>'
    )
    await send_or_update_video_panel(context.bot, chat.id, user_id, working_text, None, prev_msg_id)

async def notworking_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat, user_id = update.effective_chat, update.effective_user.id
    await safe_delete_message(chat, update.message.message_id)
    
    if user_id not in user_pending_verification:
        await update.message.reply_text('<tg-emoji emoji-id="5420323339723881652">⚠️</tg-emoji> No tienes ninguna cuenta pendiente por reportar.')
        return

    user_waiting_for_action[user_id] = "notworking"
    prev_msg_id = last_bot_messages.get(user_id)
    
    warning_text = (
        f'<tg-emoji emoji-id="6100512908049911009">⚠️</tg-emoji> <b>REPORTE DE CUENTA CAÍDA</b> <tg-emoji emoji-id="6100512908049911009">⚠️</tg-emoji>\n'
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f'<tg-emoji emoji-id="5069081919279334693">🔴</tg-emoji> Has marcado la cuenta como <b>no funcional</b> (ya fue retirada del stock).\n\n'
        f'<tg-emoji emoji-id="5395444784611480792">✏️</tg-emoji> <b>Evidencia OBLIGATORIA:</b> Envía una <b>CAPTURA DE PANTALLA (FOTO)</b> mostrando el error para liberar tu reemplazo.\n\n'
        f'<tg-emoji emoji-id="5240241223632954241">🚫</tg-emoji> <i>Envía la foto para desbloquear el sistema de inmediato.</i>'
    )
    await send_or_update_video_panel(context.bot, chat.id, user_id, warning_text, None, prev_msg_id)

async def handle_photo_proof(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat = update.effective_chat
    user = update.effective_user
    full_name = html.escape(user.full_name)
    user_mention = f"@{user.username}" if user.username else "Sin username"
    
    action_type = user_waiting_for_action.get(user_id)
    
    if action_type:
        photo_file_id = None
        if update.message.photo:
            photo_file_id = update.message.photo[-1].file_id

        try:
            await update.message.delete()
        except Exception:
            pass

        del user_waiting_for_action[user_id]
        prev_msg_id = last_bot_messages.get(user_id)

        if action_type == "working":
            if user_id in user_pending_verification:
                pending_data = user_pending_verification.pop(user_id)
                account_data = pending_data["account"]
                country_data = pending_data["country"]
                
                import re
                email_match = re.search(r"Email:\s*([^\s]+)", account_data) if 're' in globals() else None
                email_val = email_match.group(1) if email_match else "Oculto/Privado"

                save_working_account(country_data, account_data, full_name)
                
                log_msg_account = (
                    f'<tg-emoji emoji-id="5316698440434989602">✨</tg-emoji> <b>𝗦𝗧𝗥𝗘𝗔𝗠𝗜𝗡𝗚 𝗩𝗘𝗥𝗜𝗙𝗜𝗖𝗔𝗗𝗢</b> <tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji>\n'
                    "═══════════════════════\n"
                    f'<tg-emoji emoji-id="5316823376738663082">👤</tg-emoji> <b>Cliente:</b> {full_name} <code>({user_mention})</code>\n'
                    f'<tg-emoji emoji-id="5843539826409740402">📌</tg-emoji> <b>Telegram ID:</b> <code>{user_id}</code>\n'
                    f'<tg-emoji emoji-id="6089102352470512120">🌐</tg-emoji> <b>Región:</b> <b>{country_data.upper()}</b>\n'
                    f'<tg-emoji emoji-id="5395444784611480792">✉️</tg-emoji> <b>Credencial:</b> <code>{email_val}</code>\n'
                    f'<tg-emoji emoji-id="5357587572769967599">⚡</tg-emoji> <b>Estado:</b> <tg-emoji emoji-id="5398124642340717588">🟢</tg-emoji> <b>100% OPERATIVA</b>\n'
                    "═══════════════════════\n"
                    f'<tg-emoji emoji-id="5355012477883004708">📸</tg-emoji> <i>Evidencia gráfica adjunta en el sistema.</i>'
                )
                
                try:
                    if photo_file_id:
                        await context.bot.send_photo(chat_id=LOGS_CHANNEL_ID, photo=photo_file_id, caption=log_msg_account, parse_mode="HTML")
                    else:
                        await context.bot.send_message(chat_id=LOGS_CHANNEL_ID, text=log_msg_account, parse_mode="HTML")
                except Exception as e:
                    print(f"Error enviando log working: {e}")

            approved_text = (
                f'<tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji> <b>¡EVIDENCIA RECIBIDA CON ÉXITO!</b> <tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji>\n'
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f'<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji> Cuenta validada y registrada correctamente. ¡A disfrutar del streaming!\n\n'
                f'<tg-emoji emoji-id="5316815985099946114">👇</tg-emoji> <b>Haz clic abajo para volver al menú:</b>'
            )
            await send_or_update_video_panel(context.bot, chat.id, user_id, approved_text, build_back_to_menu_keyboard(), prev_msg_id)

        elif action_type == "notworking":
            country_data = "DESCONOCIDO"
            email_val = "N/A"
            if user_id in user_pending_verification:
                pending_data = user_pending_verification.pop(user_id)
                account_data = pending_data["account"]
                country_data = pending_data["country"]
                import re
                email_match = re.search(r"Email:\s*([^\s]+)", account_data) if 're' in globals() else None
                email_val = email_match.group(1) if email_match else "Oculto/Privado"

            log_msg_notworking = (
                f'<tg-emoji emoji-id="5440660757194744323">🚨</tg-emoji> <b>𝗔𝗟𝗘𝗥𝗧𝗔: 𝗖𝗔Í𝗗𝗔 𝗗𝗘 𝗦𝗧𝗢𝗖𝗞</b> <tg-emoji emoji-id="5420323339723881652">⚠️</tg-emoji>\n'
                "═══════════════════════\n"
                f'<tg-emoji emoji-id="5316823376738663082">👤</tg-emoji> <b>Cliente:</b> {full_name} <code>({user_mention})</code>\n'
                f'<tg-emoji emoji-id="5843539826409740402">📌</tg-emoji> <b>Telegram ID:</b> <code>{user_id}</code>\n'
                f'<tg-emoji emoji-id="6089102352470512120">🌐</tg-emoji> <b>Región:</b> <b>{country_data.upper()}</b>\n'
                f'<tg-emoji emoji-id="5395444784611480792">✉️</tg-emoji> <b>Credencial:</b> <code>{email_val}</code>\n'
                f'<tg-emoji emoji-id="5447644880824181073">⚡</tg-emoji> <b>Estado:</b> <tg-emoji emoji-id="5069081919279334693">🔴</tg-emoji> <b>REPORTADA / MUERTA</b>\n'
                "═══════════════════════\n"
                f'<tg-emoji emoji-id="5355012477883004708">📸</tg-emoji> <i>Captura de error adjunta.</i>\n\n'
                f'<tg-emoji emoji-id="5240241223632954241">♻️</tg-emoji> <i>Descartando del sistema y desplegando reemplazo...</i>'
            )

            try:
                if photo_file_id:
                    await context.bot.send_photo(chat_id=LOGS_CHANNEL_ID, photo=photo_file_id, caption=log_msg_notworking, parse_mode="HTML")
                else:
                    await context.bot.send_message(chat_id=LOGS_CHANNEL_ID, text=log_msg_notworking, parse_mode="HTML")
            except Exception as e:
                print(f"Error enviando log notworking: {e}")

            approved_text = (
                f'<tg-emoji emoji-id="5454386656628991407">🔑</tg-emoji> <b>¡REPORTE PROCESADO CON ÉXITO!</b> <tg-emoji emoji-id="5454386656628991407">🔑</tg-emoji>\n'
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f'<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji> Captura aprobada. El stock defectuoso ha sido descartado del sistema.\n\n'
                f'<tg-emoji emoji-id="5316815985099946114">👇</tg-emoji> <b>Genera tu nueva cuenta desde el menú:</b>'
            )
            await send_or_update_video_panel(context.bot, chat.id, user_id, approved_text, build_back_to_menu_keyboard(), prev_msg_id)

# =====================================================================
# HANDLERS PRINCIPALES
# =====================================================================
async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, chat = update.effective_user, update.effective_chat
    user_id, username = user.id, user.username or user.first_name

    await safe_delete_message(chat, update.message.message_id)

    # Registrar usuario para difusión
    if user_id not in registered_users:
        registered_users.add(user_id)
        save_users(list(registered_users))

    if user_id in user_pending_verification:
        pending = user_pending_verification[user_id]
        prev_msg_id = last_bot_messages.get(user_id)
        await send_or_update_video_panel(context.bot, chat.id, user_id, pending["panel_text"], pending["markup"], prev_msg_id)
        return

    if user_id in last_bot_messages:
        await safe_delete_message(chat, last_bot_messages[user_id])

    if await check_full_membership(context.bot, user_id):
        known_users.add(user_id)
        if user_id in user_leaving_history: del user_leaving_history[user_id]
        text_panel = build_authorized_panel(user_id) if has_active_access(user_id) else build_key_panel_text()
        reply_markup = build_main_menu_keyboard() if has_active_access(user_id) else build_key_menu_keyboard()
        await send_or_update_video_panel(context.bot, chat.id, user_id, text_panel, reply_markup)
    else:
        is_new = user_id not in known_users
        if not is_new and user_id not in user_leaving_history: user_leaving_history[user_id] = datetime.now().strftime("%Y-%m-%d %H:%M")
        await send_or_update_video_panel(context.bot, chat.id, user_id, build_denied_message(username, user_id, is_new), build_verification_keyboard())

async def verify_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query, user, chat = update.callback_query, update.callback_query.from_user, update.callback_query.message.chat
    user_id, username = user.id, user.username or user.first_name

    if await check_full_membership(context.bot, user_id):
        await query.answer()
        known_users.add(user_id)
        if user_id in user_leaving_history: del user_leaving_history[user_id]
        text_panel = build_authorized_panel(user_id) if has_active_access(user_id) else build_key_panel_text()
        reply_markup = build_main_menu_keyboard() if has_active_access(user_id) else build_key_menu_keyboard()
        await send_or_update_video_panel(context.bot, chat.id, user_id, text_panel, reply_markup, query.message.message_id)
    else:
        is_new = user_id not in known_users
        if not is_new and user_id not in user_leaving_history: user_leaving_history[user_id] = datetime.now().strftime("%Y-%m-%d %H:%M")
        await query.answer("❌ Aún no te has unido a ambos chats.", show_alert=True)
        await send_or_update_video_panel(context.bot, chat.id, user_id, build_denied_message(username, user_id, is_new), build_verification_keyboard(), query.message.message_id)

async def menu_callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    chat_id = query.message.chat.id
    msg_id = query.message.message_id
    data = query.data

    if user_id in user_waiting_for_action:
        await query.answer("📸 OBLIGATORIO: Envía primero una captura de pantalla de evidencia.", show_alert=True)
        return

    if user_id in user_pending_verification and data in ["back_to_menu", "menu_generar"]:
        await query.answer("⚠️ Debes verificar la cuenta actual escribiendo /working o /notworking antes de continuar.", show_alert=True)
        pending = user_pending_verification[user_id]
        await send_or_update_video_panel(context.bot, chat_id, user_id, pending["panel_text"], pending["markup"], msg_id)
        return

    await query.answer()

    if data == "menu_generar":
        await send_or_update_video_panel(context.bot, chat_id, user_id, get_country_selection_text(page=1), build_country_keyboard(page=1), msg_id)
    elif data == "country_page_1":
        await send_or_update_video_panel(context.bot, chat_id, user_id, get_country_selection_text(page=1), build_country_keyboard(page=1), msg_id)
    elif data == "country_page_2":
        await send_or_update_video_panel(context.bot, chat_id, user_id, get_country_selection_text(page=2), build_country_keyboard(page=2), msg_id)
    elif data.startswith("country_"):
        country_code = data.split("_")[1]
        account_content = pop_account_for_country(country_code)
        
        if account_content:
            panel_text, markup = build_account_panel_text(account_content)
            user_pending_verification[user_id] = {
                "country": country_code,
                "account": account_content,
                "panel_text": panel_text,
                "markup": markup
            }
        else:
            panel_text = "❌ <b>¡STOCK AGOTADO!</b>\n━━━━━━━━━━━━━━━━━━━━\n\n⚠️ No hay cuentas disponibles para este país."
            markup = build_back_to_menu_keyboard()
            
        await send_or_update_video_panel(context.bot, chat_id, user_id, panel_text, markup, msg_id)
    elif data == "menu_idioma":
        await send_or_update_video_panel(context.bot, chat_id, user_id, build_language_menu_text(user_id), build_language_keyboard(), msg_id)
    elif data.startswith("set_lang_"):
        user_languages[user_id] = data.split("_")[2]
        text_panel = build_authorized_panel(user_id) if has_active_access(user_id) else build_key_panel_text()
        reply_markup = build_main_menu_keyboard() if has_active_access(user_id) else build_key_menu_keyboard()
        await send_or_update_video_panel(context.bot, chat_id, user_id, text_panel, reply_markup, msg_id)
    elif data == "back_to_menu":
        text_panel = build_authorized_panel(user_id) if has_active_access(user_id) else build_key_panel_text()
        reply_markup = build_main_menu_keyboard() if has_active_access(user_id) else build_key_menu_keyboard()
        await send_or_update_video_panel(context.bot, chat_id, user_id, text_panel, reply_markup, msg_id)

if __name__ == "__main__":
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("genkey", cmd_genkey))
    app.add_handler(CommandHandler("llaves", cmd_llaves))
    app.add_handler(CommandHandler("claim", claim_command))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("limpiar", cmd_limpiar_stock))
    app.add_handler(CommandHandler("revocar", cmd_revocar))
    app.add_handler(CommandHandler("testlog", cmd_testlog))
    app.add_handler(CommandHandler("importar", cmd_importar))
    app.add_handler(CommandHandler("stock", stock_command))
    app.add_handler(CommandHandler("working", working_command))
    app.add_handler(CommandHandler("notworking", notworking_command))
    app.add_handler(CommandHandler("difusion", cmd_difusion)) # 🟢 Comando de difusión registrado
    
    # Manejadores de pago con Telegram Stars
    app.add_handler(CallbackQueryHandler(handle_menu_comprar, pattern="^menu_comprar$"))
    app.add_handler(PreCheckoutQueryHandler(pre_checkout_callback))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))

    app.add_handler(CallbackQueryHandler(handle_cookie_txt_callback, pattern="^account_cookie_txt$"))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo_proof))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document_upload))
    app.add_handler(CallbackQueryHandler(verify_callback, pattern="^verify_join$"))
    app.add_handler(CallbackQueryHandler(menu_callbacks, pattern="^(menu_|set_lang_|back_to_menu|country_)"))
    
    print("🤖 Bot corriendo al 100% con /stats, candado de 1 key por usuario, colores y difusión...")
    app.run_polling()
