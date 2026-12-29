# État du campus Atlas · 29/12/2026 10:17

## Alertes

- Santé du réseau à 75, sous le seuil de 100
- Équipements injoignables : atlas-acc-02
- 2 incident(s) actif(s) de priorité P1 ou P2

## Équipements

- **Score global de santé réseau** : 75/100 (seuil : 100)
- **Répartition** : 5 total · 3 en bonne santé · 1 santé moyenne · 1 en mauvaise santé

| Nom | Adresse IP | Modèle | Version | État |
| --- | --- | --- | --- | --- |
| atlas-core-01 | 10.10.20.80 | C9300-24U | 17.9.4a | Reachable |
| atlas-acc-01 | 10.10.20.81 | C9300-24U | 17.9.4a | Reachable |
| atlas-acc-02 | 10.10.20.82 | C9300-24U | 17.9.4a | Unreachable |
| atlas-wlc-01 | 10.10.20.51 | C9800-CL-K9 | 17.9.4 | Reachable |
| atlas-ap-01 | 10.10.20.243 | C9120AXE-E | 17.9.4.27 | Reachable |

## Clients

| Catégorie | Nombre de clients | Score |
| --- | --- | --- |
| ALL | 57 | 86/100 |
| WIRED | 18 | 100/100 |
| WIRELESS | 39 | 79/100 |

## Incidents ouverts

| Priorité | Catégorie | Incident | Occurrences |
| --- | --- | --- | --- |
| P1 | Availability | Network Device 10.10.20.82 Is Unreachable From Controller | 3 |
| P2 | Connectivity | Interface GigabitEthernet1/0/24 is down on atlas-acc-01 | 12 |
| P3 | Device | High CPU utilization on atlas-wlc-01 | 5 |
