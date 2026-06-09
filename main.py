"""
Moduł głównego analizatora danych giełdowych.

Ten skrypt odpowiada za kompleksowe zarządzanie aplikacją: od pobierania
danych o akcjach za pośrednictwem zewnętrznego API, przez strukturyzację
danych (modele), aż po wyświetlanie interfejsu graficznego z tabelami,
sortowaniem, filtrowaniem i generowaniem wykresów.
"""

# =========================================
# 1. Import bibliotek
# =========================================
import json

import customtkinter as ctk
import matplotlib.pyplot as plt
import mplcursors
import numpy as np
import pandas as pd
import requests
import yfinance as yf
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk



# =========================================
# 2. Zdefiniowanie klas błędów
# =========================================

class StockAnalyzerError(Exception):
    """
    Bazowa klasa wyjątku dla wszystkich błędów aplikacji Stock Market.

    Dziedziczy po wbudowanej klasie Exception. Tworzy wspólny rdzeń dla
    błędów specyficznych dla programu.
    """
    pass


class APIConnectionError(StockAnalyzerError):
    """
    Wyjątek zgłaszany w przypadku problemów z połączeniem z API.

    Może wystąpić z powodu braku połączenia z internetem, przekroczenia
    limitu zapytań (tzw. rate limit) lub awarii po stronie dostawcy
    danych giełdowych.

    Attributes:
        status_code (int, optional): Kod błędu HTTP zwrócony przez serwer
            (np. 404, 500). Domyślnie None.
        message (str): Dokładny opis błędu do wyświetlenia użytkownikowi.
    """

    def __init__(self, status_code=None, message="Błąd połączenia z serwerem API."):
        self.status_code = status_code
        self.message = message
        super().__init__(self.message)


class InvalidTickerError(StockAnalyzerError):
    """
    Wyjątek zgłaszany, gdy podany symbol spółki (ticker) jest nieprawidłowy.

    Używany na etapie weryfikacji danych wprowadzonych przez użytkownika
    lub w momencie, gdy API zwróci informację, że dany ticker nie istnieje.

    Attributes:
        ticker (str): Błędny symbol giełdowy, który wywołał wyjątek.
        message (str): Dokładny opis błędu do wyświetlenia użytkownikowi.
    """

    def __init__(self, ticker, message="Nieprawidłowy symbol spółki."):
        self.ticker = ticker
        self.message = f"{message} (Przekazany symbol: {self.ticker})"
        super().__init__(self.message)


class DataParsingError(StockAnalyzerError):
    """
    Wyjątek zgłaszany w przypadku błędu przetwarzania danych z API.

    Występuje, gdy odpowiedź serwera zostaje odebrana poprawnie, ale
    jej format jest nieoczekiwany (np. uszkodzony JSON, brak kluczowych
    pól takich jak cena czy wolumen), co uniemożliwia utworzenie modelu.
    """
    pass


class DataStorageError(StockAnalyzerError):
    """
    Wyjątek zgłaszany przy problemach z zapisem lub odczytem danych z dysku.

    Wykorzystywany do obsługi błędów związanych z listą obserwowanych
    spółek (Watchlist) oraz plikami konfiguracyjnymi (np. uszkodzony
    plik .json lub brak uprawnień do zapisu na dysku).

    Attributes:
        file_path (str): Ścieżka do pliku, który wywołał błąd.
        message (str): Dokładny opis błędu zapisu/odczytu.
    """

    def __init__(self, file_path, message="Błąd zapisu lub odczytu danych lokalnych."):
        self.file_path = file_path
        self.message = f"{message} (Plik: {self.file_path})"
        super().__init__(self.message)


# =========================================
# 3. Modele danych (stworzenie klasy StockModel)
# =========================================

class StockModel:
    """
    Reprezentuje model pojedynczej spółki giełdowej.

    Attributes:
        ticker (str): Symbol giełdowy spółki (np. AAPL).
        company_name (str): Pełna nazwa firmy (np. Apple Inc.).
        price (float): Aktualna cena zamknięcia akcji.
        log_return (float): Dzienny zwrot logarytmiczny z ceny akcji.
        volume (int): Wolumen obrotu z ostatniego dnia.
        market_cap (int): Kapitalizacja rynkowa (całkowita wartość firmy).
        pe_ratio (float): Wskażnik Cena/Zysk (Price to Earnings)
        history (pd.DataFrame): Tabela z historią cen z ostatnich dni.
        isin (str): Międzynarodowy kod identyfikacyjny spółki (ISIN).
        description (str): Opis działalności firmy (profil biznesowy).
    """
    def __init__(
            self, ticker, company_name, price, log_return, volume,
            market_cap, pe_ratio, history, isin, description
    ):
        self.ticker = ticker
        self.company_name = company_name
        self.price = price
        self.log_return = log_return
        self.volume = volume
        self.market_cap = market_cap
        self.pe_ratio = pe_ratio
        self.history = history
        self.isin = isin
        self.description = description


