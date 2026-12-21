"""Agir sur ton équipe NBA Fantasy à ta place (GitHub Actions, avec le secret NBA_COOKIE).

    python3 agir.py sonde                 # lecture seule : accès au compte, méthodes acceptées par le site
    python3 agir.py test_sauvegarde       # réenregistre ton équipe À L'IDENTIQUE (aucun changement)
    python3 agir.py wildcard              # simulation : affiche ce qui serait envoyé, n'envoie rien
    python3 agir.py wildcard --executer CODE   # exécute, seulement si CODE = code affiché par la simulation

Garde-fous : rien n'est envoyé sans --executer et le bon code ; la wildcard doit être disponible ; les
transferts ne partent JAMAIS sans le chip wildcard ; budget, 10 joueurs, 5 BC / 5 FC et 2 max par équipe
vérifiés avant l'envoi ; équipe relue après l'envoi. Le cookie n'est jamais affiché.
"""
import hashlib, json, os, sys, urllib.error, urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
SITE = "https://nbafantasy.nba.com"
API = SITE + "/api/"


def cookie():
    c = os.environ.get("NBA_COOKIE", "").strip()
    if c.lower().startswith("cookie:"):
        c = c.split(":", 1)[1].strip()
    if not c:
        sys.exit("Pas de cookie (secret NBA_COOKIE) : impossible d'agir sur le compte.")
    return c


def entetes(methode="GET"):
    c = cookie()
    h = {"Cookie": c, "User-Agent": "Mozilla/5.0 (assistant-nba-fantasy perso)", "Accept": "application/json",
         "Referer": SITE + "/my-team", "Origin": SITE}
    csrf = next((p.split("=", 1)[1] for p in c.split("; ") if p.startswith("csrftoken=")), None)
    if csrf and methode != "GET":
        h["X-CSRFToken"] = csrf
    if methode in ("POST", "PUT"):
        h["Content-Type"] = "application/json"
    return h


def appel(methode, chemin, donnees=None):
    corps = json.dumps(donnees).encode() if donnees is not None else None
    req = urllib.request.Request(API + chemin, data=corps, headers=entetes(methode), method=methode)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            brut = r.read()
            return r.status, dict(r.headers), (json.loads(brut) if brut[:1] in (b"{", b"[") else brut[:300].decode(errors="replace"))
    except urllib.error.HTTPError as ex:
        brut = ex.read()[:500].decode(errors="replace")
        return ex.code, dict(ex.headers), brut


def config():
    return json.loads((ICI / "config.json").read_text(encoding="utf-8"))


