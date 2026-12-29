# Versioni

## 0.2.2
- Allarme Regolatore e Descrizione Anomalia per ogni EPEVER; Allarme Generale Impianto sul dispositivo virtuale.
- Decodifica bit già letti: nessun traffico Modbus aggiuntivo; assenza di input FV notturna non trattata come guasto.
- Un allarme noto rimane attivo anche con altri regolatori non disponibili.
- Campo numerico Slave ID nelle schermate di configurazione.
- Letture nominali ogni 5 secondi per dati istantanei e stati; temperatura 30 s ed energie 60/300 s invariate.
- Dispositivo virtuale Produzione Totale con 9 sensori (8 somme e una media della tensione), uno per linea RS485.
- Nessun traffico Modbus aggiuntivo per i sensori virtuali; indisponibilità del totale interessato in caso di dati mancanti.
- I contatori energetici virtuali sono somme per visualizzazione, non contatori statistici; i contatori fisici mantengono le proprie caratteristiche.
- Configurazioni, identificativi esistenti, mappa registri e conversioni invariati.

## 0.2.1
- Per ciascun regolatore restano 13 sensori attivi per impostazione predefinita.
- I due stati grezzi sono conservati come diagnostica disabilitata; possono essere riattivati.
- Lo stato batteria decodificato prende il nome visibile Stato Batteria, senza cambiare gli identificativi.
- Letture, registri, intervalli e configurazioni della 0.2.0 invariati.
- Aggiornamento una tantum delle entità grezze esistenti, preservando eventuali disabilitazioni preesistenti.

## 0.2.0
- Struttura repository compatibile con HACS.
- 13 registri come nel YAML originale, più le 2 interpretazioni originali.
- Porta condivisa, letture sequenziali e pausa di 50 ms.
- Programmazione letture a 30/60/300 s.
- Configurazione grafica per aggiungere, aggiornare e rimuovere regolatori.
- Identificativi univoci per ciascuna porta/configurazione, slave e sensore.
- Possibilità di più adattatori indipendenti.
- Test locali su decodifica, intervalli, frame e slave non rispondenti.

Prima versione predisposta per il collaudo su Home Assistant e hardware fisico.
