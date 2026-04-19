import sys
import os
import json

# Dodajemy folder dashboard do path, aby móc importować z server.py
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'dashboard')))

try:
    from server import fetch_claude
    from account_config import load_accounts
    
    print("--- ROZPOCZYNAM TEST LIMITÓW ANTIGRAVITY ---")
    config_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'config', 'accounts.json'))
    accounts = load_accounts(config_path)
    
    # Szukamy konta claude_1
    claude_account = next((a for a in accounts if a.id == 'claude_1'), None)
    
    if not claude_account:
        print("BŁĄD: Nie znaleziono konta claude_1 w configuration.")
        sys.exit(1)
        
    print(f"Pobieram dane dla: {claude_account.label} ({claude_account.expected_email})...")
    
    # Wywołujemy fetch_claude. 
    # Uwaga: server.py powinien mieć dostęp do plików cookie Firefoxa.
    results = fetch_claude(claude_account)
    
    print("\n--- WYNIK PRZETWORZONY (to co widzi dashboard) ---")
    print(json.dumps(results, indent=2))
    
    print("\n[!] Aby zobaczyć SUROWE dane, musielibyśmy dodać print(response.json()) w server.py.")
    print("Właśnie to zrobię w tymczasowej kopii serwera, aby nic nie popsuć.")

except Exception as e:
    print(f"BŁĄD PODCZAS TESTU: {e}")