def sonde():
    eid = config()["id_equipe"]
    code, _, mt = appel("GET", f"my-team/{eid}/")
    print(f"GET my-team : {code}")
    if code == 200:
        print("  joueurs :", [p["element"] for p in mt["picks"]], "| transferts :", mt.get("transfers"))
        print("  chips :", [(c.get("name"), c.get("status_for_entry"), c.get("is_pending")) for c in mt.get("chips", [])])
    for chemin in (f"entry/{eid}/transfers/", f"entry/{eid}/history/", f"entry/{eid}/transfers-latest/"):
        code, _, r = appel("GET", chemin)
        if isinstance(r, list):
            r = r[-8:]
        elif isinstance(r, dict) and "current" in r:
            r = dict(current=r["current"][-2:], chips=r.get("chips"))
        print(f"GET {chemin} : {code} | {str(r)[:900]}")
    # points en direct du Gameday en cours
    try:
        _, _, h = appel("GET", f"entry/{eid}/history/")
        ev = h["current"][-1]["event"]
        _, _, pk = appel("GET", f"entry/{eid}/event/{ev}/picks/")
        _, _, live = appel("GET", f"event/{ev}/live/")
        boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
        el = {e["id"]: e for e in boot["elements"]}
        st = {e["id"]: e.get("stats", {}) for e in (live.get("elements", []) if isinstance(live, dict) else [])}
        print(f"EN DIRECT event {ev} : {pk.get('entry_history', {}) if isinstance(pk, dict) else pk}")
        for p in (pk.get("picks", []) if isinstance(pk, dict) else []):
            s_ = st.get(p["element"], {})
            print(f"  {'TIT ' if p['position'] <= 5 else 'banc'} {el[p['element']]['web_name']:<14} x{p.get('multiplier')} "
                  f"{s_.get('total_points')} pts, {s_.get('minutes')} min")
        for c in boot.get("chips", []):
            if False: print(f"  CHIP jeu : {json.dumps({k: c.get(k) for k in ('id', 'name', 'number', 'start_event', 'stop_event', 'chip_type')}, ensure_ascii=False)}")
        _, _, mt_ = appel("GET", f"my-team/{eid}/")
        for c in mt_.get("chips", []) if isinstance(mt_, dict) else []:
            print(f"  CHIP équipe : {json.dumps(c, ensure_ascii=False)[:400]}")
        top = sorted(st.items(), key=lambda kv: -(kv[1].get("total_points") or 0))[:10]
        print("  meilleurs du soir : " + ", ".join(f"{el[q]['web_name']} {v.get('total_points', 0) / 10:.0f}" for q, v in top if q in el))
        print(f"  Doncic : {st.get(257, {}).get('total_points', 0) / 10:.0f} pts, {st.get(257, {}).get('minutes')} min")
        for q in (279, 490, 257, 513):
            print(f"  {el[q]['web_name']} : statut {el[q]['status']} | chance {el[q].get('chance_of_playing_next_round')} | ppg {el[q].get('points_per_game')} forme {el[q].get('form')} | {el[q]['news']}")
        _, _, fx = appel("GET", f"fixtures/?event={ev + 1}")   # matchs du prochain Gameday
        eqs = {t["id"]: t["short_name"] for t in boot["teams"]}
        for f in fx if isinstance(fx, list) else []:
            print(f"  match {eqs.get(f['team_a'])} {f.get('team_a_score')} @ {eqs.get(f['team_h'])} {f.get('team_h_score')} | "
                  f"commencé {f.get('started')} fini {f.get('finished') or f.get('finished_provisional')} | {f.get('kickoff_time')}")
    except Exception as ex:
        print(f"(direct indisponible : {ex!r})")
    code, _, me = appel("GET", "me/")
    print(f"GET me : {code}" + (f" (équipe {me.get('player', {}).get('entry')})" if code == 200 and isinstance(me, dict) else ""))
    for chemin in ("transfers/", f"my-team/{eid}/"):
        code, h, _ = appel("OPTIONS", chemin)
        print(f"OPTIONS {chemin} : {code} | méthodes acceptées : {h.get('Allow') or h.get('allow') or h.get('Access-Control-Allow-Methods') or '?'}")


def matchs_equipe():
    """Adversaire de chaque joueur de l'équipe au prochain Gameday."""
    import datetime as dt
    boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
    el = {e["id"]: e for e in boot["elements"]}
    eqs = {t["id"]: t["short_name"] for t in boot["teams"]}
    maintenant = dt.datetime.now(dt.timezone.utc)
    ev = min((e for e in boot["events"] if dt.datetime.fromisoformat(e["deadline_time"].replace("Z", "+00:00")) > maintenant), key=lambda e: e["id"])
    _, _, fx = appel("GET", f"fixtures/?event={ev['id']}")
    adv = {}
    for f in fx:
        adv[f["team_h"]] = f"vs {eqs[f['team_a']]} (domicile)"
        adv[f["team_a"]] = f"@ {eqs[f['team_h']]} (extérieur)"
    _, mt = equipe_actuelle()
    print(f"{ev['name']} :")
    for p in sorted(mt["picks"], key=lambda p: p["position"]):
        e = el[p["element"]]
        print(f"  {'TIT ' if p['position'] <= 5 else 'banc'} {e['web_name']:<16} {eqs[e['team']]:<4} {adv.get(e['team'], 'ne joue pas')}")


def equipe_actuelle():
    eid = config()["id_equipe"]
    code, _, mt = appel("GET", f"my-team/{eid}/")
    if code != 200:
        sys.exit(f"Lecture de ton équipe impossible ({code}) : rien n'est envoyé.")
    return eid, mt


def payload_picks(picks):
    return {"chip": None, "picks": [{"element": p["element"], "position": p["position"],
                                     "is_captain": p.get("is_captain", False), "is_vice_captain": p.get("is_vice_captain", False)}
                                    for p in sorted(picks, key=lambda p: p["position"])]}


