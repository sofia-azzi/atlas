# Projet NetOps Cisco : Atlas Distribution

Outil Python d'automatisation réseau développé pour l'entreprise fictive **Atlas Distribution** (GSR2 – Virtualisation des réseaux, ENSA de Tanger). Il permet d'inventorier, superviser et configurer trois produits Cisco par leurs API :

- **Cisco Catalyst Center** (contrôleur SDN du campus) : API REST (`inventaire.py`, `sante.py`)
- **Cisco Catalyst 8000 / IOS XE** (routeur de site) : RESTCONF & NETCONF/YANG (`routeur.py`)
- **Cisco ACI / APIC** (contrôleur du datacenter) : API REST orientée modèle MIT (`datacenter.py`)
- **Orchestrateur unique idempotent** : `atlas.py`

---

## Arborescence du dépôt

```text
atlas/
├── README.md                  # Installation, configuration, commandes et mode plan B
├── REPONSES.md                # Réponses aux questions, niveau par niveau (0 à 4)
├── .env.exemple               # Modèle de configuration (sans aucun mot de passe)
├── .gitignore                 # Exclut .env, venv/, *.csv, rapport_sante.md, __pycache__/
├── requirements.txt           # Dépendances Python (requests, python-dotenv, ncclient)
├── commun.py                  # Configuration .env, mode plan B et gestion des erreurs
├── inventaire.py              # Niveau 1 : inventaire Catalyst Center + export CSV
├── sante.py                   # Niveau 2 : supervision du campus + rapport_sante.md
├── routeur.py                 # Niveau 3 : configuration Loopback IOS XE (RESTCONF + NETCONF)
├── datacenter.py              # Niveau 4 : déploiement tenant Atlas-Exx sur ACI (1 seul POST)
├── atlas.py                   # Niveau 5 : CLI unique et idempotente (argparse)
├── planb/                     # Réponses JSON/XML enregistrées (mode hors-ligne / secours)
├── postman/                   # Collection Postman fournie (niveau 0)
├── captures/                  # Captures et preuves demandées à chaque niveau
├── tests/                     # Bonus : tests automatiques pytest en mode plan B
└── bonus/                     # Bonus : playbook Ansible (collection cisco.aci)
```

---

## Installation

### Prérequis

- Python **3.10** ou supérieur
- Git
- Postman (pour le niveau 0)
- Accès aux sandboxes **Cisco DevNet Always-On** (ou mode Plan B hors-ligne)

### Mise en place de l'environnement

```bash
# 1. Créer et activer l'environnement virtuel
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# Linux / macOS
source venv/bin/activate

# 2. Installer les dépendances
pip install -r requirements.txt

# (Optionnel pour les tests bonus)
pip install pytest
```

---

## Configuration (`.env`)

