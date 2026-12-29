"""Niveau 2 : Supervision du campus Cisco Catalyst Center.

Réutilise jeton(), lire() et equipements() du niveau 1 pour interroger la santé
du réseau, la santé des clients et les incidents, puis génère rapport_sante.md.
"""
import argparse
import os
from datetime import datetime
from pathlib import Path

import requests

import commun
from commun import DELAI, DOSSIER, executer
from inventaire import equipements, jeton, lire

# Seuil minimal de santé du réseau en dessous duquel une alerte est levée
SEUIL_SANTE = 80

ORDRE_PRIORITE = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def sante_reseau(token):
    """Récupère les indicateurs de santé globale du réseau."""
    return lire("/dna/intent/api/v1/network-health", token, "dnac_network_health.json")


def sante_clients(token):
    """Récupère le nombre et le score des clients filaires et sans fil."""
    return lire("/dna/intent/api/v1/client-health", token, "dnac_client_health.json")


def incidents(token):
    """Récupère la liste des incidents remontés par Catalyst Center."""
    return lire("/dna/intent/api/v1/issues", token, "dnac_issues.json")


def extraire_incidents_ouverts(liste_incidents):
    """Filtre les incidents actifs et les trie par priorité (P1 -> P4)."""
    ouverts = [
        inc for inc in liste_incidents
        if str(inc.get("status", "")).lower() == "active"
    ]
    ouverts.sort(
        key=lambda inc: (
            ORDRE_PRIORITE.get(str(inc.get("priority", "")).upper(), 99),
            inc.get("name", ""),
        )
    )
    return ouverts


def extraire_resume_reseau(donnees_reseau):
    """Extrait le dernier enregistrement de santé réseau."""
    if not donnees_reseau:
        return {}
    return donnees_reseau[-1]


def extraire_details_clients(donnees_clients):
    """Extrait les scores par catégorie (ALL, WIRED, WIRELESS)."""
    if not donnees_clients:
        return []
    details = []
    for bloc in donnees_clients:
        for item in bloc.get("scoreDetail", []):
            cat = item.get("scoreCategory", {})
            nom_cat = cat.get("value", "INCONNU")
            score = item.get("scoreValue")
            nb_clients = item.get("clientCount", 0)
            details.append({
                "categorie": nom_cat,
                "clients": nb_clients,
                "score": score,
            })
    return details


def calculer_alertes(resume_reseau, liste_equipements, incidents_ouverts, seuil=SEUIL_SANTE):
    """Calcule la liste des alertes selon les trois règles métier d'Atlas."""
    alertes = []

    score_global = resume_reseau.get("healthScore")
    if score_global is not None and score_global < seuil:
        alertes.append(f"Santé du réseau à {score_global}, sous le seuil de {seuil}")

    injoignables = [
        eq.get("hostname") or eq.get("managementIpAddress") or "inconnu"
        for eq in liste_equipements
        if str(eq.get("reachabilityStatus", "")).lower() != "reachable"
    ]
    if injoignables:
        alertes.append(f"Équipements injoignables : {', '.join(injoignables)}")

    critiques = [
        inc for inc in incidents_ouverts
        if str(inc.get("priority", "")).upper() in {"P1", "P2"}
    ]
    if critiques:
        alertes.append(f"{len(critiques)} incident(s) actif(s) de priorité P1 ou P2")

    return alertes


def formater_score_client(score):
    """Formate un score client : -1 signifie aucun client connecté."""
    if score is None or score == -1:
        return "Aucun client"
    return f"{score}/100"