def test_sauvegarde():
    eid, mt = equipe_actuelle()
    avant = payload_picks(mt["picks"])
    code, _, rep = appel("POST", f"my-team/{eid}/", avant)
    print(f"POST my-team (équipe identique) : {code} | réponse : {str(rep)[:300]}")
    _, mt2 = equipe_actuelle()
    print("Équipe inchangée après l'envoi :", payload_picks(mt2["picks"]) == avant)


def titulaires(ids):
    """Met ces 5 joueurs titulaires (dans cet ordre) ; le banc garde son ordre. Capitaine/vice inchangés."""
    eid, mt = equipe_actuelle()
    boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
    el = {e["id"]: e for e in boot["elements"]}
    picks = sorted(mt["picks"], key=lambda p: p["position"])
    par_id = {p["element"]: p for p in picks}
    nom = lambda q: el[q]["web_name"]
    print("Avant : titulaires", ", ".join(nom(p["element"]) for p in picks[:5]), "| banc", ", ".join(nom(p["element"]) for p in picks[5:]))
    postes = [el[q]["element_type"] for q in ids]
    if len(ids) != 5 or len(set(ids)) != 5 or any(q not in par_id for q in ids) or not (2 <= postes.count(1) <= 3):
        sys.exit("❌ ARRÊT : il faut 5 joueurs différents de ton équipe, avec 2 ou 3 BC (rien n'est envoyé).")
    ids = sorted(ids, key=lambda q: el[q]["element_type"])   # le site veut les BC avant les FC parmi les titulaires
    ordre = list(ids) + [p["element"] for p in picks if p["element"] not in ids]
    # le site exige un capitaine et un vice titulaires : sinon le brassard passe aux premiers titulaires (sans activer de chip)
    cap = next((q for q in ids if par_id[q].get("is_captain")), ids[0])
    vice = next((q for q in ids if par_id[q].get("is_vice_captain") and q != cap), next(q for q in ids if q != cap))
    envoi = {"chip": None, "picks": [{"element": q, "position": k + 1, "is_captain": q == cap, "is_vice_captain": q == vice}
                                     for k, q in enumerate(ordre)]}
    code, _, rep = appel("POST", f"my-team/{eid}/", envoi)
    print(f"POST my-team : {code}" + ("" if code in (200, 201, 202) else f" | réponse : {str(rep)[:400]}"))
    _, mt2 = equipe_actuelle()
    apres = [p["element"] for p in sorted(mt2["picks"], key=lambda p: p["position"])]
    print("Après (relu sur le site) : titulaires", ", ".join(nom(q) for q in apres[:5]), "| banc", ", ".join(nom(q) for q in apres[5:]))
    print("✅ Changement confirmé sur le site" if apres == ordre else "❌ Le site n'a pas pris le changement")


