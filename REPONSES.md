# Réponses aux questions — Projet NetOps Atlas Distribution

---

## Niveau 0 · Découverte avec Postman

### 1. Quelle méthode HTTP sert à obtenir le jeton ? Pourquoi pas `GET` ?

La méthode utilisée est **`POST`** (sur `/dna/system/api/v1/auth/token`).
On n'utilise pas `GET` pour deux raisons principales :
- Selon la norme HTTP, `GET` doit être une opération **sûre et en lecture seule** (sans effet de bord), alors que la demande de jeton **crée une ressource de session** côté contrôleur (un jeton JWT temporaire).
- Les requêtes `GET` peuvent être mises en cache ou journalisées plus facilement par des proxies/navigateurs, ce qui est inadapté à une opération d'authentification.

### 2. Dans quel en-tête le jeton est-il ensuite envoyé ? Que se passe-t-il quand il expire ?

Le jeton est transmis dans l'en-tête HTTP **`X-Auth-Token`**.
Lorsqu'il expire (durée de validité typique d'une heure sur Catalyst Center), le contrôleur rejette les requêtes suivantes avec un code **`401 Unauthorized`**. Le client doit alors solliciter un nouveau jeton via `POST /dna/system/api/v1/auth/token`.

### 3. Combien d'équipements compte le campus ? Lesquels sont injoignables ?

- Sur la sandbox **Catalyst Center Always-On** réelle (`https://sandboxdnac.cisco.com`, relevé du 29/12/2026) : le campus compte **4 équipements** (`sw1` `10.10.20.175`, `sw2` `10.10.20.176`, `sw3` `10.10.20.177`, `sw4` `10.10.20.178`, modèle `C9KV-UADP-8P`, version `17.12.1prd9`) et **0 équipement injoignable** (tous sont `Reachable`).
- En mode **Plan B** (`planb/dnac_network_device.json`) : le jeu simulé compte **5 équipements**, dont **1 injoignable** : **`atlas-acc-02`** (`10.10.20.82`, `reachabilityStatus: "Unreachable"`).

### 4. Quel code renvoie la requête sans jeton, et que signifie-t-il ?

Elle renvoie le code **`401 Unauthorized`**. Cela signifie que la requête ne dispose pas d'une authentification valide (jeton absent, mal formé ou expiré) et que le serveur refuse l'accès à la ressource demandée.

### 5. Que signifient les codes `200`, `201`, `204`, `401` et `404` ?

