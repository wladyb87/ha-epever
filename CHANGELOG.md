# Versioni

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
