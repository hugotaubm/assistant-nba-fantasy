"""All-Star (chip « rich ») : meilleur cinq possible ce soir sans limite de budget, en changeant le moins
de joueurs possible (le reste de l'effectif est gardé). Écrit rapport/allstar_plan.json pour agir.py.

    python3 allstar.py
"""
import datetime as dt, itertools, json
import assistant as a

cfg = a.lire_config()
boot, fixtures, sched, mt, sources = a.charger(cfg, False)
gw, gw_suiv, jours, commencee = a.gameweek_courante(boot, dt.datetime.now(dt.timezone.utc))
a.PROCHAIN[0] = jours[0]["id"]
joue, matchs = a.construire_calendrier(boot, fixtures, sched)
a.JOUE[0] = joue
a.MALUS_B2B[0] = cfg["malus_back_to_back"]
saison = a.minutes_saison(boot, False)
joueurs = a.projeter(boot, cfg, commencee, saison)
try:
    a.defenses(joueurs, saison, matchs, cfg)
except Exception:
    pass
equipe, banque, prix_vente, _, _, _ = a.mon_equipe(mt, cfg, joueurs, boot, gw)
ev = jours[0]
date = (a.z(ev["deadline_time"]) - dt.timedelta(hours=4)).date()
val = {q: a.ev_jour(p, ev["id"], joue, date) for q, p in joueurs.items()}
top = sorted((q for q in val if val[q] > 0), key=lambda q: -val[q])[:28]
eq_ = lambda q: joueurs[q]["equipe_id"]
po = lambda q: joueurs[q]["poste"]
meilleur = None
for combo in sorted(itertools.combinations(top, 5), key=lambda c: -sum(val[q] for q in c)):
    nb = [po(q) for q in combo].count(1)
    if not 2 <= nb <= 3:
        continue
    besoin = {1: 5 - nb, 2: 5 - (5 - nb)}
    gardes, equipes = [], [eq_(q) for q in combo]
    for q in sorted((q for q in equipe if q not in combo), key=lambda q: -val[q]):
        if besoin[po(q)] > 0 and equipes.count(eq_(q)) < 2:
            gardes.append(q); equipes.append(eq_(q)); besoin[po(q)] -= 1
    if all(v == 0 for v in besoin.values()) and max(equipes.count(t) for t in equipes) <= 2:
        meilleur = (combo, gardes)
        break
combo, gardes = meilleur
# remplaçants : au moins un joueur qui joue ce soir par poste sur le banc (remplacement automatique si un
# titulaire ne joue pas) ; on remplace pour ce soir un remplaçant qui ne joue pas (l'équipe revient demain)
for t in (1, 2):
    if any(val[q] > 0 and po(q) == t for q in gardes):
        continue
    sortable = sorted((q for q in gardes if po(q) == t and val[q] <= 0), key=lambda q: joueurs[q]["proj"])
    equipes = [eq_(q) for q in list(combo) + gardes]
    for o in sortable:
        dispo = [q for q in sorted(val, key=lambda q: -val[q]) if val[q] > 0 and po(q) == t and q not in combo
                 and q not in gardes and (equipes.count(eq_(q)) - (1 if eq_(o) == eq_(q) else 0)) < 2]
        if dispo:
            gardes[gardes.index(o)] = dispo[0]
            break
sortants = [q for q in equipe if q not in combo and q not in gardes]
entrants = [q for q in list(combo) + gardes if q not in equipe]
paires = [(o, i) for t in (1, 2) for o, i in zip([q for q in sortants if po(q) == t], [q for q in entrants if po(q) == t])]
base = sorted((val[q] for q in equipe), reverse=True)
plan = dict(event=ev["id"], nom=ev["name"], paires=paires, titulaires=list(combo),
            points=round(sum(val[q] for q in combo)), calcul=dt.datetime.now(dt.timezone.utc).isoformat())
(a.ICI / "rapport" / "allstar_plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
print(f"All-Star {ev['name']} : cinq ~{plan['points']} pts — " + ", ".join(f"{joueurs[q]['nom']} ({joueurs[q]['equipe']}, {val[q]:.0f})" for q in combo))
print("Banc : " + ", ".join(f"{joueurs[q]['nom']} ({val[q]:.0f})" for q in gardes))
print("Transferts : " + " ; ".join(f"{joueurs[o]['nom']} → {joueurs[i]['nom']}" for o, i in paires))
