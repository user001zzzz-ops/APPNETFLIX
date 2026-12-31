import os
import json
import random
import requests
from urllib3.exceptions import InsecureRequestWarning

# Importamos las funciones del main.py
from main import (
    cookies_dict_from_netscape,
    has_required_netflix_cookies,
    get_account_page,
    extract_info,
    is_subscribed_account,
    load_proxies  # <-- Importamos la función de proxies de tu main.py
)

requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

def live_clean_accounts_database(accounts_file_path):
    if not os.path.exists(accounts_file_path):
        return 0, 0, 0

    try:
        with open(accounts_file_path, "r", encoding="utf-8") as f:
            accounts_db = json.load(f)
    except Exception:
        return 0, 0, 0

    # Cargamos los proxies del proxy.txt para una verificación real
    proxies = load_proxies(use_proxy=True)
    
    total_checked = 0
    total_alive = 0
    total_dead = 0
    cleaned_db = {}

    for country, acc_list in accounts_db.items():
        alive_accs = []
        for acc_content in acc_list:
            total_checked += 1
            cookies = cookies_dict_from_netscape(acc_content)
            
            if not cookies or not has_required_netflix_cookies(cookies):
                total_dead += 1
                continue

            try:
                session = requests.Session()
                session.cookies.update(cookies)
                
                # Seleccionamos un proxy aleatorio si tienes en proxy.txt para evitar el ban de IP de Railway
                proxy = random.choice(proxies) if proxies else None

                # Verificación usando el motor real y el proxy (si lo hay)
                response_text, status_code, extracted_info = get_account_page(
                    session, proxy=proxy, request_timeout=10, fallback_account_page=False
                )
                
                if status_code == 200 and response_text:
                    info = extracted_info or extract_info(response_text)
                    if info.get("countryOfSignup") and info.get("countryOfSignup") != "null":
                        if is_subscribed_account(info):
                            alive_accs.append(acc_content)
                            total_alive += 1
                        else:
                            total_dead += 1
                    else:
                        total_dead += 1
                else:
                    total_dead += 1
            except Exception:
                total_dead += 1

        if alive_accs:
            cleaned_db[country] = alive_accs

    try:
        with open(accounts_file_path, "w", encoding="utf-8") as f:
            json.dump(cleaned_db, f, indent=4, ensure_ascii=False)
    except Exception:
        pass

    return total_checked, total_alive, total_dead