def construire_rapport(
    liste_equipements,
    donnees_reseau,
    donnees_clients,
    donnees_incidents,
    seuil=SEUIL_SANTE,
    horodatage=None,
):
    """Construit le rapport Markdown complet en quatre parties."""
    date_str = horodatage or datetime.now().strftime("%d/%m/%Y %H:%M")
    resume_reseau = extraire_resume_reseau(donnees_reseau)
    details_clients = extraire_details_clients(donnees_clients)
    incidents_ouverts = extraire_incidents_ouverts(donnees_incidents)
    alertes = calculer_alertes(resume_reseau, liste_equipements, incidents_ouverts, seuil=seuil)

    lignes = [
        f"# État du campus Atlas · {date_str}",
        "",
        "## Alertes",
        "",
    ]

    if alertes:
        for alerte in alertes:
            lignes.append(f"- {alerte}")
    else:
        lignes.append("- Aucune alerte détectée.")

    score_global = resume_reseau.get("healthScore", "N/A")
    total_eq = resume_reseau.get("totalCount", len(liste_equipements))
    bonne_sante = resume_reseau.get("goodCount", "N/A")
    moyenne_sante = resume_reseau.get("fairCount", 0)
    mauvaise_sante = resume_reseau.get("badCount", "N/A")

    lignes.extend([
        "",
        "## Équipements",
        "",
        f"- **Score global de santé réseau** : {score_global}/100 (seuil : {seuil})",
        f"- **Répartition** : {total_eq} total · {bonne_sante} en bonne santé · "
        f"{moyenne_sante} santé moyenne · {mauvaise_sante} en mauvaise santé",
        "",
        "| Nom | Adresse IP | Modèle | Version | État |",
        "| --- | --- | --- | --- | --- |",
    ])
    for eq in liste_equipements:
        lignes.append(
            f"| {eq.get('hostname') or '-'} | {eq.get('managementIpAddress') or '-'} | "
            f"{eq.get('platformId') or eq.get('type') or '-'} | "
            f"{eq.get('softwareVersion') or '-'} | {eq.get('reachabilityStatus') or '-'} |"
        )

    lignes.extend([
        "",
        "## Clients",
        "",
        "| Catégorie | Nombre de clients | Score |",
        "| --- | --- | --- |",
    ])
    if details_clients:
        for c in details_clients:
            lignes.append(
                f"| {c['categorie']} | {c['clients']} | {formater_score_client(c['score'])} |"
            )
    else:
        lignes.append("| - | 0 | Aucun client |")

    lignes.extend([
        "",
        "## Incidents ouverts",
        "",
    ])
    if incidents_ouverts:
        lignes.extend([
            "| Priorité | Catégorie | Incident | Occurrences |",
            "| --- | --- | --- | --- |",
        ])
        for inc in incidents_ouverts:
            lignes.append(
                f"| {inc.get('priority', '-')} | {inc.get('category', '-')} | "
                f"{inc.get('name', '-')} | {inc.get('issue_occurence_count', '-')} |"
            )
    else:
        lignes.append("Aucun incident ouvert.")

    lignes.append("")
    return "\n".join(lignes), alertes


def envoyer_webex(markdown):
    """Bonus : envoie le rapport de santé dans un espace Webex via son API REST."""
    if commun.PLAN_B:
        print("Webex : envoi simulé (mode plan B)")
        return 200

    token_webex = os.getenv("WEBEX_TOKEN")
    room_id = os.getenv("WEBEX_ROOM_ID")
    if not token_webex or not room_id:
        raise SystemExit("WEBEX_TOKEN et WEBEX_ROOM_ID doivent être renseignés dans .env")

    r = requests.post(
        "https://webexapis.com/v1/messages",
        headers={
            "Authorization": f"Bearer {token_webex}",
            "Content-Type": "application/json",
        },
        json={"roomId": room_id, "markdown": markdown},
        timeout=DELAI,
    )
    r.raise_for_status()
    print("Webex : rapport envoyé avec succès.")
    return r.status_code


def main(seuil=SEUIL_SANTE, fichier_sortie=None, publier_webex=False):
    """Interroge Catalyst Center et génère rapport_sante.md."""
    token = jeton()
    liste_eq = equipements(token)
    donnees_reseau = sante_reseau(token)
    donnees_clients = sante_clients(token)
    donnees_incidents = incidents(token)

    contenu, alertes = construire_rapport(
        liste_eq,
        donnees_reseau,
        donnees_clients,
        donnees_incidents,
        seuil=seuil,
    )

    destination = Path(fichier_sortie) if fichier_sortie else DOSSIER / "rapport_sante.md"
    destination.write_text(contenu, encoding="utf-8")

    print(f"Rapport généré : {destination.name} ({len(alertes)} alerte(s), seuil={seuil})")
    for alerte in alertes:
        print(f"  - {alerte}")

    if publier_webex:
        envoyer_webex(contenu)

    return contenu, alertes, destination


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Supervise le campus Catalyst Center et produit rapport_sante.md."
    )
    parser.add_argument(
        "--seuil",
        type=int,
        default=SEUIL_SANTE,
        help=f"Seuil d'alerte pour le score de santé réseau (défaut : {SEUIL_SANTE}).",
    )
    parser.add_argument(
        "--sortie",
        default=None,
        help="Chemin du fichier Markdown à générer (défaut : rapport_sante.md).",
    )
    parser.add_argument(
        "--webex",
        action="store_true",
        help="Envoie également le rapport dans un espace Webex (bonus).",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    executer(main, args.seuil, args.sortie, args.webex)
