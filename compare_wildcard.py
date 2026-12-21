"""Wildcard sur ~2,5 semaines : pour chaque soir candidat, points (non pondérés) jusqu'à la fin de la semaine
d'après la suivante, avec la wildcard ce soir-là contre le plan sans wildcard (transferts normaux).

    python3 compare_wildcard.py
"""
import datetime as dt
import assistant as a

cfg0 = a.lire_config()
boot, fixtures, sched, mt, sources = a.charger(cfg0, False)
gw, gw_suiv, jours, commencee = a.gameweek_courante(boot, dt.datetime.now(dt.timezone.utc))
a.PROCHAIN[0] = jours[0]["id"]
gw_suiv = dict(gw_suiv, events=[e for e in boot["events"] if gw_suiv["start_event"] <= e["id"] <= gw_suiv["stop_event"]])
gw3 = next((p for p in boot["phases"] if p["name"].lower().startswith("gameweek") and p["start_event"] == gw_suiv["stop_event"] + 1), None)
a.SEMAINE3[0] = [e for e in boot["events"] if gw3 and gw3["start_event"] <= e["id"] <= gw3["stop_event"]]
joue, matchs = a.construire_calendrier(boot, fixtures, sched)
a.JOUE[0] = joue
a.MALUS_B2B[0] = cfg0["malus_back_to_back"]
saison = a.minutes_saison(boot, False)
joueurs = a.projeter(boot, cfg0, commencee, saison)
try:
    a.defenses(joueurs, saison, matchs, cfg0)
except Exception:
    pass
a.opportunites(joueurs, saison, joue, list(jours) + gw_suiv["events"], cfg0)
equipe, banque, prix_vente, gratuits, cap_dispo, _ = a.mon_equipe(mt, cfg0, joueurs, boot, gw)
# horizon long à poids égal : cette semaine, la suivante et celle d'après comptent pareil
cfg = dict(cfg0, poids_futur=1.0, poids_semaine3=1.0, temps_max_calcul=int(__import__('os').environ.get('DUREE', '60')), transferts_semaine3=True)
args = (joueurs, equipe, banque, prix_vente, gratuits, cap_dispo, jours, joue, gw_suiv, cfg)
tot = lambda r: sum(jp["points"] for jp in r["plan"] + r["plan2"] + r.get("plan3", []))
soirs = lambda r: " | ".join("-".join(str(len(jp["titulaires"])) for jp in r[k]) for k in ("plan", "plan2", "plan3") if r.get(k))
nom = lambda q: joueurs[q]["nom"]
base = a.optimiser(*args, transferts=True)
print(f"Horizon : {len(base['plan'])} + {len(base['plan2'])} + {len(base.get('plan3', []))} soirs")
print(f"SANS wildcard : {tot(base):.0f} pts | joueurs par soir {soirs(base)} | écart d'optimalité {base['ecart']} (temps max atteint : {base['duree_max_atteinte']})")
import os
_seul, _, _rachat = os.environ.get('SEUL', '').partition('|')
if _rachat:
    os.environ["RACHAT"] = _rachat
_liste = [x.strip() for x in _seul.split(',') if x.strip()]
_tous = list(jours) + gw_suiv["events"] + a.SEMAINE3[0]
cands = [e for e in _tous if e['name'] in _liste] if _liste else list(jours[:3]) + gw_suiv["events"][:1]
for ev in ([] if os.environ.get("RACHAT") else cands):
    f = a.optimiser(*args, transferts=True, joker_ev=ev["id"])
    if not f:
        continue
    jp = next(x for x in f["plan"] + f["plan2"] if x["event"]["id"] == ev["id"])
    print(f"WILDCARD {ev['name']} : {tot(f):.0f} pts ({tot(f) - tot(base):+.0f}) | joueurs par soir {soirs(f)} | écart {f['ecart']} (temps max : {f['duree_max_atteinte']})")
    print(f"   équipe : {', '.join(nom(q) for q in sorted(jp['effectif'], key=lambda q: (joueurs[q]['poste'], -joueurs[q]['prix'])))}")
    print(f"   sortent : {', '.join(nom(q) for q in equipe if q not in jp['effectif'])}")


def detail(r, titre):
    """Plan jour par jour : transferts, titulaires, capitaine, points."""
    print(f"--- {titre} : {tot(r):.0f} pts")
    for jp in r["plan"] + r["plan2"] + r.get("plan3", []):
        ev = jp["event"]
        tr = ", ".join(f"{nom(a_)}→{nom(b_)}" for a_, b_ in a.paires(jp["sortants"], jp["entrants"], joueurs))
        tit = ", ".join(nom(q) + (" (C)" if q == jp["capitaine"] else "") for q in jp["titulaires"]) or "—"
        print(f"  {ev['name'].replace('Gameweek ', 'GW').replace(' - ', ' ')} {a.paris(a.z(ev['deadline_time']))[:9]} ~{jp['points']:.0f} : {tit}" + (f" | transferts : {tr}" if tr else ""))


import os
if os.environ.get("DETAIL"):
    detail(base, "SANS wildcard")
    for ev in cands:
        f = a.optimiser(*args, transferts=True, joker_ev=ev["id"])
        if f:
            detail(f, f"AVEC wildcard {ev['name']}")

if os.environ.get("RACHAT"):   # ex. "V.Wembanyama@Gameweek 10 - Day 3" : wildcard puis rachat imposé de ce joueur
    nom_r, _, ev_r = os.environ["RACHAT"].partition("@")
    q_r = next(q for q, p in joueurs.items() if p["nom"] == nom_r)
    ev_id = next(e["id"] for e in _tous if e["name"] == ev_r)
    for ev in cands:
        f = a.optimiser(*args, transferts=True, joker_ev=ev["id"], posseder=[(q_r, ev_id)])
        if f:
            print(f"WILDCARD {ev['name']} + {nom_r} dans l'équipe dès {ev_r} : {tot(f):.0f} pts ({tot(f) - tot(base):+.0f}) | joueurs par soir {soirs(f)}")
            detail(f, f"wildcard {ev['name']} + rachat {nom_r}")
