"""Niveau 5 : Outil NetOps unique d'orchestration Atlas Distribution.

Réunit les modules des niveaux 1 à 4 (inventaire, sante, routeur, datacenter)
derrière une interface en ligne de commande unique et idempotente.
"""
import argparse
import contextlib
import io

import commun
import datacenter
import inventaire
import routeur
import sante
from commun import executer


def _silencieux(fonction, *args, **kwargs):
    """Exécute une fonction en capturant sa sortie standard."""
    tampon = io.StringIO()
    with contextlib.redirect_stdout(tampon):
        return fonction(*args, **kwargs)


def cmd_inventaire(_args):
    """Lance l'inventaire Catalyst Center du niveau 1."""
    return inventaire.main()


def cmd_sante(args):
    """Génère le rapport de santé du campus (niveau 2)."""
    return sante.main(
        seuil=args.seuil,
        fichier_sortie=args.sortie,
        publier_webex=args.webex,
    )


def cmd_deployer(_args):
    """Déploie de façon idempotente la Loopback IOS XE et le tenant ACI, puis vérifie."""
    etudiant = commun.ETUDIANT
    lb_nom = routeur.nom_loopback()
    tn_nom = datacenter.nom_tenant()

    print(f"Déploiement de l'application de l'étudiant {etudiant}")

    # 1/3 Routeur IOS XE (idempotent : PUT retourne 201 si créé, 204 si déjà là)
    etat_lb = _silencieux(routeur.creer)
    msg_lb = "créée" if etat_lb == "creee" else "déjà là"
    print(f"1/3 Routeur      : {lb_nom} {msg_lb}")

    # 2/3 Datacenter Cisco ACI (vérifie la présence avant POST idempotent)
    session = datacenter.connexion()
    etait_present = datacenter.tenant_existe(session)
    _silencieux(datacenter.deployer, session)
    msg_tn = "déjà là" if etait_present else "créé"
    print(f"2/3 Datacenter   : {tn_nom} {msg_tn}")

    # 3/3 Vérification croisée Routeur + Datacenter
    lb_ok = _silencieux(routeur.verifier)
    objets_aci = _silencieux(datacenter.verifier, session)
    nb_aci = len(objets_aci)

    if lb_ok and nb_aci >= 5:
        print(f"3/3 Vérification : conforme ({nb_aci} objets ACI relus)")
        return True

    details = []
    if not lb_ok:
        details.append(f"{lb_nom} non conforme")
    if nb_aci < 5:
        details.append(f"{nb_aci}/5 objets ACI relus")
    print(f"3/3 Vérification : non conforme ({', '.join(details)})")
    return False


def cmd_etat(_args):
    """Affiche l'état actuel de la Loopback et du tenant ACI sans rien modifier."""
    etudiant = commun.ETUDIANT
    lb_nom = routeur.nom_loopback()
    tn_nom = datacenter.nom_tenant()

    print(f"État de l'application de l'étudiant {etudiant}")

    iface = routeur.loopback_existe()
    if iface:
        adresses = iface.get("ietf-ip:ipv4", {}).get("address", [])
        if adresses:
            ip_str = f"{adresses[0].get('ip', '')}/{adresses[0].get('netmask', '')}"
            print(f"Routeur    : {lb_nom} présente ({ip_str})")
        else:
            print(f"Routeur    : {lb_nom} présente")
    else:
        print(f"Routeur    : {lb_nom} absente")

    session = datacenter.connexion()
    tn_present = datacenter.tenant_existe(session)
    if tn_present:
        objets = _silencieux(datacenter.verifier, session)
        print(f"Datacenter : {tn_nom} présent ({len(objets)} objets ACI)")
    else:
        print(f"Datacenter : {tn_nom} absent")

    return {"loopback_presente": iface is not None, "tenant_present": tn_present}


def cmd_nettoyer(_args):
    """Supprime de façon idempotente la Loopback IOS XE et le tenant ACI."""
    etudiant = commun.ETUDIANT
    lb_nom = routeur.nom_loopback()
    tn_nom = datacenter.nom_tenant()

    print(f"Nettoyage de l'application de l'étudiant {etudiant}")

    etat_lb = _silencieux(routeur.supprimer)
    msg_lb = "supprimée" if etat_lb == "supprimee" else "déjà absente"
    print(f"1/2 Routeur    : {lb_nom} {msg_lb}")

    session = datacenter.connexion()
    etait_present = datacenter.tenant_existe(session)
    if etait_present:
        _silencieux(datacenter.supprimer, session)
        msg_tn = "supprimé"
    else:
        msg_tn = "déjà absent"
    print(f"2/2 Datacenter : {tn_nom} {msg_tn}")

    return {"routeur": etat_lb, "datacenter": "supprime" if etait_present else "absent"}


def construire_parser():
    """Construit le parseur argparse documentant les cinq commandes d'Atlas."""
    parser = argparse.ArgumentParser(
        prog="atlas.py",
        description=(
            "Outil NetOps Atlas Distribution : inventorie, supervise et déploie "
            "l'infrastructure sur Catalyst Center, IOS XE et Cisco ACI."
        ),
    )
    sous_cmd = parser.add_subparsers(
        dest="commande",
        required=True,
        title="Commandes disponibles",
        metavar="<commande>",
    )

    p_inv = sous_cmd.add_parser(
        "inventaire",
        help="Affiche l'inventaire Catalyst Center et génère inventaire.csv (niveau 1).",
    )
    p_inv.set_defaults(handler=cmd_inventaire)

    p_sante = sous_cmd.add_parser(
        "sante",
        help="Génère le rapport de santé campus rapport_sante.md avec alertes (niveau 2).",
    )
    p_sante.add_argument(
        "--seuil",
        type=int,
        default=sante.SEUIL_SANTE,
        help=f"Seuil minimal de score réseau (défaut : {sante.SEUIL_SANTE}).",
    )
    p_sante.add_argument(
        "--sortie",
        default=None,
        help="Chemin du rapport Markdown (défaut : rapport_sante.md).",
    )
    p_sante.add_argument(
        "--webex",
        action="store_true",
        help="Envoie le rapport dans un espace Webex (bonus).",
    )
    p_sante.set_defaults(handler=cmd_sante)

    p_dep = sous_cmd.add_parser(
        "deployer",
        help="Crée la Loopback et le tenant ACI de façon idempotente puis vérifie les deux.",
    )
    p_dep.set_defaults(handler=cmd_deployer)

    p_etat = sous_cmd.add_parser(
        "etat",
        help="Indique si la Loopback et le tenant ACI de l'étudiant sont présents.",
    )
    p_etat.set_defaults(handler=cmd_etat)

    p_net = sous_cmd.add_parser(
        "nettoyer",
        help="Supprime la Loopback et le tenant ACI sans erreur s'ils sont déjà absents.",
    )
    p_net.set_defaults(handler=cmd_nettoyer)

    return parser


def main(argv=None):
    parser = construire_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    executer(main)
