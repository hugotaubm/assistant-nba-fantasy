"""Changement de rôle : les minutes récentes prédisent-elles mieux les points que la moyenne de la saison ?
Pour chaque match (au moins 6 matchs avant), projection = projection actuelle (prior + saison + forme) ×
(minutes des n derniers matchs / minutes de la saison) ^ alpha, bornée. On compare l'erreur moyenne.

    python3 analyse_role.py
"""
import json, statistics as st, urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
API = "https://nbafantasy.nba.com/api/"
UA = {"User-Agent": "Mozilla/5.0 (assistant-nba-fantasy perso)"}
get = lambda c: json.load(urllib.request.urlopen(urllib.request.Request(API + c, headers=UA), timeout=30))


def main():
    boot = get("bootstrap-static/")
    el = {e["id"]: e for e in boot["elements"]}
    priors = json.loads((ICI / "priors.json").read_text(encoding="utf-8"))["joueurs"]
    cfg = json.loads((ICI / "config.json").read_text(encoding="utf-8"))
    K, W = cfg.get("poids_points_avant_saison", 3), cfg.get("poids_forme", 0.35)
    matchs = {}
    for e in [e for e in boot["events"] if e.get("finished") or e.get("data_checked")]:
        for x in get(f"event/{e['id']}/live/")["elements"]:
            s = x["stats"]
            if s.get("minutes", 0) > 0:
                matchs.setdefault(x["id"], []).append((s.get("total_points", 0) / 10, s["minutes"]))
    prior = lambda pid: priors.get(str(pid), {}).get("fppg", 2.59 * el[pid]["now_cost"] / 10 + 1.4)

    def base(pid, avant):
        g = len(avant)
        ppg = sum(p for p, _ in avant) / g
        b = g / (g + K) * ppg + K / (g + K) * prior(pid)
        if g >= 5:
            b = (1 - W) * b + W * sum(p for p, _ in avant[-5:]) / 5
        return b

    res = {}
    for n in (2, 3, 5):
        for alpha in (0, 0.4, 0.7, 1.0):
            for seuil in (0.0, 0.15):
                err, err_ch, nb_ch = [], [], 0
                for pid, lst in matchs.items():
                    if pid not in el:
                        continue
                    for i in range(6, len(lst)):
                        avant = lst[:i]
                        b = base(pid, avant)
                        if b < 15:
                            continue
                        m_s = sum(m for _, m in avant) / len(avant)
                        m_r = sum(m for _, m in avant[-n:]) / n
                        r = m_r / m_s if m_s else 1
                        f = 1.0 if abs(r - 1) < seuil else max(0.6, min(1.4, r ** alpha))
                        e_ = abs(lst[i][0] - b * f)
                        err.append(e_)
                        if abs(r - 1) >= 0.15:
                            err_ch.append(e_); nb_ch += 1
                res[(n, alpha, seuil)] = (st.mean(err), st.mean(err_ch) if err_ch else 0, nb_ch, len(err))
    print(f"{len(matchs)} joueurs, réglage forme actuel K={K}, forme {W}")
    for (n, alpha, seuil), (e, ech, nch, ntot) in sorted(res.items(), key=lambda kv: kv[1][0])[:12]:
        print(f"  minutes sur {n} matchs, alpha {alpha}, seuil {seuil:.2f} : erreur {e:.3f} sur {ntot} matchs | "
              f"matchs avec rôle changé (±15 %) : erreur {ech:.2f} ({nch})")
    ref = res[(3, 0, 0.0)]
    print(f"  référence sans correction : erreur {ref[0]:.3f} | rôle changé : {ref[1]:.2f}")


if __name__ == "__main__":
    main()