# =========================================
# 4. Logika, API i sortowanie
# =========================================


def translate_to_ticker(search_term):
    """
    Tłumaczy nazwę firmy (np. 'Microsoft') na symbol giełdowy (np. 'MSFT').
    Wysyła ciche zapytanie do głównej wyszukiwarki Yahoo Finance.
    """
    url = f"https://query2.finance.yahoo.com/v1/finance/search?q={search_term}"
    headers = {'User-Agent': 'Mozilla/5.0'}

    try:
        response = requests.get(url, headers=headers)
        data = response.json()

        if 'quotes' in data and len(data['quotes']) > 0:
            return data['quotes'][0]['symbol']

    except Exception:
        pass

    return search_term.upper()


def fetch_stock_data(symbol):
    """
    Pobiera dane o spółce z Yahoo Finance i zwraca obiekt StockModel.
    """
    if not symbol or not symbol.strip():
        raise InvalidTickerError("Brak", "Musisz wpisać symbol spółki, pole nie może być puste.")

    symbol = translate_to_ticker(symbol.strip())
    # Od teraz obiekt 'stock' pozwala nam pytać o wszystko, co dotyczy tej konkretnej firmy.
    stock = yf.Ticker(symbol)
    history = stock.history(period="12mo")

    if history.empty:
        raise InvalidTickerError(symbol, "Nie znaleziono takiej spółki na giełdzie.")
    
    # Średnia krocząca
    history["MA20"] = history["Close"].rolling(window=20).mean() 
    history["MA50"] = history["Close"].rolling(window=50).mean() 

    # Wykrywanie przecięć MA20 i MA50
    ma20 = history["MA20"]
    ma50 = history["MA50"]
    dates = history.index
    # Różnica i znak różnicy
    diff = ma20 - ma50
    sign = diff.apply(lambda x: 1 if x > 0 else -1)

    golden_x = []
    golden_y = []
    death_x = []
    death_y = []

    for i in range(1, len(sign)):
    # Golden Cross: 
        if sign.iloc[i] == 1 and sign.iloc[i-1] == -1:
            golden_x.append(dates[i])
            golden_y.append((ma20.iloc[i] + ma50.iloc[i]) / 2)
    # Death Cross: 
        if sign.iloc[i] == -1 and sign.iloc[i-1] == 1:
            death_x.append(dates[i])
            death_y.append((ma20.iloc[i] + ma50.iloc[i]) / 2)

    # Dodajemy sygnały do historii, żeby GUI mogło je narysować
    history["GoldenCross"] = False
    history["DeathCross"] = False
    history.loc[golden_x, "GoldenCross"] = True
    history.loc[death_x, "DeathCross"] = True


    info = stock.info
    company_name = info.get("shortName", symbol)
    market_cap = info.get("marketCap", 0)
    pe_ratio = info.get("trailingPE", 0.0)
    volume = info.get("volume", history['Volume'].iloc[-1])  # Pobieranie informacji na dwa sposoby
    isin_code = stock.isin if stock.isin != '-' else info.get("isin", "Brak danych ISIN")
    company_desc = info.get("longBusinessSummary", "Brak opisu dla tej spółki.")

    # Wyciągnięcie dzisiejszej ceny i obliczenie zmiany procentowej w stosunku do wczoraj
    current_price = history['Close'].iloc[-1]
    previous_price = history['Close'].iloc[-2] if len(history) > 1 else current_price
    # Pomaga uniknąć sytuacji w której spółka np. istnieje jeden dzień


    # Średnia logarytmiczna
    if current_price > 0 and previous_price > 0:
        log_return = np.log(current_price / previous_price) * 100
    else:
        log_return = 0.0


    return StockModel(
        ticker=symbol,
        company_name=company_name,
        price=round(current_price, 2),
        log_return=round(log_return, 4),
        volume=volume,
        market_cap=market_cap,
        pe_ratio=pe_ratio,
        history=history,
        isin=isin_code,
        description=company_desc
    )
