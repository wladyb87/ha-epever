# EPEVER per Home Assistant

Integrazione personalizzata indipendente per regolatori EPEVER Tracer AN collegati via USB/RS485. Solo lettura: non modifica parametri, tensioni o impostazioni del regolatore.

**Versione 0.2.2.** Le versioni precedenti hanno funzionato con i primi due regolatori dell'impianto. La 0.2.2 aggiunge letture più frequenti, campo numerico per ID e dispositivo virtuale e allarmi Modbus; test software locali effettuati, collaudo hardware della nuova versione ancora da eseguire. Referente del repository: https://github.com/wladyb87/ha-epever

## Prima installazione tramite Marketplace (Home Assistant 2026.11+)

1. Aprire **Impostazioni → Marketplace → Aggiungi da link** e inserire `https://github.com/wladyb87/ha-epever`.
2. Collegare GitHub quando richiesto e aggiungere come integrazione.
3. Installare EPEVER. Prima di attivare il nuovo componente, salvare una copia della vecchia configurazione YAML e disabilitare il vecchio collegamento Modbus che usa la stessa porta RS485; non lasciare contemporaneamente due master. Disabilitare anche gli eventuali vecchi template EPEVER, mantenendo gli altri template.
4. Aprire **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → EPEVER** se la configurazione non compare automaticamente. Riavviare Home Assistant soltanto se richiesto. Il setup prova a leggere il registro 12544 prima di accettare la configurazione.

Su Home Assistant 2026.10 e precedenti è possibile utilizzare HACS: aggiungere lo stesso URL come repository personalizzato di tipo integrazione.

### Installazione manuale alternativa

Copiare la sola cartella `custom_components/epever` nella directory `/config/custom_components/` di Home Assistant. Poi disabilitare il vecchio master Modbus e procedere con il riavvio di Home Assistant e con la configurazione. Il Marketplace è consigliato per ricevere gli aggiornamenti.

## Configurazione iniziale

| Campo | Valore |
|---|---|
| Porta | /dev/ttyACM0 |
| Baudrate | 115200 |
| Timeout | 3 s |
| Slave ID | 1 |
| Nome dispositivo | Parcheggio 1 |

Il protocollo è Modbus RTU (lettura input register, funzione 04), 8 bit, nessuna parità, 1 stop bit; pausa minima 50 ms tra richieste. Se disponibile, per installazioni permanenti vale la pena usare il percorso stabile `/dev/serial/by-id/...` del proprio adattatore invece di `/dev/ttyACM0`.

### Aggiungere i regolatori senza reinstallare

Quando lo Slave 1 funziona, collegare lo Slave 2 fisicamente, poi aprire le **opzioni** dell'integrazione EPEVER (Configura) e selezionare **Aggiungi / aggiorna**. L'integrazione si ricarica automaticamente e crea le nuove entità. Ripetere per 3 e 4.

| Slave ID | Nome |
|---:|---|
| 1 | Parcheggio 1 |
| 2 | Tettoia |
| 3 | Parcheggio 2 |
| 4 | Prato |

Il campo Slave ID è numerico e accetta solo interi da 1 a 247. Ogni ID deve essere univoco sulla stessa linea. I dispositivi condividono la porta tramite un unico coordinatore che legge in sequenza. Non vengono interrogati gli slave che non sono stati aggiunti. Se uno slave non risponde, gli altri continuano a essere interrogati.

Se si usano porte RS485 separate, scegliere nuovamente **Aggiungi integrazione → EPEVER** per ogni porta. Anche slave con ID uguali su porte diverse hanno identificativi separati. Per spostare uno slave su un'altra porta, rimuoverlo prima dalle opzioni della vecchia connessione (se è l'unico, rimuovere tale connessione). Eventuali vecchie entità/dispositivi rimasti nel registro si possono eliminare manualmente. Ricreare una connessione produce nuovi identificativi.

## Sensori (15 attivi + 2 diagnostici opzionali per regolatore)