def wildcard(code_execution=None, explicite=None):
    boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
    el = {e["id"]: e for e in boot["elements"]}
    eid, mt = equipe_actuelle()
    actuels = [p["element"] for p in mt["picks"]]
    if explicite:
        # « Sortant>Entrant:EQUIPE,…;Titulaire,… » : wildcard choisie à la main (noms du jeu, équipe NBA si homonymes)
        import datetime as dt
        eqs = {t["id"]: t["short_name"] for t in boot["teams"]}
        def trouve(n, parmi=None):
            nom_, _, eq_ = n.strip().partition(":")
            c = [e["id"] for e in boot["elements"] if e["web_name"].lower() == nom_.lower()
                 and (not eq_ or eqs[e["team"]] == eq_.upper()) and (parmi is None or e["id"] in parmi)]
            if len(c) != 1:
                sys.exit(f"❌ ARRÊT : « {n} » introuvable ou ambigu ({len(c)} joueurs) : précise l'équipe, ex. A.Thompson:DET")
            return c[0]
        paires_txt, _, tit_txt = explicite.partition(";")
        paires_ = [(trouve(a_, actuels), trouve(b_)) for a_, b_ in (x.split(">") for x in paires_txt.split(","))]
        cible_ = [q for q in actuels if q not in [o for o, _ in paires_]] + [i for _, i in paires_]
        maint = dt.datetime.now(dt.timezone.utc)
        ev_ = min((e for e in boot["events"] if dt.datetime.fromisoformat(e["deadline_time"].replace("Z", "+00:00")) > maint), key=lambda e: e["id"])
        plan = dict(event=ev_["id"], nom=ev_["name"], equipe=cible_, calcul="à la main",
                    titulaires=[trouve(t, cible_) for t in tit_txt.split(",")] if tit_txt else [], banc=[])
    else:
        plan = json.loads((ICI / "rapport" / "wildcard_plan.json").read_text(encoding="utf-8"))
    vente = {p["element"]: p.get("selling_price", el[p["element"]]["now_cost"]) for p in mt["picks"]}
    banque = (mt.get("transfers") or {}).get("bank", 0)
    cible = plan["equipe"]
    sortants = [q for q in actuels if q not in cible]
    entrants = [q for q in cible if q not in actuels]
    # --- garde-fous
    erreurs = []
    wc = next((c for c in mt.get("chips", []) if c.get("name") == "wildcard"), None)
    if not wc or wc.get("status_for_entry") not in ("available", None):
        erreurs.append(f"wildcard non disponible ({wc and wc.get('status_for_entry')})")
    if len(cible) != 10 or len(set(cible)) != 10:
        erreurs.append("l'équipe cible n'a pas 10 joueurs différents")
    postes = [el[q]["element_type"] for q in cible]
    if postes.count(1) != 5 or postes.count(2) != 5:
        erreurs.append("il faut 5 BC et 5 FC")
    equipes = [el[q]["team"] for q in cible]
    if max(equipes.count(t) for t in equipes) > 2:
        erreurs.append("plus de 2 joueurs d'une même équipe NBA")
    budget = banque + sum(vente[q] for q in sortants) - sum(el[q]["now_cost"] for q in entrants)
    if budget < 0:
        erreurs.append(f"budget dépassé de {-budget / 10:.1f} M$")
    if len(sortants) != len(entrants):
        erreurs.append("autant de ventes que d'achats attendus")
    for q in entrants:
        if el[q]["status"] in ("i", "u", "s", "n"):
            erreurs.append(f"{el[q]['web_name']} est indisponible ({el[q]['news']})")
    transferts = {"chip": "wildcard", "entry": eid, "event": plan["event"],
                  "transfers": [{"element_out": o, "selling_price": vente[o], "element_in": i, "purchase_price": el[i]["now_cost"]}
                                for o, i in zip(sorted(sortants, key=lambda q: el[q]["element_type"]),
                                                sorted(entrants, key=lambda q: el[q]["element_type"]))]}
    nom = lambda q: f"{el[q]['web_name']} ({el[q]['now_cost'] / 10:.1f} M$)"
    print(f"Wildcard pour le Gameday {plan['event']} ({plan.get('nom', '')}), calculée le {plan.get('calcul', '?')}")
    for t in transferts["transfers"]:
        print(f"  vendre {nom(t['element_out'])} (revente {t['selling_price'] / 10:.1f}) → acheter {nom(t['element_in'])}")
    print(f"  banque après : {budget / 10:.1f} M$ | titulaires du soir : {', '.join(el[q]['web_name'] for q in plan['titulaires'])}")
    code_attendu = hashlib.sha1(json.dumps(transferts, sort_keys=True).encode()).hexdigest()[:6]
    if erreurs:
        print("❌ ARRÊT, rien n'est envoyé : " + " ; ".join(erreurs))
        sys.exit(1)
    if code_execution != code_attendu:
        print(f"SIMULATION : rien n'est envoyé. Code d'exécution pour ces transferts exacts : {code_attendu}")
        return
    # En deux temps : 1 transfert avec la wildcard, vérification qu'elle est active (transferts gratuits), puis le reste.
    def wildcard_active():
        _, m = equipe_actuelle()
        c = next((c for c in m.get("chips", []) if c.get("name") == "wildcard"), {})
        t = m.get("transfers") or {}
        print(f"  état du site : wildcard {c.get('status_for_entry')} (en attente : {c.get('is_pending')}) | transferts {t}")
        return bool(c.get("is_pending") or c.get("status_for_entry") in ("active", "played") or t.get("status") == "unlimited")
    # le 1er envoi doit passer seul dans le budget : on commence par la vente qui dégage le plus d'argent
    tri = sorted(transferts["transfers"], key=lambda t: t["purchase_price"] - t["selling_price"])
    transferts = dict(transferts, transfers=tri)
    premier = dict(transferts, transfers=tri[:1])
    code, _, rep = appel("POST", "transfers/", premier)
    print(f"POST 1er transfert + wildcard : {code}" + ("" if code in (200, 201, 202) else f" | réponse : {str(rep)[:400]}"))
    if code not in (200, 201, 202):
        print("❌ Le site a refusé : rien n'est envoyé. Ton équipe est inchangée.")
        sys.exit(1)
    if not wildcard_active():
        print("❌ ARRÊT : la wildcard n'apparaît pas active après le 1er transfert. Rien d'autre n'est envoyé. "
              "Active la wildcard sur le site AVANT la deadline : elle rend gratuits les transferts de la journée.")
        sys.exit(1)
    print("✅ Wildcard active : transferts gratuits")
    reste = dict(transferts, transfers=transferts["transfers"][1:])
    code, _, rep = appel("POST", "transfers/", reste)
    if code not in (200, 201, 202):   # la wildcard est déjà active : renvoi sans le chip
        print(f"  (avec le chip : {code} {str(rep)[:200]}) → renvoi sans le chip")
        code, _, rep = appel("POST", "transfers/", dict(reste, chip=None))
    print(f"POST 5 autres transferts : {code}" + ("" if code in (200, 201, 202) else f" | réponse : {str(rep)[:400]}"))
    wildcard_active()
    if code not in (200, 201, 202):
        print("❌ Les transferts restants ont été refusés : la wildcard est active, ils restent gratuits ; à faire sur le site.")
        sys.exit(1)
    _, mt2 = equipe_actuelle()
    nouveaux = [p["element"] for p in mt2["picks"]]
    print("Équipe sur le site = équipe cible :", sorted(nouveaux) == sorted(cible))
    # titulaires du soir, banc dans l'ordre conseillé
    tit = sorted((q for q in plan["titulaires"] if q in nouveaux), key=lambda q: el[q]["element_type"])
    banc = [q for q in plan.get("banc", []) if q in nouveaux] + [q for q in nouveaux if q not in tit and q not in plan.get("banc", [])]
    # le site garde toujours un capitaine/vice dans l'équipe (le chip capitaine, lui, n'est pas activé : chip = null)
    picks = [{"element": q, "position": k + 1, "is_captain": k == 0, "is_vice_captain": k == 1} for k, q in enumerate(tit + banc)]
    code, _, rep = appel("POST", f"my-team/{eid}/", {"chip": None, "picks": picks})
    print(f"POST titulaires : {code} | réponse : {str(rep)[:300]}")


