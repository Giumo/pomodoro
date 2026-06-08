# 🍅 Pomodoro Timer

Timer minimalista per la tecnica del Pomodoro, scritto in Python + tkinter.

## Requisiti

- Python 3.8 o superiore (tkinter incluso nella distribuzione standard)
- Windows (per il beep e il lampeggio della taskbar)

## Avvio

```bash
python pomodoro.py
```

Oppure doppio clic sul collegamento **Pomodoro** sul Desktop (creato con `pythonw.exe`, nessuna finestra del terminale).

## Funzionalità

| Funzione | Dettaglio |
|---|---|
| Timer focus | 25 min (modificabile nel campo dedicato) |
| Pausa corta | 5 min automatica dopo ogni pomodoro |
| Pausa lunga | 20 min ogni 4 pomodori |
| Reset | Riporta il timer al periodo di focus impostato |
| Default | Ripristina la durata focus a 25 min |
| Riepilogo giornaliero | Pomodori completati oggi e totale minuti di focus |
| Azzera statistiche | Azzera i dati del giorno corrente |
| Lampeggio app | Lo sfondo lampeggia in arancio alla scadenza del focus |
| Lampeggio taskbar | FlashWindowEx alla scadenza del focus |
| Suono | Beep di sistema attivabile/disattivabile (checkbox) |

## Dati

I progressi giornalieri vengono salvati automaticamente in `pomodoro_data.json`
nella stessa cartella dell'app. Il file è in formato JSON e viene aggiornato
ad ogni pomodoro completato.

## Struttura file

```
pomodoro/
├── pomodoro.py          # applicazione principale
├── tomato.ico           # icona pomodoro (generata automaticamente)
├── pomodoro_data.json   # dati giornalieri (creato automaticamente)
└── README.md            # questo file
```
