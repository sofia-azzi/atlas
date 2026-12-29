"""Niveau 4 : Datacenter SDN avec Cisco ACI (APIC).

Déploie en un seul appel POST l'ensemble du tenant Atlas-Exx (VRF, Bridge Domain,
sous-réseau, Application Profile, EPG web/db, filtre PostgreSQL TCP 5432 et
contrat web-vers-db), puis vérifie et nettoie le tenant.
"""
import argparse

import requests

import commun
from commun import DELAI, executer, param, planb

LIBELLES_CLASSES = {
    "fvAEPg": "EPG",
    "fvBD": "Bridge domain",
    "fvCtx": "VRF",
    "vzBrCP": "Contrat",
}

# État simulé en mémoire pour garder la cohérence lors des enchaînements en mode plan B :
# None = utiliser tel quel les fichiers planb/aci_*.json
# True = tenant présent ; False = tenant supprimé
_PLANB_TENANT_PRESENT = None


def nom_tenant():
    """Renvoie le nom du tenant de l'étudiant (ex. E07 -> Atlas-E07)."""
    return f"Atlas-{commun.ETUDIANT}"


def sous_reseau_tenant():
    """Renvoie le sous-réseau du bridge domain (ex. E07 -> 10.107.1.1/24)."""
    return f"10.{100 + commun.numero_etudiant()}.1.1/24"


def _reinitialiser_etat_planb():
    """Réinitialise l'état simulé en mémoire (utile pour les tests unitaires)."""
    global _PLANB_TENANT_PRESENT
    _PLANB_TENANT_PRESENT = None


def _url_apic(chemin):
    return f"{param('APIC_URL').rstrip('/')}{chemin}"


def connexion():
    """Se connecte à l'APIC via /api/aaaLogin.json et renvoie la requests.Session."""
    session = requests.Session()
    session.verify = commun.VERIFIER_TLS

    if commun.PLAN_B:
        planb("aci_login.json")
        return session

    corps = {
        "aaaUser": {
            "attributes": {
                "name": param("APIC_USER"),
                "pwd": param("APIC_PASSWORD"),
            }
        }
    }
    r = session.post(
        _url_apic("/api/aaaLogin.json"),
        json=corps,
        timeout=DELAI,
    )
    r.raise_for_status()
    return session


def lister_tenants(s):
    """Interroge /api/class/fvTenant.json et renvoie la liste des noms de tenants."""
    if commun.PLAN_B:
        donnees = planb("aci_tenants.json")
        noms = [
            item["fvTenant"]["attributes"]["name"]
            for item in donnees.get("imdata", [])
            if "fvTenant" in item
        ]
        tenant = nom_tenant()
        if _PLANB_TENANT_PRESENT is True and tenant not in noms:
            noms.append(tenant)
        elif _PLANB_TENANT_PRESENT is False:
            noms = [n for n in noms if n != tenant]
        return noms

    r = s.get(
        _url_apic("/api/class/fvTenant.json"),
        headers={"Accept": "application/json"},
        timeout=DELAI,
    )
    r.raise_for_status()
    donnees = r.json()
    return [
        item["fvTenant"]["attributes"]["name"]
        for item in donnees.get("imdata", [])
        if "fvTenant" in item
    ]


def tenant_existe(s):
    """Indique si le tenant de l'étudiant est présent sur l'APIC."""
    return nom_tenant() in lister_tenants(s)


def modele_tenant():
    """Renvoie le dictionnaire JSON complet du tenant Atlas-Exx et ses enfants."""
    return {
        "fvTenant": {
            "attributes": {
                "name": nom_tenant(),
                "descr": f"Projet NetOps, etudiant {commun.ETUDIANT}",
            },
            "children": [
                {
                    "fvCtx": {
                        "attributes": {
                            "name": "vrf-prod",
                        }
                    }
                },
                {
                    "fvBD": {
                        "attributes": {
                            "name": "bd-boutique",
                        },
                        "children": [
                            {
                                "fvRsCtx": {
                                    "attributes": {
                                        "tnFvCtxName": "vrf-prod",
                                    }
                                }
                            },
                            {
                                "fvSubnet": {
                                    "attributes": {
                                        "ip": sous_reseau_tenant(),
                                    }
                                }
                            },
                        ],
                    }
                },
                {
                    "vzFilter": {
                        "attributes": {
                            "name": "postgresql",
                        },
                        "children": [
                            {
                                "vzEntry": {
                                    "attributes": {
                                        "name": "tcp-5432",
                                        "etherT": "ip",
                                        "prot": "tcp",
                                        "dFromPort": "5432",
                                        "dToPort": "5432",
                                    }
                                }
                            }
                        ],
                    }
                },
                {
                    "vzBrCP": {
                        "attributes": {
                            "name": "web-vers-db",
                        },
                        "children": [
                            {
                                "vzSubj": {
                                    "attributes": {
                                        "name": "sql",
                                    },
                                    "children": [
                                        {
                                            "vzRsSubjFiltAtt": {
                                                "attributes": {
                                                    "tnVzFilterName": "postgresql",
                                                }
                                            }
                                        }
                                    ],
                                }
                            }
                        ],
                    }
                },
                {
                    "fvAp": {
                        "attributes": {
                            "name": "boutique",
                        },
                        "children": [
                            {
                                "fvAEPg": {
                                    "attributes": {
                                        "name": "web",
                                    },
                                    "children": [
                                        {
                                            "fvRsBd": {
                                                "attributes": {
                                                    "tnFvBDName": "bd-boutique",
                                                }
                                            }
                                        },
                                        {
                                            "fvRsCons": {
                                                "attributes": {
                                                    "tnVzBrCPName": "web-vers-db",
                                                }
                                            }
                                        },
                                    ],
                                }
                            },
                            {
                                "fvAEPg": {
                                    "attributes": {
                                        "name": "db",
                                    },
                                    "children": [
                                        {
                                            "fvRsBd": {
                                                "attributes": {
                                                    "tnFvBDName": "bd-boutique",
                                                }
                                            }
                                        },
                                        {
                                            "fvRsProv": {
                                                "attributes": {
                                                    "tnVzBrCPName": "web-vers-db",
                                                }
                                            }
                                        },
                                    ],
                                }
                            },
                        ],
                    }
                },
            ],
        }
    }


