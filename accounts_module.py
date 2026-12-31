import os
import json
import re
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

# Directorio persistente en Railway (/app/data) o local
DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
ACCOUNTS_DB_FILE = os.path.join(DATA_DIR, "accounts_database.json")
WORKING_DB_FILE = os.path.join(DATA_DIR, "working_accounts.json")
ACCOUNTS_FILE = ACCOUNTS_DB_FILE  # Compatibilidad total con el importador ZIP

# Diccionario completo de mapeo de banderas oficiales para cada código corto
COUNTRY_FLAGS = {
    "ar": "🇦🇷", "br": "🇧🇷", "cl": "🇨🇱", "co": "🇨🇴", "de": "🇩🇪",
    "es": "🇪🇸", "fr": "🇫🇷", "gb": "🇬🇧", "in": "🇮🇳", "it": "🇮🇹",
    "kr": "🇰🇷", "lk": "🇱🇰", "mt": "🇲🇹", "my": "🇲🇾", "ng": "🇳🇬",
    "ph": "🇵🇭", "th": "🇹🇭", "tr": "🇹🇷", "ug": "🇺🇬", "us": "🇺🇸",
    "mx": "🇲🇽", "pe": "🇵🇪", "jp": "🇯🇵", "ca": "🇨🇦", "au": "🇦🇺",
    "id": "🇮🇩", "ro": "🇷🇴", "se": "🇸🇪", "hu": "🇭🇺", "ae": "🇦🇪",
    "fi": "🇫🇮", "ch": "🇨🇭", "gr": "🇬🇷", "bg": "🇧🇬", "cz": "🇨🇿",
    "hr": "🇭🇷", "pg": "🇵🇬", "bj": "🇧🇯", "ad": "🇦🇩", "cv": "🇨🇻", "bh": "🇧🇭"
}

def get_country_flag(code: str) -> str:
    return COUNTRY_FLAGS.get(code.lower(), "🌐")

def load_accounts_db():
    if not os.path.exists(ACCOUNTS_FILE):
        return {}
    try:
        with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_accounts_db(db):
    with open(ACCOUNTS_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=4, ensure_ascii=False)

def save_working_account(country_code: str, account_content: str, username: str):
    """Guarda las cuentas confirmadas como /working en un registro aparte."""
    data = []
    if os.path.exists(WORKING_DB_FILE):
        try:
            with open(WORKING_DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = []
    data.append({
        "country": country_code.upper(),
        "claimed_by": username,
        "account": account_content
    })
    with open(WORKING_DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def get_country_selection_text(page=1):
    world_emoji = '<tg-emoji emoji-id="6089102352470512120">🌎</tg-emoji>'
    warning_emoji = '<tg-emoji emoji-id="5420323339723881652">⚠️</tg-emoji>'
    red_packet_emoji = '<tg-emoji emoji-id="5454017890736945389">🧧</tg-emoji>'
    popcorn_emoji = '<tg-emoji emoji-id="5408850391154569842">🍿</tg-emoji>'
    point_emoji = '<tg-emoji emoji-id="5316815985099946114">👇</tg-emoji>'

    return (
        f"{popcorn_emoji} <b>SELECCIONA TU PAÍS (NETFLIX)</b> {popcorn_emoji}\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"{warning_emoji} | <b>NOTA TÉCNICA:</b> Elige preferiblemente tu país o región para evitar geobloqueos.\n\n"
        f"{red_packet_emoji} {point_emoji} <b>Elige la región de la cuenta que deseas generar:</b>"
    )

def build_country_keyboard(page=1):
    accounts_db = load_accounts_db()
    available_countries = []
    
    for code, accs in accounts_db.items():
        if len(accs) > 0:
            available_countries.append(code.upper())
    available_countries.sort()

    keyboard = []
    row = []
    
    for country in available_countries:
        flag = get_country_flag(country)
        country_accs = accounts_db.get(country.lower(), [])
        
        # Sumar el stock total considerando los slots restantes de cada cuenta
        total_effective_stock = 0
        for acc in country_accs:
            if isinstance(acc, str):
                total_effective_stock += 2
            else:
                total_effective_stock += acc.get("slots_left", 2)
        
        button_text = f"{flag} {country} [{total_effective_stock}]"
        callback_data = f"country_{country.lower()}"
        
        row.append(InlineKeyboardButton(button_text, callback_data=callback_data, api_kwargs={"style": "primary"}))
        
        if len(row) == 4:
            keyboard.append(row)
            row = []
            
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("🔙 VOLVER AL MENÚ", callback_data="back_to_menu", api_kwargs={"style": "danger"})])
    
    return InlineKeyboardMarkup(keyboard)

def pop_account_for_country(country_code: str):
    """
    Sistema de 2 slots:
    - Primer uso: Entrega la cuenta pero le resta 1 slot y la deja guardada.
    - Segundo uso: Entrega la cuenta y la elimina definitivamente del JSON.
    """
    db = load_accounts_db()
    country_key = country_code.lower()
    
    if country_key not in db or len(db[country_key]) == 0:
        return None

    account_entry = db[country_key][0]

    # Compatibilidad con cuentas antiguas (string plano) o formato de diccionario con slots
    if isinstance(account_entry, str):
        account_content = account_entry
        slots_left = 1  # Como ya se usó una vez al entregarla ahora, le queda 1 uso más
    else:
        account_content = account_entry["account_data"]
        slots_left = account_entry.get("slots_left", 2) - 1

    # Si aún le queda 1 uso más, actualizamos el slot en la misma posición sin borrarla
    if slots_left > 0:
        db[country_key][0] = {
            "account_data": account_content,
            "slots_left": slots_left
        }
    else:
        # Si ya cumplió sus 2 usos, la eliminamos por completo del stock
        db[country_key].pop(0)

    save_accounts_db(db)
    return account_content

