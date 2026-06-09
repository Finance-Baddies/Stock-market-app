import customtkinter as ctk
import matplotlib.pyplot as plt
import mplcursors
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

from logic import (
    fetch_stock_data,
    add_to_watchlist,
    remove_from_watchlist,
    load_watchlist
)

from errors import (
    StockAnalyzerError,
    DataStorageError
)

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