| Sensore | Registro | Lettura | Scala | Intervallo nominale |
|---|---:|---|---:|---:|
| Tensione FV | 12544 | uint16 | 0,01 | 5 s |
| Corrente FV | 12545 | uint16 | 0,01 | 5 s |
| Potenza FV | 12546 | uint32, swap word | 0,01 | 5 s |
| Corrente Carica | 12549 | uint16 | 0,01 | 5 s |
| Potenza Carica | 12550 | uint32, swap word | 0,01 | 5 s |
| Tensione Batteria | 13082 | uint16 | 0,01 | 5 s |
| Temperatura Regolatore | 12561 | int16 | 0,01 | 30 s |
| Energia Giornaliera | 13068 | uint32, swap word | 0,01 | 60 s |
| Energia Mensile | 13070 | uint32, swap word | 0,01 | 300 s |
| Energia Annuale | 13072 | uint32, swap word | 0,01 | 300 s |
| Energia Totale | 13074 | uint32, swap word | 0,01 | 300 s |
| Stato Batteria Grezzo (diagnostica) | 12800 | uint16 | 1 | 5 s |
| Stato Carica Grezzo (diagnostica) | 12801 | uint16 | 1 | 5 s |
| Fase Ricarica | Da 12801 | (valore // 4) % 4 | — | 5 s |
| Stato Batteria | Da 12800 | valore % 16 | — | 5 s |

Gli ultimi due sensori riproducono i template forniti e non richiedono ulteriori letture Modbus. Se lo stato di carica è assente, la fase indica "Non disponibile"; se lo stato batteria è assente, il sensore decodificato è non disponibile. I due registri grezzi continuano a essere letti, ma le rispettive entità sono disabilitate per impostazione predefinita e si possono riattivare nelle impostazioni delle entità. La 0.2.1 disabilita una sola volta anche le due entità grezze già registrate nella 0.2.0, senza cancellarle. Se erano usate da automazioni, riattivarle o usare le entità interpretate. Gli ID delle entità non cambiano. I valori fisici sono arrotondati a due decimali. I tempi dipendono anche dalla durata di lettura e dagli eventuali timeout.

## Dispositivo virtuale: EPEVER Produzione Totale

Per ogni linea RS485 configurata viene creato automaticamente un dispositivo virtuale con 9 sensori aggregati e un allarme generale; include tutti i regolatori presenti nelle opzioni di quella connessione, senza ulteriori interrogazioni dei registri.

| Sensore | Operazione | Unità |
|---|---|---|
| Corrente Carica | Somma | A |
| Corrente FV | Somma | A |
| Potenza Carica | Somma | W |
| Potenza FV | Somma | W |
| Energia Giornaliera | Somma | kWh |
| Energia Mensile | Somma | kWh |
| Energia Annuale | Somma | kWh |
| Energia Totale | Somma | kWh |
| Tensione Media Batteria | Media aritmetica | V |

Se una lettura manca anche per un solo regolatore configurato, il corrispondente sensore virtuale è non disponibile. Gli altri sensori virtuali possono continuare a funzionare se dispongono di tutte le letture necessarie. Uno zero valido è incluso nei calcoli. La tensione media presuppone che i regolatori misurino lo stesso banco batterie. La somma delle correnti FV è un indicatore aggregato, non necessariamente la corrente di un unico circuito. I quattro contatori energia virtuali sono somme di letture, utili per la visualizzazione: non sono marcati come contatori cumulativi per le statistiche a lungo termine, perché modificare l'elenco dei regolatori o il reset non simultaneo dei singoli contatori può creare salti o falsi incrementi. Per la plancia Energia di Home Assistant utilizzare i singoli contatori fisici (evitare di contarli due volte).

In installazioni con più adattatori separati, questa versione produce un dispositivo virtuale per ciascuna porta, non un aggregato globale di porte diverse.

## Allarmi (sola lettura)

La versione 0.2.2 comprende anche due nuove entità per ogni regolatore e un allarme generale sul dispositivo virtuale. Usa esclusivamente i registri 12800 (0x3200) e 12801 (0x3201), già letti a intervallo nominale di 5 secondi. Nessun comando di scrittura né ulteriore richiesta seriale.

- **Allarme Regolatore** (sensore binario, classe problema): include il bit D1 di guasto del registro 12801 e le altre anomalie documentate in entrambi i registri, comprese le segnalazioni batteria. L'attributo `guasto_modbus` conserva separatamente il valore del bit D1.
- **Descrizione Anomalia** (sensore di testo): Normale oppure descrizione delle anomalie note, con elenco completo nell'attributo `anomalie`. Se mancano dati, non dichiara Normale.
- **Allarme Generale Impianto** (sensore binario): attivo se almeno uno dei regolatori della linea ha un allarme noto. Non attivo solo quando tutti risultano normali; non disponibile se mancano dati e non è noto alcun allarme. Gli attributi indicano quali regolatori sono in allarme, non disponibili o hanno dati incompleti.

Il codice 01 dei bit D15-D14 dello stato ingresso FV, cioè assenza di produzione/input, non genera da solo un allarme: la notte è una condizione normale. Le segnalazioni di tensione FV elevata/anomala, sovracorrente, cortocircuito, guasti MOSFET, squilibrio dei circuiti (D6 sui modelli 50–100 A), tensione/temperatura batteria e altri bit documentati sono interpretate secondo il protocollo. Le segnalazioni di carico vengono considerate solo quando il firmware le fornisce nei due registri esistenti: non vengono aggiunti sensori di carico né letto il registro 0x3202.

La mappa segue il documento [Controller Communication Instruction v2.5](https://www.img4.cz/i4wifi/attach/StoItem/7069/MODBUS-Protocol-v25.pdf), registri 0x3200 e 0x3201. Il firmware dei regolatori può supportare solo un sottoinsieme dei dettagli. Il flag separato di sovratemperatura interna 0x2000 (funzione 02) non è letto da questa versione. Gli allarmi sono strumenti di monitoraggio e non sostituiscono le protezioni hardware, BMS o regolatori.

Con quattro regolatori sulla stessa linea: 60 entità fisiche attive (15 per regolatore), più 10 entità virtuali, per 70 attive. I due sensori diagnostici grezzi per regolatore rimangono opzionali.

## Aggiornamenti futuri

Per una nuova versione, aggiornare i file del medesimo repository, alzare il numero di versione in `custom_components/epever/manifest.json`, creare un nuovo tag/release e aggiornare tramite Marketplace (HACS nelle vecchie versioni di Home Assistant). Gli identificativi sono stabili finché viene mantenuta la medesima voce di configurazione e gli Slave ID non cambiano. Un riavvio di Home Assistant carica il codice aggiornato.

Le vecchie entità YAML non sono le stesse entità registrate dalla nuova integrazione: verificare gli identificativi in dashboard e automazioni prima di abbandonare il backup.

## Test locali

Dalla radice del progetto: `python -m unittest discover -s tests -v`. Non occorrono Home Assistant, hardware o dipendenze esterne per i test della logica pura e delle risposte seriali simulate.
