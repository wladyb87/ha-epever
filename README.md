# EPEVER per Home Assistant

Integrazione personalizzata indipendente per regolatori EPEVER Tracer AN collegati via USB/RS485. Solo lettura: non modifica parametri, tensioni o impostazioni del regolatore.

**Versione 0.2.1.** La versione 0.2.0 è stata collaudata sul primo regolatore; questa modifica della visualizzazione è stata verificata con test software locali e resta da provare su Home Assistant. Referente del repository: https://github.com/wladyb87/ha-epever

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

Ogni ID deve essere univoco sulla stessa linea. I dispositivi condividono la porta tramite un unico coordinatore che legge in sequenza. Non vengono interrogati gli slave che non sono stati aggiunti. Se uno slave non risponde, gli altri continuano a essere interrogati.

Se si usano porte RS485 separate, scegliere nuovamente **Aggiungi integrazione → EPEVER** per ogni porta. Anche slave con ID uguali su porte diverse hanno identificativi separati. Per spostare uno slave su un'altra porta, rimuoverlo prima dalle opzioni della vecchia connessione (se è l'unico, rimuovere tale connessione). Eventuali vecchie entità/dispositivi rimasti nel registro si possono eliminare manualmente. Ricreare una connessione produce nuovi identificativi.

## Sensori (13 attivi + 2 diagnostici opzionali per regolatore)

| Sensore | Registro | Lettura | Scala | Intervallo nominale |
|---|---:|---|---:|---:|
| Tensione FV | 12544 | uint16 | 0,01 | 30 s |
| Corrente FV | 12545 | uint16 | 0,01 | 30 s |
| Potenza FV | 12546 | uint32, swap word | 0,01 | 30 s |
| Corrente Carica | 12549 | uint16 | 0,01 | 30 s |
| Potenza Carica | 12550 | uint32, swap word | 0,01 | 30 s |
| Tensione Batteria | 13082 | uint16 | 0,01 | 30 s |
| Temperatura Regolatore | 12561 | int16 | 0,01 | 30 s |
| Energia Giornaliera | 13068 | uint32, swap word | 0,01 | 60 s |
| Energia Mensile | 13070 | uint32, swap word | 0,01 | 300 s |
| Energia Annuale | 13072 | uint32, swap word | 0,01 | 300 s |
| Energia Totale | 13074 | uint32, swap word | 0,01 | 300 s |
| Stato Batteria Grezzo (diagnostica) | 12800 | uint16 | 1 | 30 s |
| Stato Carica Grezzo (diagnostica) | 12801 | uint16 | 1 | 30 s |
| Fase Ricarica | Da 12801 | (valore // 4) % 4 | — | 30 s |
| Stato Batteria | Da 12800 | valore % 16 | — | 30 s |

Gli ultimi due sensori riproducono i template forniti e non richiedono ulteriori letture Modbus. Se lo stato di carica è assente, la fase indica "Non disponibile"; se lo stato batteria è assente, il sensore decodificato è non disponibile. I due registri grezzi continuano a essere letti, ma le rispettive entità sono disabilitate per impostazione predefinita e si possono riattivare nelle impostazioni delle entità. La 0.2.1 disabilita una sola volta anche le due entità grezze già registrate nella 0.2.0, senza cancellarle. Se erano usate da automazioni, riattivarle o usare le entità interpretate. Gli ID delle entità non cambiano. I valori fisici sono arrotondati a due decimali. I tempi dipendono anche dalla durata di lettura e dagli eventuali timeout.

## Aggiornamenti futuri

Per una nuova versione, aggiornare i file del medesimo repository, alzare il numero di versione in `custom_components/epever/manifest.json`, creare un nuovo tag/release e aggiornare tramite Marketplace (HACS nelle vecchie versioni di Home Assistant). Gli identificativi sono stabili finché viene mantenuta la medesima voce di configurazione e gli Slave ID non cambiano. Un riavvio di Home Assistant carica il codice aggiornato.

Le vecchie entità YAML non sono le stesse entità registrate dalla nuova integrazione: verificare gli identificativi in dashboard e automazioni prima di abbandonare il backup.

## Test locali

Dalla radice del progetto: `python -m unittest discover -s tests -v`. Non occorrono Home Assistant, hardware o dipendenze esterne per i test della logica pura e delle risposte seriali simulate.
