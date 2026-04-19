# Dokumentacja Użytkownika — Agents Usage Dashboard (V2)

## 1. Wstęp
System **Agents Usage Dashboard** służy do wizualnego monitorowania limitów na wielu kontach OpenAI Codex oraz Claude. Platforma została zaprojektowana jako panel typu "Head-Up Display", który powinien być stale widoczny na dodatkowym monitorze lub tablecie.

## 2. Kluczowe Elementy Interfejsu

### 2.1. Układ Full-Screen (Pełnoekranowy)
*   **Zero Scrollingu**: Interfejs automatycznie dopasowuje się do wysokości ekranu (`100vh`).
*   **Siatka 3x2**: Karty kont są ułożone w optymalnym układzie 3 kolumny na 2 rzędy, co pozwala na błyskawiczny przegląd 6 kont jednocześnie.

### 2.2. Inteligentne Paski Zużycia (Usage Bars)
Paski postępu na kartach kont (Session oraz Weekly) reagują dynamicznie na poziom zużycia:
*   **Zielony (0-33%)**: Stan bezpieczny.
*   **Żółty (34-66%)**: Ostrzeżenie o zbliżaniu się do połowy limitu.
*   **Czerwony (67-100%)**: Stan krytyczny, blisko blokady konta.
*   **Intensywność**: Im wyższy procent, tym kolor staje się jaśniejszy i bardziej nasycony, a pasek zyskuje subtelną poświatę (glow).

### 2.3. Ranking Resetów (Next Resets)
Sekcja po prawej stronie pokazuje 3 konta, które najszybciej odzyskają limity:
*   **Ranking #1, #2, #3**: Numeracja priorytetowa.
*   **Dynamiczne Tło**: Cała karta resetu wypełnia się kolorem w miarę upływu czasu (okno 5h).
*   **Mapa Ciepła (Heat-map)**: Kolor paska płynnie przechodzi od **Czerwonego** (długi czas oczekiwania) przez **Żółty**, aż do **Zielonego** (reset tuż-tuż).
*   **Czas Resetu**: Wyświetlany jest dokładny czas pozostały (np. `1h 22m`) oraz godzina resetu (np. `13:00`).

## 3. Administracja i Rozwiązywanie Problemów

### 3.1. Logowanie
Jeśli dane na panelu są nieaktualne lub widoczny jest błąd autoryzacji:
1. Otwórz odpowiednią sesję Firefox przez noVNC (porty `5801-5804`).
2. Zaloguj się ponownie na konto.
3. Kliknij przycisk **Refresh** w prawym górnym rogu dashboardu.

### 3.2. Konfiguracja Kont
Wszystkie mapowania znajdują się w pliku `config/accounts.json`. Każde konto jest przypisane do konkretnego profilu Firefox (`firefox_1` do `firefox_4`).

### 3.3. Tryb Live Do Poprawek Wizualnych
Jeśli chcesz szybko poprawiać wygląd dashboardu bez przebudowy obrazu Dockera po każdej zmianie, użyj trybu developerskiego:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d dashboard
```

W tym trybie:
* pliki z katalogu `dashboard/` są podmontowane bezpośrednio do kontenera,
* zmiany w `dashboard/dashboard.html` i `dashboard/cinematic.html` są widoczne po zwykłym odświeżeniu strony,
* zmiany w plikach Python w `dashboard/` przeładuje automatycznie `gunicorn --reload`.

Pełna przebudowa nadal jest potrzebna po zmianach w:
* `dashboard/requirements.txt`,
* `dashboard/Dockerfile`,
* `docker-compose.yml`,
* `docker-compose.dev.yml`,
* zależnościach systemowych lub Pythonowych.

Powrót do zwykłego trybu:

```bash
docker compose up -d --build dashboard
```

Lub przebudowa całego stacka:

```bash
docker compose up -d --build
```

Ważne:
* nie uruchamiaj równolegle `python dashboard/server.py`,
* aktywny widok korzysta obecnie głównie z plików `dashboard/dashboard.html` oraz `dashboard/cinematic.html`.

## 4. Architektura Techniczna
*   **Backend**: Flask (Python 3.12-slim).
*   **Frontend**: Vanilla JS + CSS (brak ciężkich frameworków dla maksymalnej wydajności).
*   **Konteneryzacja**: Docker Compose (izolacja sesji przeglądarek).
*   **Interwał odświeżania**: Domyślnie 300 sekund (konfigurowalne przez `REFRESH_INTERVAL`).
