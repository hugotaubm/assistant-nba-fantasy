"""Joueurs abordables qui jouent les prochains soirs (pour boucher les trous)."""
import datetime as dt, os
import assistant as a

cfg = a.lire_config()
boot, fixtures, sched, mt, sources = a.charger(cfg, False)
gw, gw_suiv, jours, commencee = a.gameweek_courante(boot, dt.datetime.now(dt.timezone.utc))
a.PROCHAIN[0] = jours[0]["id"]
joue, matchs = a.construire_calendrier(boot, fixtures, sched)
a.JOUE[0] = joue
saison = a.minutes_saison(boot, False)
joueurs = a.projeter(boot, cfg, commencee, saison)
budget = float(os.environ.get("BUDGET", "6.2")) * 10
for ev in jours[:2]:
    d = (a.z(ev["deadline_time"]) - dt.timedelta(hours=4)).date()
    liste = sorted(((a.ev_jour(p, ev["id"], joue, d), q) for q, p in joueurs.items() if p["prix"] <= budget), reverse=True)[:8]
    print(f"{ev['name']} :")
    for v, q in liste:
        if v <= 0:
            break
        p = joueurs[q]
        tot = sum(a.ev_jour(p, e["id"], joue, (a.z(e["deadline_time"]) - dt.timedelta(hours=4)).date()) for e in jours)
        print(f"  {p['nom']} ({p['equipe']}, {'BC' if p['poste'] == 1 else 'FC'}, {p['prix'] / 10} M$) : {v:.0f} pts ce soir-là | semaine {tot:.0f} pts")
h = next(p for p in joueurs.values() if p["nom"] == "B.Hyland")
print(f"Référence B.Hyland : semaine {sum(a.ev_jour(h, e['id'], joue, (a.z(e['deadline_time']) - dt.timedelta(hours=4)).date()) for e in jours):.0f} pts")
