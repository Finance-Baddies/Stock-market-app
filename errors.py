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