Copiez `.env.exemple` vers `.env` (ce fichier est ignoré par Git afin qu'aucun mot de passe ne soit versionné) :

```bash
cp .env.exemple .env
```

Renseignez ensuite vos paramètres :

```ini
ETUDIANT=E07                          # Remplacez par votre code étudiant (E50 à E99)

DNAC_URL=https://sandboxdnac.cisco.com
DNAC_USER=devnetuser
DNAC_PASSWORD=<mot-de-passe>

XE_HOST=<hote-sandbox-c8000>
XE_USER=<utilisateur-genere>
XE_PASSWORD=<mot-de-passe-genere>
XE_RESTCONF_PORT=443
XE_NETCONF_PORT=830

APIC_URL=https://sandboxapicdc.cisco.com
APIC_USER=admin
APIC_PASSWORD=<mot-de-passe>

PLAN_B=0                              # 0 = sandboxes réelles, 1 = mode plan B
VERIFIER_TLS=0                        # 0 = certificats auto-signés des sandboxes (jamais en prod)
```

### Convention de nommage par étudiant (`Exx`)

| Ressource | Règle | Exemple (`E07`) | Exemple (`E50`) |
| --- | --- | --- | --- |
| Interface routeur IOS XE | `Loopback1xx` (`10.100.xx.1/32`) | `Loopback107` / `10.100.7.1` | `Loopback150` / `10.100.50.1` |
| Tenant ACI | `Atlas-Exx` | `Atlas-E07` | `Atlas-E50` |
| Sous-réseau Bridge Domain | `10.1xx.1.1/24` | `10.107.1.1/24` | `10.150.1.1/24` |

> **Règle de sécurité** : ne touchez jamais à `GigabitEthernet1` sur le routeur IOS XE (une garde logicielle est intégrée dans `routeur.py`) et exécutez `python atlas.py nettoyer` à la fin de chaque séance sur sandbox réelle.

---

## Utilisation

### Outil unique (Niveau 5)

Afficher l'aide complète :

```bash
python atlas.py -h
```

Commandes disponibles :

```bash
# Inventaire du campus (affiche le tableau et génère inventaire.csv)
python atlas.py inventaire

# Supervision du campus (génère rapport_sante.md avec alertes)
python atlas.py sante
python atlas.py sante --seuil 100

# Vérifier l'état courant sans rien modifier
python atlas.py etat

# Déployer la Loopback IOS XE + le tenant ACI puis vérifier (idempotent)
python atlas.py deployer

# Nettoyer la Loopback IOS XE + le tenant ACI (idempotent, sans erreur si absent)
python atlas.py nettoyer
```

### Scripts individuels (Niveaux 1 à 4)

```bash
# Niveau 1 : inventaire Catalyst Center
python inventaire.py

# Niveau 2 : rapport de santé (seuil par défaut = 80)
python sante.py
python sante.py --seuil 100 --sortie captures/rapport_sante_seuil_100.md

# Niveau 3 : routeur IOS XE (sans argument : lire, creer, verifier, netconf)
python routeur.py
python routeur.py lire
python routeur.py creer
python routeur.py verifier
python routeur.py netconf
python routeur.py supprimer

# Niveau 4 : datacenter Cisco ACI (sans argument : lister, deployer, verifier)
python datacenter.py
python datacenter.py lister
python datacenter.py deployer
python datacenter.py verifier
python datacenter.py supprimer
```

### Scénario de démonstration finale (5 minutes)

Sur les sandboxes réelles (`PLAN_B=0`) :

```bash
python atlas.py etat
python atlas.py deployer
python atlas.py deployer    # Démontre l'idempotence (« déjà là »)
python atlas.py etat
python atlas.py nettoyer
```

---

## Mode Plan B

Si une sandbox Cisco DevNet est indisponible, lente ou si le port SSH 830 (NETCONF) est filtré :

1. Passez `PLAN_B=1` dans votre fichier `.env`.
2. Les scripts utilisent automatiquement les réponses enregistrées du dossier `planb/` sans envoyer de requête réseau.
3. Consignez la date et le message d'erreur ci-dessous.

### Journal des incidents sandbox

| Date | Sandbox concernée | Message d'erreur constaté | Action |
| --- | --- | --- | --- |
| 29/12/2026 (12h57–13h30 UTC) | Catalyst 8000v Always-On (`devnetsandboxiosxec8k.cisco.com`, `131.226.217.182`) | `Pas de réponse en 15 s : sandbox lente ou en panne, passez en plan B` (`ConnectTimeoutError` / `WinError 10060` sur les ports TCP 443, 830 et 22) | Utilisation du mode `PLAN_B=1` pour le niveau 3 (et vérification `routeur.py`) |
| 29/12/2026 (14h01–14h41 UTC) | ACI Simulator Always-On (`sandboxapicdc.cisco.com`, `131.226.217.153`) | `Pas de réponse en 15 s : sandbox lente ou en panne, passez en plan B` (après un premier test live réussi à 13h41 UTC enregistré dans `captures/sortie_datacenter_niveau4.txt`) | Preuve API live conservée ; capture web UI différée / mode Plan B disponible si besoin |

---

## Bonus réalisés

### 1. Tests automatiques en mode Plan B (`pytest`)

```bash
pytest -v
```

Vérifie l'ensemble des niveaux 1 à 5 (inventaire CSV, alertes et seuils du rapport de santé, protection `GigabitEthernet1`, XML NETCONF, structure du tenant ACI, idempotence d'`atlas.py` et traduction des erreurs HTTP/réseau par `commun.executer`).

### 2. Déploiement ACI via Ansible (`cisco.aci`)

```bash
# Installer la collection officielle Cisco ACI
ansible-galaxy collection install -r bonus/requirements.yml

# Déployer le tenant Atlas-Exx
ansible-playbook -i bonus/inventory.ini bonus/playbook_aci.yml

# Supprimer le tenant Atlas-Exx
ansible-playbook -i bonus/inventory.ini bonus/playbook_aci.yml -e state=absent
```

### 3. Notification Webex du rapport de santé

Ajoutez `WEBEX_TOKEN` et `WEBEX_ROOM_ID` dans `.env`, puis lancez :

```bash
python atlas.py sante --webex
# ou
python sante.py --webex
```
