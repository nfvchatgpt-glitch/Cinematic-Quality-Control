# Revisione specialistica dopo l'analisi deterministica

Per ogni controllo registrare strumento, versione, modalità (esaustiva, campionata, manuale), durata/segmenti coperti, evidenza e risultato. I candidati sono ipotesi, non difetti automaticamente confermati.

| Modulo | Verifiche contestuali e strumenti se realmente disponibili |
|---|---|
| Video/editing | Ispezionare ogni stacco e almeno i frame adiacenti, transizioni, media offline, buchi, flash, freeze, time remap, optical flow, crop, scaling, stabilizzazione, dettaglio e mosso. Il motore produce candidati di nero, flash, freeze, blur e PTS, non riconosce semanticamente media offline o tagli sbagliati. |
| Continuità narrativa | Visione completa: raccordi azione/sguardo, asse 180°, direzioni, oggetti/costumi, recitazione, comprensibilità, ritmo, pause, ripetizioni, coerenza emotiva; separare note creative e errori tecnici. |
| Audio | Ascolto tracce e mix: click/pop, dialoghi mancanti/tagli, rumore, room tone, intelligibilità, musica, sovrapposizioni, fase/polarità, audio camera. LUFS I, LRA, true peak, RMS e correlazione stereo disponibili nel motore quando misurabili; short-term/momentary non esportati. |
| Lip-sync | Seguire il protocollo dedicato; nessun controllo automatico labiale incluso. |
| Color | Controllare in Resolve o strumenti equivalenti waveform, RGB parade, vectorscope, histogram. Confrontare shot, incarnati, esposizione, WB, gamut, clipping, banding, flicker, rumore, NR, LUT/CST e gestione colore. Considerare intenzioni fotografiche e pipeline HDR/SDR; non dedurre clipping da tag o luma proxy. |
| VFX | Visione normale e frame-by-frame a risoluzione nativa di tutte le aree note o sospette: tracking, maschere, rotoscoping, patch/clean plate, Object Removal/Magic Mask, ricomparse, grana, prospettiva, luce, keying, motion blur, profondità e deformazioni temporali. Confrontare con sorgente quando disponibile. |
| Titoli e grafica | Controllo manuale/OCR locale se disponibile, ortografia, layout, safe area secondo capitolato, credits, font, leggibilità, durata, animazione, sottotitoli e dialoghi. Nomi propri richiedono fonte autorizzata. |
| Export | FFprobe/decodifica, container, codec, risoluzione, SAR/DAR, FPS/PTS, bitrate, sample rate, canali, bit depth/pixel format e tag colore. Verificare manualmente compressione, bande nere, frame pacing, mapping audio e confronto timeline/export. |
| Consegna | Verificare capitolato, eventuale DCP/IMF, canali, loudness, sottotitoli, titoli, durata, aspect ratio e documentazione; non applicare standard universali. DCP/IMF validation non inclusa. |

## Evidenze
Per un frame con indice N già verificato, estrarre in directory nuova: `ffmpeg -n -i input.mov -vf "select=eq(n\,N)" -frames:v 1 frame.png` (sostituire N). Per playback, conservare estratti con contesto prima/dopo; usare PTS effettivi e verificare eventuale seek impreciso. Per sorgenti HDR non confondere screenshot convertiti con valori originali. Non scrivere sugli originali.

## Classificazione
P0 blocca consegna, P1 grave, P2 moderato, P3 minore. Affidabilità: Confermato, Alta, Media, Bassa, Non verificabile. Un nero misurato può essere intenzionale; una possibile anomalia P0 può essere a bassa affidabilità. Distinguere il fatto misurato dall'intenzione. Stato: Da approfondire, Confermata, Corretta, Falso positivo, Scelta artistica. Annotare ID, origine, versione, intervallo e motivazione; non sopprimere categorie globalmente. I marker di Resolve richiedono autorizzazione e mapping verificato; nessun importatore incluso.