def capitaine(q):
    """Active le chip capitaine (phcapt) sur le joueur q, qui doit être titulaire ; vérifie ensuite sur le site."""
    eid, mt = equipe_actuelle()
    boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
    el = {e["id"]: e for e in boot["elements"]}
    picks = sorted(mt["picks"], key=lambda p: p["position"])
    ch = next((c for c in mt.get("chips", []) if c.get("name") == "phcapt"), {})
    print(f"Chip capitaine : {ch.get('status_for_entry')} (en attente : {ch.get('is_pending')})")
    if ch.get("status_for_entry") not in ("available", None) or ch.get("is_pending"):
        sys.exit("❌ ARRÊT : chip capitaine non disponible ou déjà activé (rien n'est envoyé).")
    tit = [p["element"] for p in picks[:5]]
    if q not in tit:
        sys.exit(f"❌ ARRÊT : {el[q]['web_name']} n'est pas titulaire (rien n'est envoyé).")
    vice = next(x for x in tit if x != q)
    envoi = {"chip": "phcapt", "picks": [{"element": p["element"], "position": p["position"], "is_captain": p["element"] == q,
                                          "is_vice_captain": p["element"] == vice} for p in picks]}
    code, _, rep = appel("POST", f"my-team/{eid}/", envoi)
    print(f"POST capitaine {el[q]['web_name']} : {code}" + ("" if code in (200, 201, 202) else f" | réponse : {str(rep)[:400]}"))
    _, mt2 = equipe_actuelle()
    ch2 = next((c for c in mt2.get("chips", []) if c.get("name") == "phcapt"), {})
    cap2 = next((p["element"] for p in mt2["picks"] if p.get("is_captain")), None)
    print(f"Après (relu sur le site) : chip {ch2.get('status_for_entry')} (en attente : {ch2.get('is_pending')}) | capitaine "
          f"{el[cap2]['web_name'] if cap2 else '?'}")
    print("✅ Capitaine activé" if (ch2.get("is_pending") or ch2.get("status_for_entry") == "active") and cap2 == q
          else "❌ Le capitaine ne semble pas activé : vérifie dans l'appli")


