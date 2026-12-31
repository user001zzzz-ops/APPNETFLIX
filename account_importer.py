import os
import glob
import re
import zipfile
import shutil

UPLOAD_DIR = "uploaded_cookies/"
EXTRACT_DIR = os.path.join(UPLOAD_DIR, "extracted/")

def process_txt_content(content: str):
    country_match = re.search(r"Country:\s*([A-Za-z]{2})", content)
    if country_match:
        country_code = country_match.group(1).lower()
        return country_code, content.strip()
    return None, None

def load_accounts_db():
    from accounts_module import ACCOUNTS_DB_FILE
    import json
    if not os.path.exists(ACCOUNTS_DB_FILE):
        return {}
    try:
        with open(ACCOUNTS_DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_accounts_db(data):
    from accounts_module import ACCOUNTS_DB_FILE
    import json
    with open(ACCOUNTS_DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def import_cookies_from_folder(folder_path=EXTRACT_DIR):
    if not os.path.exists(folder_path):
        folder_path = UPLOAD_DIR
        if not os.path.exists(folder_path):
            os.makedirs(folder_path)
            return 0, "No hay archivos ni carpetas para importar. Sube un ZIP."

    db = load_accounts_db()
    txt_files = glob.glob(os.path.join(folder_path, "**/*.txt"), recursive=True)
    
    imported_count = 0
    for file_path in txt_files:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
                
            country_code, clean_content = process_txt_content(content)
            
            if country_code and clean_content:
                if country_code not in db:
                    db[country_code] = []
                
                if clean_content not in db[country_code]:
                    db[country_code].append(clean_content)
                    imported_count += 1
        except Exception as e:
            print(f"Error procesando {file_path}: {e}")
            
    save_accounts_db(db)
    return imported_count, f"¡Importación exitosa! Se añadieron {imported_count} cuentas ordenadas por país."

def handle_zip_upload(zip_path: str):
    # 🛑 Limpiamos por completo la carpeta de extracción antes de descomprimir el nuevo ZIP
    if os.path.exists(EXTRACT_DIR):
        try:
            shutil.rmtree(EXTRACT_DIR)
        except Exception as e:
            print(f"Error limpiando directorio anterior: {e}")
            
    os.makedirs(EXTRACT_DIR, exist_ok=True)
        
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            for filename in zip_ref.namelist():
                # Ignorar carpetas y archivos basura del sistema (como __MACOSX o .DS_Store)
                if "__MACOSX" in filename or filename.startswith('.'):
                    continue
                zip_ref.extract(filename, EXTRACT_DIR)
        
        count, msg = import_cookies_from_folder(EXTRACT_DIR)
        
        # 🟢 Mensaje de éxito con tu Custom Emoji ID exacto (5298853345241358103)
        success_msg = (
            f'<tg-emoji emoji-id="5298853345241358103">🗂️</tg-emoji> <b>ZIP procesado correctamente.</b>\n'
            f'━━━━━━━━━━━━━━━━━━━━\n\n'
            f'{msg}'
        )
        return True, success_msg
        
    except Exception as e:
        # 🔴 Mensaje de error con tu Custom Emoji ID exacto (6089253148772274202)
        error_msg = (
            f'<tg-emoji emoji-id="6089253148772274202">❌</tg-emoji> <b>Error al descomprimir el ZIP:</b>\n'
            f'<code>{e}</code>'
        )
        return False, error_msg
