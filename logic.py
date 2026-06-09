import json
import numpy as np
import pandas as pd
import requests
import yfinance as yf

from errors import (
    StockAnalyzerError,
    APIConnectionError,
    InvalidTickerError,
    DataParsingError,
    DataStorageError
)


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