def completer_cinq(tit, effectif, el):
    """Moins de 5 joueurs qui jouent : complète avec des remplaçants (2 à 3 par poste) pour un cinq valide."""
    tit = list(tit)
    for q in effectif:
        if len(tit) >= 5:
            break
        postes = [el[x]["element_type"] for x in tit]
        if q not in tit and postes.count(el[q]["element_type"]) < 3 and (5 - len(tit) > sum(max(0, 2 - postes.count(t)) for t in (1, 2)) - (1 if postes.count(el[q]["element_type"]) < 2 else 0)):
            tit.append(q)
    return tit


def allstar(code_execution=None):
    """Chip All-Star (« rich ») : transferts de rapport/allstar_plan.json (écrit par allstar.py) avec le chip,
    puis cinq de départ. Simulation sans le bon code. Vérifie que le chip est bien actif et qu'aucun
    transfert n'est compté (sinon arrêt)."""
    plan = json.loads((ICI / "rapport" / "allstar_plan.json").read_text(encoding="utf-8"))
    boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
    el = {e["id"]: e for e in boot["elements"]}
    eid, mt = equipe_actuelle()
    actuels = [p["element"] for p in mt["picks"]]
    vente = {p["element"]: p.get("selling_price", el[p["element"]]["now_cost"]) for p in mt["picks"]}
    ch = next((c for c in mt.get("chips", []) if c.get("name") == "rich"), {})
    paires_ = [(o, i) for o, i in plan["paires"] if o in actuels and i not in actuels]
    cible = [q for q in actuels if q not in [o for o, _ in paires_]] + [i for _, i in paires_]
    erreurs = []
    if ch.get("status_for_entry") != "available":
        erreurs.append(f"All-Star non disponible ({ch.get('status_for_entry')})")
    if any(el[o]["element_type"] != el[i]["element_type"] for o, i in paires_):
        erreurs.append("un transfert change de poste")
    eqs = [el[q]["team"] for q in cible]
    if max(eqs.count(t) for t in eqs) > 2:
        erreurs.append("plus de 2 joueurs d'une même équipe NBA")
    envoi = {"chip": "rich", "entry": eid, "event": plan["event"],
             "transfers": [{"element_out": o, "selling_price": vente[o], "element_in": i, "purchase_price": el[i]["now_cost"]} for o, i in paires_]}
    print(f"All-Star pour {plan['nom']} (~{plan['points']} pts) :")
    for o, i in paires_:
        print(f"  {el[o]['web_name']} → {el[i]['web_name']} ({el[i]['now_cost'] / 10:.1f} M$)")
    print("  cinq :", ", ".join(el[q]["web_name"] for q in plan["titulaires"]))
    code_attendu = hashlib.sha1(json.dumps(envoi, sort_keys=True).encode()).hexdigest()[:6]
    if erreurs:
        print("❌ ARRÊT, rien n'est envoyé : " + " ; ".join(erreurs)); sys.exit(1)
    if code_execution != code_attendu:
        print(f"SIMULATION : rien n'est envoyé. Code d'exécution : {code_attendu}"); return
    made_avant = (mt.get("transfers") or {}).get("made")
    code, _, rep = appel("POST", "transfers/", envoi)
    print(f"POST transferts + All-Star : {code}" + ("" if code in (200, 201, 202) else f" | réponse : {str(rep)[:400]}"))
    if code not in (200, 201, 202):
        sys.exit(1)
    _, mt2 = equipe_actuelle()
    ch2 = next((c for c in mt2.get("chips", []) if c.get("name") == "rich"), {})
    print(f"  état du site : All-Star {ch2.get('status_for_entry')} | transferts {mt2.get('transfers')} (avant : {made_avant} faits)")
    titulaires([q for q in plan["titulaires"] if q in [p["element"] for p in mt2["picks"]]])


