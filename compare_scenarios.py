"""Compare des plans de transferts sur ~3 semaines (poids égal) : libre, joueur gardé, transfert imposé ce soir.

    GARDER=V.Wembanyama python3 compare_scenarios.py
"""
import datetime as dt, os
import assistant as a

cfg0 = a.lire_config()
boot, fixtures, sched, mt, sources = a.charger(cfg0, False)
gw, gw_suiv, jours, commencee = a.gameweek_courante(boot, dt.datetime.now(dt.timezone.utc))
a.PROCHAIN[0] = jours[0]["id"]
gw_suiv = dict(gw_suiv, events=[e for e in boot["events"] if gw_suiv["start_event"] <= e["id"] <= gw_suiv["stop_event"]])
gw3 = next((p for p in boot["phases"] if p["name"].lower().startswith("gameweek") and p["start_event"] == gw_suiv["stop_event"] + 1), None)
a.SEMAINE3[0] = [e for e in boot["events"] if gw3 and gw3["start_event"] <= e["id"] <= gw3["stop_event"]]
# PRESENTS=Nom1,Nom2 : joueurs comptés rétablis (plus de décote blessure sur l'horizon)
_pres = [x.strip() for x in os.environ.get("PRESENTS", "").split(",") if x.strip()]
if _pres:
    cfg0 = dict(cfg0, presents_prochain=list(cfg0.get("presents_prochain", [])) + _pres, absents_prochain_event=jours[0]["id"])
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
cfg = dict(cfg0, poids_futur=1.0, poids_semaine3=1.0, temps_max_calcul=int(os.environ.get("DUREE", "90")), transferts_semaine3=True)
garder = [x.strip() for x in os.environ.get("GARDER", "").split(",") if x.strip()]
cfg_g = dict(cfg, joueurs_bloques=list(cfg["joueurs_bloques"]) + garder)
nom = lambda q: joueurs[q]["nom"] + f" ({joueurs[q]['equipe']})"
tot = lambda r, ks=("plan", "plan2", "plan3"): sum(jp["points"] for k in ks for jp in r.get(k, []))


def resume(r, titre, ref=None):
    t = tot(r)
    print(f"=== {titre} : {t:.0f} pts sur 3 semaines" + (f" ({t - ref:+.0f} vs plan libre)" if ref is not None else "")
          + f" | cette semaine {tot(r, ('plan',)):.0f} | écart optim {r['ecart']}")
    for k in ("plan", "plan2", "plan3"):
        for jp in r.get(k, []):
            tr = ", ".join(f"{nom(s)}→{nom(e)}" for s, e in a.paires(jp["sortants"], jp["entrants"], joueurs))
            if tr:
                print(f"   {jp['event']['name'].replace('Gameweek ', 'GW').replace(' - ', ' ')} : {tr}")
    print("   joueurs/soir cette semaine : " + "-".join(str(len(jp["titulaires"])) for jp in r["plan"])
          + f" | ce soir : {', '.join(joueurs[q]['nom'] for q in r['plan'][0]['titulaires'])} ~{r['plan'][0]['points']:.0f}")


sc = [("Plan libre", cfg, False), ("Plan libre + 1 transfert dès ce soir", cfg, True)]
if garder:
    sc += [(f"En gardant {', '.join(garder)}", cfg_g, False), (f"En gardant {', '.join(garder)} + 1 transfert dès ce soir", cfg_g, True)]
ref = None
for titre, c, soir in sc:
    r = a.optimiser(joueurs, equipe, banque, prix_vente, gratuits, cap_dispo, jours, joue, gw_suiv, c, transferts=True, entree_jour0=soir)
    if not r:
        print(f"=== {titre} : pas de solution")
        continue
    resume(r, titre, ref)
    ref = tot(r) if ref is None else ref
