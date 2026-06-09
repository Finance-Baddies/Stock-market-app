"""
Moduł głównego analizatora danych giełdowych.

Ten skrypt odpowiada za kompleksowe zarządzanie aplikacją: od pobierania
danych o akcjach za pośrednictwem zewnętrznego API, przez strukturyzację
danych (modele), aż po wyświetlanie interfejsu graficznego z tabelami,
sortowaniem, filtrowaniem i generowaniem wykresów.
"""

from gui import StockAnalyzerGUI

if __name__ == "__main__":
    app = StockAnalyzerGUI()
    app.mainloop()