def auto_titulaires(fenetre_min=150):
    """Avant chaque deadline (veilleur) : met en place le cinq du dernier calcul. Uniquement les titulaires :
    jamais de transfert ni de chip. Ne touche à rien si le capitaine activé n'est pas dans ce cinq."""
    import datetime as dt
    plan = json.loads((ICI / "rapport" / "dernier_plan.json").read_text(encoding="utf-8"))
    maintenant = dt.datetime.now(dt.timezone.utc)
    deadline = dt.datetime.fromisoformat(plan["deadline"].replace("Z", "+00:00"))
    calcul = dt.datetime.fromisoformat(plan["calcul"])
    reste = (deadline - maintenant).total_seconds() / 60
    if not (0 < reste <= fenetre_min) or (maintenant - calcul).total_seconds() > 3 * 3600 or not plan.get("titulaires"):
        return
    eid, mt = equipe_actuelle()
    boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
    el = {e["id"]: e for e in boot["elements"]}
    picks = sorted(mt["picks"], key=lambda p: p["position"])
    effectif = [p["element"] for p in picks]
    cible = completer_cinq([q for q in plan["titulaires"] if q in effectif], effectif, el)
    actuels = effectif[:5]
    heure = maintenant.astimezone(dt.timezone(dt.timedelta(hours=1))).strftime("%d/%m %H:%M")
    if len(cible) != 5 or set(cible) == set(actuels):
        print(f"{heure} {plan.get('prochaine_nom')} : cinq déjà en place" if len(cible) == 5 else f"{heure} : cinq incomplet, rien fait")
        return
    if any(c.get("name") in ("rich", "wildcard") and (c.get("is_pending") or c.get("status_for_entry") == "active")
           for c in mt.get("chips", [])):
        print(f"{heure} : All-Star ou wildcard actif ce soir, cinq laissé tel quel")
        return
    ch = next((c for c in mt.get("chips", []) if c.get("name") == "phcapt"), {})
    cap = next((p["element"] for p in picks if p.get("is_captain")), None)
    if (ch.get("is_pending") or ch.get("status_for_entry") == "active") and cap not in cible:
        print(f"{heure} : capitaine activé hors du cinq conseillé, rien changé (à régler à la main)")
        return
    print(f"{heure} {plan.get('prochaine_nom')} : nouveau cinq", ", ".join(el[q]["web_name"] for q in cible))
    titulaires(cible)


