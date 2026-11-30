"""Semaine prochaine : matchs connus par soir et joueurs qui jouent, pour l'équipe actuelle et l'équipe wildcard."""
import datetime as dt, json
import assistant as a

cfg = a.lire_config()
boot, fixtures, sched, mt, sources = a.charger(cfg, False)
gw, gw_suiv, jours, commencee = a.gameweek_courante(boot, dt.datetime.now(dt.timezone.utc))
joue, matchs = a.construire_calendrier(boot, fixtures, sched)
equipe, *_ = a.mon_equipe(mt, cfg, a.projeter(boot, cfg, commencee, {}), boot, gw)
wc = json.loads((a.ICI / "rapport" / "wildcard_plan.json").read_text(encoding="utf-8"))["equipe"]
el = {e["id"]: e for e in boot["elements"]}
evs = [e for e in boot["events"] if gw_suiv["start_event"] <= e["id"] <= gw_suiv["stop_event"]]
print(f"{gw_suiv['name']} :")
for e in evs:
    nb_eq = sum(1 for t, s in joue.items() if e["id"] in s)
    n = lambda eq: sum(1 for q in eq if e["id"] in joue.get(el[q]["team"], ()))
    print(f"  {e['name'].split(' - ')[-1]} ({a.paris(a.z(e['deadline_time']))}) : {nb_eq} équipes NBA | équipe actuelle {n(equipe)} joueurs | équipe wildcard {n(wc)} joueurs")
