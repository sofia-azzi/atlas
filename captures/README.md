# Dossier `captures/` — Preuves par niveau (Sofia Azzi — E56)

- **Niveau 0 (Postman — Catalyst Center live)** :
  - `niveau0_jeton.png` : capture Postman du jeton obtenu (`POST /dna/system/api/v1/auth/token`, HTTP 200)
  - `niveau0_equipements.png` : capture Postman de la liste des équipements (`GET /dna/intent/api/v1/network-device`, HTTP 200)
  - `niveau0_erreur_401.jpg` : capture Postman de la requête sans jeton renvoyant HTTP 401 (`Unauthorized`)
  - `niveau0_requetes_live.txt` : trace complète des 3 requêtes HTTP live
- **Niveau 1 (`inventaire.py` — Catalyst Center live)** :
  - `niveau1_inventaire_live.txt` : exécution live sur `sandboxdnac.cisco.com` (4 équipements `sw1`–`sw4` + export `inventaire.csv`)
  - `niveau1_erreur_401_live.txt` : message d'erreur clair sans trace Python avec un faux mot de passe dans `.env`
- **Niveau 2 (`sante.py`)** :
  - `rapport_sante_live.md` : rapport généré sur la sandbox Catalyst Center réelle (score 100/100)
  - `rapport_sante_seuil_100.md` : second rapport avec seuil à 100 faisant apparaître l'alerte de score (score 75 < 100)
- **Niveau 3 (`routeur.py`)** :
  - `sortie_routeur_niveau3.txt` : sortie `lire`, `creer`, `verifier`, `netconf` et `supprimer` pour `Loopback156` en mode Plan B (panne de `devnetsandboxiosxec8k.cisco.com` documentée dans `README.md`)
- **Niveau 4 (`datacenter.py` — Cisco ACI live)** :
  - `sortie_datacenter_niveau4.txt` : exécution réelle sur `sandboxapicdc.cisco.com` (`lister`, `deployer` `Atlas-E56` en un seul POST, 2e `deployer` idempotent, `supprimer`, `deployer`, `verifier` des 5 objets ACI, puis nettoyage final)