def transferts_plan(code_execution=None, paires_explicites=None):
    """Transferts gratuits conseillés avant la prochaine deadline (rapport/dernier_plan.json), sans chip.
    Jamais de transfert payant : arrêt si les transferts gratuits restants ne suffisent pas."""
    plan = json.loads((ICI / "rapport" / "dernier_plan.json").read_text(encoding="utf-8"))
    boot = json.loads(urllib.request.urlopen(urllib.request.Request(API + "bootstrap-static/", headers=entetes()), timeout=60).read())
    el = {e["id"]: e for e in boot["elements"]}
    eid, mt = equipe_actuelle()
    actuels = [p["element"] for p in mt["picks"]]
    vente = {p["element"]: p.get("selling_price", el[p["element"]]["now_cost"]) for p in mt["picks"]}
    t = mt.get("transfers") or {}
    paires_ = [(o, i) for ev, o, i in plan.get("transferts", []) if ev == plan["prochaine"] and o in actuels and i not in actuels]
    if paires_explicites:   # « A.Mitchell>J.Shead,… » : transferts choisis par toi (noms du jeu)
        par_nom = {e["web_name"].lower(): e["id"] for e in boot["elements"]}
        paires_ = [(par_nom[a.strip().lower()], par_nom[b.strip().lower()]) for a, b in (x.split(">") for x in paires_explicites.split(","))]
        plan["titulaires"] = []
    nom = lambda q: f"{el[q]['web_name']} ({el[q]['now_cost'] / 10:.1f} M$)"
    print(f"Transferts conseillés avant {plan.get('prochaine_nom')} (calcul du {plan.get('calcul', '?')}) :")
    for o, i in paires_:
        print(f"  vendre {nom(o)} (revente {vente[o] / 10:.1f}) → acheter {nom(i)}")
    erreurs = []
    if not paires_:
        erreurs.append("aucun transfert à faire")
    gratuits = t.get("limit", 0) - t.get("made", 0) if t.get("status") == "cost" else (99 if t.get("status") == "unlimited" else 0)
    print(f"  transferts gratuits restants : {gratuits} | état du site : {t}")
    if len(paires_) > gratuits:
        erreurs.append(f"{len(paires_)} transferts pour {gratuits} gratuit(s) : un transfert serait payant (-100)")
    if any(el[o]["element_type"] != el[i]["element_type"] for o, i in paires_):
        erreurs.append("un transfert change de poste")
    cible = [q for q in actuels if q not in [o for o, _ in paires_]] + [i for _, i in paires_]
    equipes = [el[q]["team"] for q in cible]
    if max(equipes.count(x) for x in equipes) > 2:
        erreurs.append("plus de 2 joueurs d'une même équipe NBA")
    budget = t.get("bank", 0) + sum(vente[o] for o, _ in paires_) - sum(el[i]["now_cost"] for _, i in paires_)
    print(f"  banque après : {budget / 10:.1f} M$")
    if budget < 0:
        erreurs.append(f"budget dépassé de {-budget / 10:.1f} M$")
    for _, i in paires_:
        if el[i]["status"] in ("i", "u", "s", "n"):
            erreurs.append(f"{el[i]['web_name']} est indisponible ({el[i]['news']})")
    envoi = {"chip": None, "entry": eid, "event": plan["prochaine"],
             "transfers": [{"element_out": o, "selling_price": vente[o], "element_in": i, "purchase_price": el[i]["now_cost"]} for o, i in paires_]}
    code_attendu = hashlib.sha1(json.dumps(envoi, sort_keys=True).encode()).hexdigest()[:6]
    if erreurs:
        print("❌ ARRÊT, rien n'est envoyé : " + " ; ".join(erreurs))
        sys.exit(1)
    if code_execution != code_attendu:
        print(f"SIMULATION : rien n'est envoyé. Code d'exécution pour ces transferts exacts : {code_attendu}")
        return
    code, _, rep = appel("POST", "transfers/", envoi)
    print(f"POST transferts : {code}" + ("" if code in (200, 201, 202) else f" | réponse : {str(rep)[:400]}"))
    if code not in (200, 201, 202):
        sys.exit(1)
    _, mt2 = equipe_actuelle()
    print(f"  état du site après : {mt2.get('transfers')}")
    nouveaux = [p["element"] for p in mt2["picks"]]
    print("Équipe sur le site = équipe conseillée :", sorted(nouveaux) == sorted(cible))
    if not plan.get("titulaires"):
        return   # transferts choisis par toi : titulaires à régler à part (mode titulaires)
    tit = completer_cinq([q for q in plan.get("titulaires", []) if q in nouveaux], nouveaux, el)
    if len(tit) == 5:
        titulaires(tit)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "sonde"
    if mode == "sonde":
        sonde()
    elif mode == "test_sauvegarde":
        test_sauvegarde()
    elif mode == "titulaires":
        titulaires([int(x) for x in sys.argv[2].split(",")])
    elif mode == "matchs":
        matchs_equipe()
    elif mode == "allstar":
        allstar(sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else None)
    elif mode == "auto_titulaires":
        auto_titulaires(int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else 150)
    elif mode == "capitaine":
        capitaine(int(sys.argv[2]))
    elif mode == "transferts":
        arg = sys.argv[2] if len(sys.argv) > 2 else ""
        explicites, _, code_ = arg.rpartition("#") if ">" in arg else ("", "", arg)
        explicites = explicites or (arg if ">" in arg and "#" not in arg else "")
        transferts_plan(code_ or None if ">" not in code_ else None, explicites or None)
    elif mode == "wildcard":
        arg = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == "--executer" else ""
        if ">" in arg:   # transferts choisis à la main, puis « #code »
            explicite, _, code_ = arg.rpartition("#") if "#" in arg else (arg, "", "")
            wildcard(code_ or None, explicite)
        else:
            wildcard(arg or None)
    else:
        sys.exit(f"mode inconnu : {mode}")