- **`200 OK`** : requête traitée avec succès ; la réponse contient les données demandées dans son corps.
- **`201 Created`** : requête réussie ayant conduit à la création d'une nouvelle ressource (ex. création d'une interface Loopback via `PUT`).
- **`204 No Content`** : requête réussie sans corps de réponse à renvoyer (ex. mise à jour d'une interface existante ou suppression via `DELETE`).
- **`401 Unauthorized`** : authentification requise, absente, invalide ou expirée.
- **`404 Not Found`** : la ressource demandée n'existe pas à l'URL indiquée.

### 6. Dans le JSON de la requête 2, quelle clé contient la liste des équipements ? Citez trois champs d'un équipement.

La liste des équipements est contenue sous la clé **`response`** (un tableau JSON).
Trois champs d'un équipement :
1. `hostname` (nom d'hôte de l'équipement, ex. `atlas-core-01`)
2. `managementIpAddress` (adresse IP d'administration, ex. `10.10.20.80`)
3. `platformId` (modèle matériel, ex. `C9300-24U`)
*(Autres champs présents : `softwareVersion`, `reachabilityStatus`, `role`, `family`, `serialNumber`, `id`.)*

### Preuve — Description partie par partie d'une requête réussie

Requête : **« 2. Lister les équipements »** (Catalyst Center)

- **Méthode** : `GET`
- **URL** : `https://sandboxdnac.cisco.com/dna/intent/api/v1/network-device`
- **En-têtes envoyés** :
  - `X-Auth-Token: <jeton JWT obtenu à l'étape 1>`
  - `Accept: application/json`
- **Code de retour** : `200 OK`
- **Corps de la réponse (extrait JSON réel de la sandbox)** :
  ```json
  {
    "response": [
      {
        "hostname": "sw1",
        "managementIpAddress": "10.10.20.175",
        "platformId": "C9KV-UADP-8P",
        "softwareVersion": "17.12.1prd9",
        "reachabilityStatus": "Reachable"
      }
    ],
    "version": "1.0"
  }
  ```

---

## Niveau 1 · Premier script Python : l'inventaire

### 1. À quoi sert le paramètre `timeout` ? Que se passe-t-il sans lui si la sandbox ne répond plus ?

`timeout=DELAI` (15 secondes dans `commun.py`) fixe le temps maximal pendant lequel `requests` attend l'établissement de la connexion et la réception de la réponse.
Sans `timeout`, la bibliothèque attend **indéfiniment** : si la sandbox tombe en panne ou qu'un équipement réseau laisse tomber les paquets sans fermer la session TCP, le script reste figé sans jamais rendre la main.

### 2. Que fait `raise_for_status()` ?

`r.raise_for_status()` inspecte le code HTTP de la réponse :
- pour un code de succès (`2xx`), elle ne fait rien ;
- pour une erreur client (`4xx`) ou serveur (`5xx`), elle lève une exception `requests.exceptions.HTTPError`, qui est ensuite interceptée et traduite en message lisible par `commun.executer()`.

### 3. Pourquoi ranger les mots de passe dans `.env` plutôt que dans le code ?

- **Sécurité** : `.env` est exclu par `.gitignore`, ce qui évite de divulguer des identifiants dans un dépôt Git ou son historique.
- **Portabilité** : chaque utilisateur ou environnement (dev, préproduction, production) garde ses propres secrets sans modifier le code source.
- **Conformité** : facilite la rotation des mots de passe sans recréer de commits applicatifs.

### 4. `verify=False` désactive la vérification du certificat : quel risque en production ?

En désactivant la vérification TLS, le script accepte n'importe quel certificat sans vérifier son autorité de certification ni l'identité de l'hôte. En production, cela expose à une attaque **Man-in-the-Middle (MitM)** : un attaquant sur le chemin réseau peut intercepter la connexion HTTPS, récupérer les identifiants/jetons d'administration et altérer les requêtes envoyées aux équipements réseau.

---

## Niveau 2 · Superviser le campus

### 1. Les trois ressources renvoient-elles la même structure JSON ? Laquelle est la plus difficile à lire, et pourquoi ?

Toutes utilisent une enveloppe contenant la clé `"response"` (une liste), mais leurs structures internes sont très différentes :
- `/network-health` : un dictionnaire plat dans `response[0]` (`healthScore`, `goodCount`, `badCount`, etc.), complété par des champs récapitulatifs à la racine (`latestHealthScore`).
- `/issues` : une liste plate d'objets incidents simples (`priority`, `status`, `category`, `name`).
- `/client-health` : **la plus difficile à lire**, car les données sont fortement imbriquées (`response[0] -> scoreDetail[] -> scoreCategory.value`), la clé `scoreCategory` est répétée à deux niveaux, et l'API utilise une valeur sentinelle **`-1`** pour indiquer qu'aucun client n'est présent dans une catégorie.

### 2. Votre rapport compte combien de requêtes ? Comment le rendre plus rapide s'il fallait le lancer toutes les 5 minutes ?

Le script envoie **5 requêtes HTTP** par exécution :
1. `POST /dna/system/api/v1/auth/token` (authentification)
2. `GET /dna/intent/api/v1/network-device`
3. `GET /dna/intent/api/v1/network-health`
4. `GET /dna/intent/api/v1/client-health`
5. `GET /dna/intent/api/v1/issues`

Pour l'accélérer en exécution toutes les 5 minutes :
- **Réutiliser le jeton** tant qu'il n'a pas expiré (~1 heure) au lieu de rappeler `/auth/token` à chaque cycle ;
- **Paralléliser les 4 requêtes `GET`** (via `concurrent.futures.ThreadPoolExecutor` ou `asyncio` + `httpx`) ;
- **Réutiliser une `requests.Session()`** pour bénéficier du *HTTP keep-alive* et éviter de renégocier TLS à chaque appel ;
- **Mettre en cache l'inventaire** (`network-device`), qui varie beaucoup moins souvent que les métriques de santé.

### 3. Comparez avec la supervision SNMP : qu'apporte un contrôleur comme Catalyst Center ?

En supervision SNMP classique, l'outil doit interroger chaque équipement un par un par OID, gérer les différences de MIB entre modèles et corréler manuellement les alertes et traps.
Un contrôleur SDN comme **Catalyst Center** apporte :
- un **point d'accès unique et standardisé** (API REST/JSON) pour l'ensemble du campus ;
- des **indicateurs agrégés prêts à l'emploi** (score de santé global réseau et clients filaires/Wi-Fi) ;
- une **corrélation intelligente des incidents** avec priorisation (`P1` à `P4`) et diagnostic de cause racine (*Assurance*).

---

## Niveau 3 · Configurer un routeur IOS XE par API

### 1. Lancez `creer` deux fois. Quels codes HTTP obtenez-vous, et pourquoi sont-ils différents ?

- **Premier lancement** : **`201 Created`** — l'interface `Loopback1xx` n'existait pas encore ; le routeur l'a créée.
- **Deuxième lancement** : **`204 No Content`** — l'interface existait déjà ; la requête `PUT` l'a remplacée/confirmée avec succès sans avoir besoin de renvoyer un corps de réponse.

### 2. `PUT`, `PATCH` ou `POST` pour créer une interface : quelle différence ?

- **`PUT`** (sur `.../interface=Loopback1xx`) : crée la ressource à l'URI spécifiée ou la **remplace intégralement** si elle existe déjà. Opération **idempotente**.
- **`PATCH`** (sur `.../interface=Loopback1xx`) : effectue une **modification partielle** (fusion de champs) sur une interface existante sans écraser les attributs non mentionnés.
- **`POST`** (sur la collection `.../interfaces`) : crée uniquement une nouvelle entrée ; si l'interface existe déjà, l'API renvoie une erreur **`409 Conflict`**. Opération **non idempotente**.

### 3. Comparez la Loopback lue en RESTCONF (JSON) et en NETCONF (XML) : est-ce le même modèle YANG ?

**Oui**, c'est strictement le **même modèle YANG** normalisé par l'IETF (`ietf-interfaces`, augmenté par `ietf-ip` et `iana-if-type`). On retrouve exactement les mêmes nœuds (`name`, `description`, `type`, `enabled`, `ipv4/address/ip`, `netmask`). Seuls le protocole de transport et l'encodage changent :
- **RESTCONF** : HTTPS + encodage **JSON** (`application/yang-data+json`)
- **NETCONF** : SSH (port 830) + encodage **XML** (`<rpc-reply><data>...`)

### 4. Connectez-vous en SSH au routeur et tapez `show running-config interface Loopback1xx` : que voyez-vous ?

On observe la configuration IOS XE native générée automatiquement par le routeur à partir de la transaction RESTCONF/YANG :

```text
interface Loopback1xx
 description Projet Atlas - etudiant Exx
 ip address 10.100.xx.1 255.255.255.255
end
```

L'état CLI (`running-config`) et les datastores YANG (RESTCONF/NETCONF) sont parfaitement synchronisés.

---

## Niveau 4 · Datacenter SDN avec ACI

### 1. Lancez `deployer` deux fois : que se passe-t-il ? Pourquoi est-ce une qualité ?

Les deux appels `POST /api/mo/uni.json` réussissent avec un code **`200 OK`**, sans provoquer d'erreur ni créer de doublons : l'APIC identifie chaque objet par son *Distinguished Name* (`dn`, par exemple `uni/tn-Atlas-Exx`) et converge vers l'état déclaré.
Cette propriété s'appelle l'**idempotence**. C'est une qualité majeure en automatisation réseau : elle garantit qu'un déploiement peut être relancé sans danger (reprise après incident, exécution périodique ou pipeline CI/CD) pour garantir la conformité de l'infrastructure.

### 2. Quel EPG fournit le contrat, lequel le consomme ? Que se passe-t-il pour un flux HTTP de `web` vers `db` ?

- L'EPG **`db`** **fournit** le contrat `web-vers-db` (relation `fvRsProv`).
- L'EPG **`web`** **consomme** le contrat `web-vers-db` (relation `fvRsCons`).
- Un flux **HTTP** (TCP port 80) de `web` vers `db` est **bloqué** : Cisco ACI fonctionne selon une politique de **liste blanche** (*zero-trust*), où tout trafic entre deux EPG est interdit par défaut, et le contrat `web-vers-db` n'autorise que le filtre `postgresql` (`TCP 5432`).

### 3. Ouvrez l'interface web de l'APIC et retrouvez votre tenant : quel lien voyez-vous entre l'objet de l'interface et votre JSON ?

Il existe une **correspondance exacte 1 pour 1** entre l'arborescence visible dans l'interface graphique de l'APIC (*Management Information Tree*, MIT) et les objets imbriqués (`children`) du JSON envoyé :
- `Tenant` (`fvTenant`) → `Networking / VRFs` (`fvCtx`) et `Bridge Domains` (`fvBD`, avec son `fvSubnet`)
- `Contracts` (`vzBrCP` → `vzSubj`) et `Filters` (`vzFilter` → `vzEntry`)
- `Application Profiles` (`fvAp`) → `Application EPGs` (`fvAEPg` `web` et `db`, reliés au BD via `fvRsBd` et au contrat via `fvRsCons`/`fvRsProv`).

L'interface web de l'APIC consomme d'ailleurs la même API REST JSON en arrière-plan.

### 4. Comparez avec le niveau 3 : ici, on décrit une intention ou on configure des équipements ?

- Au **niveau 3 (IOS XE)**, on configure directement **un équipement précis** (approche équipement par équipement : création d'une interface Loopback sur un routeur identifié).
- Au **niveau 4 (Cisco ACI)**, on exprime une **intention applicative déclarative** (isolation par tenant, groupes de serveurs `web`/`db`, contrat autorisant uniquement PostgreSQL TCP 5432) au contrôleur SDN central (l'APIC). C'est l'APIC qui traduit automatiquement cette politique en configurations distribuées sur l'ensemble des commutateurs Spine/Leaf de la fabric.
