# Collaudo v0.2 — effettivo

Ambiente Linux isolato, Python 3.13.5, OpenCV 4.13.0, NumPy 2.3.5, SciPy 1.17.0, Torch 2.10.0+cpu, CUDA disponibile: False. ffmpeg version 7.1.5-0+deb13u1 Copyright (c) 2000-2026 the FFmpeg developers.

10 test unittest superati: 3 regressioni originali, 7 aggiuntivi. Test di integrazione: 125 frame lossless, flicker, patch locale, decodifica crop/audio, cancellazione delle ultime 25 metriche per simulare ripresa (100 riusate, risultato identico); seconda ripetizione 125/125 riusati. Traslazione affine 6,-3 pixel; rilevamento patch sintetica; drift matematico 10 ms/s e controllo offset costante; offset embedding sintetici -4…+4, limite ricerca; marker piano e collisione, rifiuto VFR, inventario con API mock; merge report e rifiuto hash incompatibile. V0.1: black frame, flash, duplicate, freeze, silenzio, near clipping, loudness, compare e correlazione audio -4…+4.

Un primo test patch non passava: migliorata la stima con filtro forward/backward. Tutti i test sono stati rieseguiti. Non è un benchmark su cinema reale. Non sono stati eseguiti inferenza SyncNet (pesi e python_speech_features assenti), CUDA (non disponibile), Resolve reale o installazione in ChatGPT/Work/Codex. Non sono state validate sensibilità/specificità dei rilevatori di tracking, mosso, colore tra stacchi, maschere o continuità narrativa su corpus reale. Non riportare precision/recall/F1 senza corpus etichettato.

Log effettivo: `test-results.txt` nella stessa directory. Il mock non certifica compatibilità dell'API reale. Il test sugli embedding non certifica il lip-sync audiovisivo. Il pacchetto non è ancora qualificato per consegne senza supervisione.
