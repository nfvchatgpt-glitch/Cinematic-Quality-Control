# Installazione Windows e utilizzo

La cartella è una Agent Skill con front matter `name`/`description`. Non è un plugin DaVinci né un'app desktop autonoma. In Codex, la posizione utente documentata è `%USERPROFILE%\.agents\skills\cinematic-quality-control`; per un singolo progetto, `.agents\skills\cinematic-quality-control`. Se l'installazione in uso espone una directory diversa, verificare con il suo skill creator. Non modificare la cartella di sistema `.codex/skills/.system/skill-creator`.

Estrarre lo ZIP; da PowerShell, nella directory che contiene la cartella estratta:

```powershell
$dest = Join-Path $HOME '.agents\skills'
New-Item -ItemType Directory -Force $dest | Out-Null
if (Test-Path (Join-Path $dest 'cinematic-quality-control')) { throw 'Skill già esistente: fare backup prima di aggiornare.' }
Copy-Item -Recurse .\cinematic-quality-control $dest
```

Aprire una nuova sessione Codex. Richiamare `$cinematic-quality-control` e chiedere un Export QC. Per l'installazione nella UI ChatGPT usare la procedura effettivamente disponibile nell'account; questo ZIP è strutturato come skill Codex e non è stato importato o verificato nella UI ChatGPT.

## Dipendenze
Python 3.10+ (test 3.13), NumPy, FFmpeg e FFprobe sul PATH. SciPy per confronto audio di riferimento. Installare FFmpeg da una distribuzione affidabile (https://ffmpeg.org/download.html), controllando licenze e opzioni di build. Nessun download automatico o upload di media. Da PowerShell, nella cartella della skill:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\qc.py doctor
.\.venv\Scripts\python.exe tests\test_qc.py
.\.venv\Scripts\python.exe tests\test_reference.py
.\.venv\Scripts\python.exe scripts\qc.py scan 'D:\Film\V003.mov' --output 'D:\QC\V003'
```

Per Linux/macOS, usare `python3`, il venv locale e i percorsi equivalenti. Versioni testate in ambiente Linux, non su Windows. Python/NumPy/SciPy/FFmpeg possono avere differenti licenze; verificare quelle dei binari e delle dipendenze prima di redistribuzione commerciale. Il pacchetto contiene solo script e istruzioni, non i binari.

## Resolve (opzionale)
Aprire Resolve e il progetto corretto. Consultare il README della Scripting API installato da Blackmagic, verificare compatibilità dell'edizione e consentire lo scripting locale soltanto se appropriato. Configurare RESOLVE_SCRIPT_API e le altre variabili richieste dalla propria installazione; usare la versione Python supportata dal prodotto. Eseguire `python scripts/resolve_inventory.py --output inventory.json`. Se l'API fallisce, non ricorrere a modifiche automatizzate: usare un export già disponibile. L'adattatore è stato scritto ma non testato contro Resolve reale.

## Final delivery
`python scripts/qc.py scan input.mov --output QC_FINAL --mode final --spec config/example-delivery.json`.
Esempio non normativo, modificare secondo capitolato. Chiavi confrontabili: width, height, codec_name, pix_fmt, color_space, color_transfer, color_primaries, avg_frame_rate, audio_stream_count, format_name (stringa FFprobe). I tag colore sono dichiarazioni, non prova del rendering corretto. Nessuno standard broadcast/cinema/social imposto senza specifica.

## Prestazioni
CPU e FFmpeg locali; memoria limitata per i buffer AV, ma elenco PTS/checksum e report crescono linearmente con la durata. Sono eseguiti più passaggi di decodifica. Nessuna CUDA, checkpoint o cache automatica implementata. Conservare i report per confronti successivi; verificare hash e configurazione. Il motore analizza ogni frame, con feature proxy, non ogni dettaglio di ciascun frame. Per consegne confidenziali non inviare media a modelli cloud.