def parse_account_details(content: str):
    data = {
        "plan": "Premium",
        "payment": "CC",
        "streams": "4",
        "country": "DESCONOCIDO",
        "pc_link": "https://netflix.com",
        "phone_link": "https://netflix.com",
        "tv_link": "https://netflix.com"
    }
    
    c_match = re.search(r"Country:\s*([A-Za-z]{2})", content)
    if c_match: data["country"] = c_match.group(1).upper()
        
    p_match = re.search(r"Plan:\s*(.*)", content)
    if p_match: data["plan"] = p_match.group(1).strip()
        
    pay_match = re.search(r"Payment:\s*(.*)", content)
    if pay_match: data["payment"] = pay_match.group(1).strip()
        
    s_match = re.search(r"Streams:\s*(.*)", content)
    if s_match: data["streams"] = s_match.group(1).strip()
        
    pc_match = re.search(r"🖥️ PC Login:\s*(https?://[^\s]+)", content)
    if pc_match: data["pc_link"] = pc_match.group(1).strip()
        
    phone_match = re.search(r"📱 Phone Login:\s*(https?://[^\s]+)", content)
    if phone_match: data["phone_link"] = phone_match.group(1).strip()
        
    tv_match = re.search(r"📺 TV Login:\s*(https?://[^\s]+)", content)
    if tv_match: data["tv_link"] = tv_match.group(1).strip()
        
    return data

def build_account_panel_text(account_content: str) -> tuple:
    details = parse_account_details(account_content)
    
    netflix_logo = '<tg-emoji emoji-id="5355012477883004708">📺</tg-emoji>'
    auth_check = '<tg-emoji emoji-id="5398124642340717588">✅</tg-emoji>'
    user_icon = '<tg-emoji emoji-id="5316823376738663082">👥</tg-emoji>'
    email_icon = '<tg-emoji emoji-id="5454386656628991407">📧</tg-emoji>'
    card_icon = '<tg-emoji emoji-id="5454017890736945389">💳</tg-emoji>'
    world_icon = '<tg-emoji emoji-id="6089102352470512120">🌐</tg-emoji>'
    red_circle = '<tg-emoji emoji-id="5069081919279334693">🔴</tg-emoji>'
    tv_icon = '<tg-emoji emoji-id="5355012477883004708">📺</tg-emoji>'
    warning_emoji = '<tg-emoji emoji-id="5420323339723881652">⚠️</tg-emoji>'
    pin_emoji = '<tg-emoji emoji-id="5395444784611480792">📌</tg-emoji>'
    phone_dev = '<tg-emoji emoji-id="5843539826409740402">📱</tg-emoji>'

    # Extraer el email real de la cuenta para mostrarlo ordenado
    email_match = re.search(r"Email:\s*([^\s]+)", account_content)
    email_val = email_match.group(1) if email_match else "Privado / Oculto"

    text = (
        f"{netflix_logo} <b>Cuenta Netflix generada exitosamente</b> {auth_check}\n\n"
        f"{user_icon} | <b>Estado:</b> Slot Asignado (2 Usos)\n"
        f"{email_icon} | <b>Correo:</b> <code>{email_val}</code>\n"
        f"{card_icon} | <b>Pago:</b> {details['payment']}\n"
        f"{world_icon} | <b>Pais:</b> {details['country']}\n"
        f"{red_circle} | <b>Plan:</b> {details['plan']}\n"
        f"{tv_icon} | <b>Pantallas:</b> {details['streams']}\n\n"
        f"{warning_emoji} | <b>Nota tecnica:</b> Los tokens Mobile pueden invalidarse rapido. Se recomienda usar PC o importar la Cookie en la extension en modo incognito.\n\n"
        f"{pin_emoji} <b>Por favor verifica esta cuenta.</b>\n"
        f"┌─ ¿Funciona? 🟢 /working\n"
        f"└─ ¿No funciona? ❌ /notworking\n\n"
        f"{warning_emoji} <b>Debes adjuntar captura para continuar..</b>\n"
        f"{phone_dev} <b>Desarrollador: @Zzzz_0400</b>"
    )
    
    keyboard = [
        [
            InlineKeyboardButton("MOVIL ↗", url=details['phone_link'], api_kwargs={"style": "primary"}),
            InlineKeyboardButton("PC ↗", url=details['pc_link'], api_kwargs={"style": "primary"})
        ],
        [
            InlineKeyboardButton("SMART TV ↗", url=details['tv_link'], api_kwargs={"style": "primary"}),
            InlineKeyboardButton("COOKIE", callback_data="account_cookie_txt", api_kwargs={"style": "primary"})
        ],
        [InlineKeyboardButton("🔙 VOLVER AL MENÚ", callback_data="back_to_menu", api_kwargs={"style": "danger"})]
    ]
    
    return text, InlineKeyboardMarkup(keyboard)