def deployer(s):
    """Déploie le tenant complet en un seul POST sur /api/mo/uni.json."""
    global _PLANB_TENANT_PRESENT
    tenant = nom_tenant()

    if commun.PLAN_B:
        _PLANB_TENANT_PRESENT = True
        print(f"{tenant} : déployé (HTTP 200, plan B)")
        return 200

    r = s.post(
        _url_apic("/api/mo/uni.json"),
        headers={"Content-Type": "application/json"},
        json=modele_tenant(),
        timeout=DELAI,
    )
    r.raise_for_status()
    print(f"{tenant} : déployé (HTTP {r.status_code})")
    return r.status_code


def verifier(s):
    """Relit le contenu du tenant et affiche chaque objet trouvé."""
    tenant = nom_tenant()

    if commun.PLAN_B:
        if _PLANB_TENANT_PRESENT is False:
            print(f"{tenant} : absent (0 objet relu)")
            return []
        donnees = planb("aci_tenant_contenu.json")
    else:
        chemin = (
            f"/api/mo/uni/tn-{tenant}.json"
            "?query-target=subtree&target-subtree-class=fvCtx,fvBD,fvAEPg,vzBrCP"
        )
        r = s.get(
            _url_apic(chemin),
            headers={"Accept": "application/json"},
            timeout=DELAI,
        )
        r.raise_for_status()
        donnees = r.json()

    objets = []
    for entree in donnees.get("imdata", []):
        for classe, contenu in entree.items():
            nom = contenu.get("attributes", {}).get("name", "")
            objets.append((classe, nom))

    # Tri lisible proche de l'exemple de l'énoncé : EPG, Bridge domain, VRF, Contrat
    ordre = {"fvAEPg": 1, "fvBD": 2, "fvCtx": 3, "vzBrCP": 4}
    objets.sort(key=lambda pair: (ordre.get(pair[0], 99), pair[1]))

    for classe, nom in objets:
        libelle = LIBELLES_CLASSES.get(classe, classe)
        print(f"  {libelle:<13} {nom}")

    if not objets:
        print(f"  Aucun objet trouvé dans le tenant {tenant}.")

    return objets


def supprimer(s):
    """Supprime le tenant de l'étudiant sur /api/mo/uni/tn-Atlas-Exx.json."""
    global _PLANB_TENANT_PRESENT
    tenant = nom_tenant()

    if commun.PLAN_B:
        existe = tenant_existe(s)
        _PLANB_TENANT_PRESENT = False
        if not existe:
            print(f"{tenant} : déjà absent (plan B)")
            return "absent"
        print(f"{tenant} : supprimé (HTTP 200, plan B)")
        return "supprime"

    r = s.delete(
        _url_apic(f"/api/mo/uni/tn-{tenant}.json"),
        headers={"Accept": "application/json"},
        timeout=DELAI,
    )
    if r.status_code == 404:
        print(f"{tenant} : déjà absent (HTTP 404)")
        return "absent"
    r.raise_for_status()
    print(f"{tenant} : supprimé (HTTP {r.status_code})")
    return "supprime"


def main(action=None):
    """Exécute l'action demandée ou enchaîne lister, deployer puis verifier."""
    session = connexion()

    if action == "lister" or action is None:
        tenants = lister_tenants(session)
        print(f"{len(tenants)} tenants sur l'APIC : {', '.join(tenants)}")

    if action == "deployer" or action is None:
        deployer(session)

    if action == "verifier" or action is None:
        verifier(session)

    if action == "supprimer":
        supprimer(session)


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Gère le tenant Atlas-Exx sur Cisco ACI (APIC)."
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=["lister", "deployer", "verifier", "supprimer"],
        help="Action à exécuter (sans argument : lister, deployer puis verifier).",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    executer(main, args.action)
