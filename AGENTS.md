# AGENTS.md - System Wytycznych Projektowych

## Cel Projektu
Dashboard do monitorowania zużycia kont agentów AI (Claude, Codex) w czasie rzeczywistym.

## Stack Technologiczny
- **Backend**: Python (Flask)
- **Frontend**: HTML5, Vanilla JavaScript, CSS3
- **Design System**: Cinematic Matrix (Tailwind + Custom 3D Utilities)
- **Deployment**: Docker Compose

## Konwencje i Zasady
- Komunikacja z użytkownikiem: Język polski.
- Styl wizualny: Cinematic Matrix (głęboka czerń, szmaragdowe gradienty, efekty 3D).
- Struktura: `dashboard/` zawiera logikę serwera i pliki UI.

## Kluczowe Pliki
- `dashboard/dashboard.html`: Główny widok dashboardu (HTML/JS/CSS).
- `dashboard/server.py`: Serwer Flask obsługujący pobieranie danych.
- `config/accounts.json`: Główna konfiguracja kont i mapowanie profili.
- `dashboard/antigravity.html`: Narzędzie do diagnostyki surowych danych API.

## Główne Komendy
- Uruchomienie lokalne: `python dashboard/server.py`
- Budowanie Docker: `docker compose up -d --build`
