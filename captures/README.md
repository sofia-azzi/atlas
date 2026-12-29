# Dossier `captures/` — Liste des preuves par niveau

Ce dossier regroupe les preuves et captures d'écran demandées dans l'énoncé :

- **Niveau 0 (Postman)** — *à ajouter après votre séance Postman sur Catalyst Center* :
  - `niveau0_jeton.png` : capture du jeton obtenu (`POST /dna/system/api/v1/auth/token`, HTTP 200)
  - `niveau0_equipements.png` : capture de la liste des équipements (`GET /dna/intent/api/v1/network-device`, HTTP 200)
  - `niveau0_erreur_401.png` : capture de la requête sans jeton renvoyant HTTP 401
- **Niveau 1 (`inventaire.py`)** — *à ajouter après test sur sandbox réelle* :
  - `niveau1_inventaire.png` : capture de l'exécution de `python inventaire.py`
  - `niveau1_faux_mdp.png` : capture du message d'erreur clair (401) avec un faux mot de passe dans `.env`
- **Niveau 2 (`sante.py`)** :
  - `rapport_sante_seuil_100.md` : second rapport généré avec `--seuil 100` où l'alerte de score apparaît *(déjà généré)*
- **Niveau 3 (`routeur.py`)** :
  - `sortie_routeur_niveau3.txt` : sortie des actions `creer`, `verifier`, puis `supprimer` *(générée en plan B, à remplacer par la sortie sandbox réelle lors de votre test)*
  - `niveau3_avant_apres.png` : captures avant et après création de la Loopback
- **Niveau 4 (`datacenter.py`)** :
  - `sortie_datacenter_niveau4.txt` : sortie de `supprimer`, `deployer`, `verifier` *(générée en plan B, à remplacer par la sortie sandbox réelle lors de votre test)*
  - `niveau4_apic_tenant.png` : capture du tenant `Atlas-Exx` dans l'interface web de l'APIC