# Watchlista
WATCHLIST_FILE = "watchlist.json"


def load_watchlist():
    """Odczytuje listę obserwowanych spółek z lokalnego pliku JSON."""
    try:
        with open(WATCHLIST_FILE, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except Exception as e:
        raise DataStorageError(WATCHLIST_FILE, f"Nie można odczytać watchlisty: {e}")

def save_watchlist(watchlist):
    """Zapisuje zaktualizowaną listę obserwowanych spółek do pliku JSON."""
    try:
        with open(WATCHLIST_FILE, "w") as f:
            json.dump(watchlist, f, indent=4)
    except Exception as e:
        raise DataStorageError(WATCHLIST_FILE, f"Nie można zapisać watchlisty: {e}")

def add_to_watchlist(ticker):
    """Dodaje nowy symbol do listy obserwowanych, jeśli jeszcze na niej nie ma."""
    watchlist = load_watchlist()
    ticker = ticker.upper()

    if ticker not in watchlist:
        watchlist.append(ticker)
        save_watchlist(watchlist)
        return True
    return False

def remove_from_watchlist(ticker):
    """Usuwa podany symbol giełdowy z listy obserwowanych spółek."""
    watchlist = load_watchlist()
    ticker = ticker.upper()

    if ticker in watchlist:
        watchlist.remove(ticker)
        save_watchlist(watchlist)
        return True
    return False




# =========================================
# 5. Interfejs `GUI i wykresy
# =========================================

class StockAnalyzerGUI(ctk.CTk):
    """
    Główna klasa zarządzająca interfejsem użytkownika (GUI).
    Dziedziczy po ctk.CTk, tworząc nowoczesne główne okno programu.
    """

    def __init__(self):
        """Inicjalizuje główne okno aplikacji i ustawia motyw."""
        super().__init__()

        # Podstawowa konfiguracja okna
        self.title("Analizator Danych Giełdowych")
        self.geometry("900x600")

        # Ustawienie motywu
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.configure(fg_color="#F2EFEB")

        # Wywołanie funkcji budującej interfejs
        self._create_ui_elements()

    def _create_ui_elements(self):
        """Tworzy i rozmieszcza wszystkie elementy w oknie głównym."""

        # Tytuł na samej górze
        self.title_label = ctk.CTkLabel(
            self,
            text="Wyszukiwarka Spółek",
            font=("Arial", 28, "bold")
        )
        self.title_label.pack(pady=(30, 20))

        # Pole do wpisywania nazwy spółki
        self.search_entry = ctk.CTkEntry(
            self,
            placeholder_text="Wpisz symbol (np. AAPL)...",
            width=300
        )
        self.search_entry.pack(pady=10)

        self.alert_entry = ctk.CTkEntry(
            self,
            placeholder_text="Ostrzegaj, gdy cena spadnie poniżej (np.150)...",
            width=300
        )
        self.alert_entry.pack(pady=(0, 10))

        # Przycisk wyszukiwania
        self.search_button = ctk.CTkButton(
            self,
            text="Szukaj danych",
            command=self._handle_search,
            fg_color="pink",
            text_color="black",
            hover_color="lightpink"
        )
        self.search_button.pack(pady=10)


        # KONTENER NA SIDEBAR + WYNIKI
        self.main_frame = ctk.CTkFrame(self, fg_color="#F2EFEB")
        self.main_frame.pack(fill="both", expand=True)

        # Ustawienia siatki – dwie kolumny obok siebie, równa wysokość
        self.main_frame.grid_columnconfigure(0, weight=0)  # Sidebar
        self.main_frame.grid_columnconfigure(1, weight=1)  # Results_frame
        self.main_frame.grid_rowconfigure(0, weight=1)

        # PANEL BOCZNY (WATCHLISTA)
        self.sidebar = ctk.CTkFrame(self.main_frame, width=200, fg_color="#D9D5CC")
        self.sidebar.grid(row=0, column=0, sticky="ns")  # Pełna wysokość

        self.watchlist_label = ctk.CTkLabel(
            self.sidebar,
            text="Watchlista jest pusta",
            font=("Arial", 14),
            anchor="w",
            justify="left"
        )
        self.watchlist_label.pack(pady=20, padx=10)

        # GŁÓWNY OBSZAR WYNIKÓW
        self.results_frame = ctk.CTkFrame(self.main_frame, fg_color="#E8E6E0")
        self.results_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)

        self._refresh_watchlist()

    def _show_alert_popup(self, ticker, current_price, alert_price):
        """Wyświetla czerwone okienko z ostrzeżeniem o spadku ceny."""
        popup = ctk.CTkToplevel(self)
        popup.title("⚠️ ALERT CENOWY")
        popup.geometry("350x180")
        popup.attributes('-topmost', True)  # Okienko wyskakuje na wierzchu

        msg = (
            f"UWAGA!\n\n"
            f"Cena spółki {ticker}\n"
            f"spadła poniżej {alert_price} USD!\n\n"
            f"Aktualna cena: {current_price} USD"
        )

        label = ctk.CTkLabel(popup, text=msg, font=("Arial", 16, "bold"), text_color="#961E1E")
        label.pack(pady=20)

        ok_button = ctk.CTkButton(
            popup,
            text="Zrozumiałem",
            command=popup.destroy,
            fg_color="#961E1E",
            hover_color="red"
        )
        ok_button.pack(pady=10)

    def _handle_search(self):
        """Funkcja wywoływana po kliknięciu przycisku 'Szukaj danych'."""
        entered_symbol = self.search_entry.get()

        for widget in self.results_frame.winfo_children():
            widget.destroy()

        try:
            stock_data = fetch_stock_data(entered_symbol)

            alert_value = self.alert_entry.get().strip()
            if alert_value:
                try:
                    alert_price = float(alert_value.replace(',', '.'))
                    if stock_data.price < alert_price:
                        self._show_alert_popup(stock_data.ticker, stock_data.price, alert_price)
                except ValueError:
                    pass


            title_label = ctk.CTkLabel(
                self.results_frame,
                text=f"{stock_data.company_name} ({stock_data.ticker})",
                font=("Arial", 24, "bold"),
                text_color="#3B2613"
            )
            title_label.pack(pady=(20, 5))

            change_color = "green" if stock_data.log_return >= 0 else "#961E1E"
            sign = "+" if stock_data.log_return > 0 else ""

            info_text = (f"Volume: {stock_data.volume:,}  |  "
                         f"Market Cap: ${stock_data.market_cap:,}  |  "
                         f"P/E: {stock_data.pe_ratio:.2f}  |  "
                         f"ISIN: {stock_data.isin}"
            )
            price_label = ctk.CTkLabel(
                self.results_frame,
                text=f"${stock_data.price} ({sign}{stock_data.log_return}%)",
                font=("Arial", 20),
                text_color=change_color
            )
            price_label.pack(pady=5)

            info_label = ctk.CTkLabel(
                self.results_frame,
                text=info_text,
                font=("Arial", 14)
            )
            info_label.pack(pady=10)

            desc_textbox = ctk.CTkTextbox(
                self.results_frame,
                height=60,
                wrap="word",
                fg_color="transparent"
            )
            desc_textbox.pack(pady=(0, 10), fill="x", padx=20)
            desc_textbox.insert("0.0", stock_data.description)
            desc_textbox.configure(state="disabled")

            # RAMKA NA PRZYCISKI (pozioma)
            button_frame = ctk.CTkFrame(self.results_frame, fg_color="transparent")
            button_frame.pack(pady=5)
            # DODAJ
            add_button = ctk.CTkButton(
                button_frame,
                text="Dodaj do watchlisty",
                fg_color="lightblue",
                text_color="black",
                hover_color="#8EC6FF",
                command=lambda: self._add_to_watchlist(stock_data.ticker)
            )
            add_button.pack(side="left", padx=5)
            # USUŃ
            remove_button = ctk.CTkButton(
                button_frame,
                text="Usuń",
                fg_color="#FF9999",
                text_color="black",
                hover_color="#FF6666",
                command=lambda: self._remove_from_watchlist(stock_data.ticker)
            )
            remove_button.pack(side="left", padx=5)

            # Tworzenie wykresu
            fig, ax = plt.subplots(figsize=(8,4), dpi=100)
            fig.patch.set_facecolor("#E8E6E0")
            ax.set_facecolor("#E8E6E0")
            ax_x = stock_data.history.index
            ay_y = stock_data.history['Close']
            ax.plot(
                ax_x,
                ay_y,
                color="lightpink",
                linewidth=2,
                label="Cena zamknięcia"
            )

            # Średnia krocząca 
            ax.plot(
                stock_data.history.index,
                stock_data.history["MA20"],
                color="brown",
                linewidth=2,
                label="MA20"
            )
            ax.plot(
                stock_data.history.index,
                stock_data.history["MA50"],
                color="red",
                linewidth=2,
                label="MA50"
            )
            golden = stock_data.history[stock_data.history["GoldenCross"]]
            death = stock_data.history[stock_data.history["DeathCross"]]
            ax.scatter(
                golden.index,
                golden["MA20"],
                color="green",
                s=50,
                label="Golden Cross",
                zorder=10
            )
            ax.scatter(
                death.index,
                death["MA20"],
                color="red",
                s=50,
                label="Death Cross",
                zorder=10
            )

            ax.legend(loc="upper left")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            fig.autofmt_xdate() # Przechylona data
            canvas = FigureCanvasTkAgg(fig, master=self.results_frame)
            canvas.draw()

            toolbar = NavigationToolbar2Tk(canvas, self.results_frame)
            toolbar.update()
            toolbar.pack(side="bottom", fill="x", pady=(0, 10))
            canvas.get_tk_widget().pack(side="top", fill="both", expand=True, pady=10)

            cursor = mplcursors.cursor(ax.lines, hover=True)
            @cursor.connect("add")
            def on_add(sel):
                sel.annotation.set_text(f"${sel.target[1]:.2f}")
                sel.annotation.get_bbox_patch().set(fc="white", alpha=0.9)

            plt.close(fig)

        except StockAnalyzerError as e:
            error_label = ctk.CTkLabel(
                self.results_frame,
                text=f"ERROR: {e.message}",
                text_color="red",
                font=("Arial", 16, "bold")
            )
            error_label.pack(pady=40)

        except Exception as e:
            error_label = ctk.CTkLabel(
                self.results_frame,
                text=f"Unknown error: {e}",
                text_color="red",
                font=("Arial", 14)
            )
            error_label.pack(pady=40)

    def _add_to_watchlist(self, ticker):
        """Obsługuje kliknięcie przycisku dodawania spółki do Watchlisty."""
        try:
            add_to_watchlist(ticker)
            self._refresh_watchlist()
        except DataStorageError as e:
            error_label = ctk.CTkLabel(
            self.results_frame,
            text=f"ERROR: {e.message}",
            text_color="red",
            font=("Arial", 16, "bold")
        )
        error_label.pack(pady=20)


    def _remove_from_watchlist(self, ticker):
        """Obsługuje kliknięcie przycisku usuwania spółki z Watchlisty."""
        try:
            remove_from_watchlist(ticker)
            self._refresh_watchlist()
        except DataStorageError as e:
            error_label = ctk.CTkLabel(
            self.results_frame,
            text=f"ERROR: {e.message}",
            text_color="red",
            font=("Arial", 16, "bold")
        )
        error_label.pack(pady=20)


    def _handle_search_from_watchlist(self, ticker):
        """Wyszukuje dane dla spółki klikniętej na pasku bocznym (Watchliście)."""
        self.search_entry.delete(0, "end")
        self.search_entry.insert(0, ticker)
        self._handle_search()

    def _refresh_watchlist(self):
        """Odświeża boczny panel, rysując przyciski ulubionych spółek na nowo."""
        for widget in self.sidebar.winfo_children():
            widget.destroy()

        # Nagłówek
        header = ctk.CTkLabel(
            self.sidebar,
            text="Watchlista:",
            font=("Arial", 16, "bold"),
            anchor="w",
            justify="left"
        )
        header.pack(pady=(20, 10), padx=10)

        watchlist = load_watchlist()

        if not watchlist:
            empty = ctk.CTkLabel(
                self.sidebar,
                text="(pusta)",
                font=("Arial", 14),
                anchor="w",
                justify="left"
            )
            empty.pack(padx=10)
            return

        # Każdy ticker jako przycisk
        for ticker in watchlist:
            btn = ctk.CTkButton(
                self.sidebar,
                text=ticker,
                fg_color="#C7BEB4",
                text_color="black",
                hover_color="#B3A89E",
                command=lambda t=ticker: self._handle_search_from_watchlist(t)
            )
            btn.pack(fill="x", padx=10, pady=3)



# =========================================
# 6. Blok startowy
# =========================================

if __name__ == "__main__":
    app = StockAnalyzerGUI()
    app.mainloop()
