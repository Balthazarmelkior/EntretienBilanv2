import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Tuple


SECTOR_LABELS = {
    "47.19B": "Commerce de détail non spécialisé",
    "45.11Z": "Commerce de voitures neuves et d'occasion",
    "46.71Z": "Commerce de gros de combustibles",
    "47.71Z": "Commerce de détail de vêtements",
    "47.81Z": "Commerce de détail alimentaire sur éventaires et marchés",
    "52.24Z": "Manutention et entreposage non frigorifique",
}

METRIC_MAPPING = {
    "marge_brute_pct": "marge_brute_commerciale_pct",
    "marge_nette_pct": "marge_nette_pct",
    "taux_valeur_ajoutee_pct": "taux_valeur_ajoutee_pct",
    "ratio_endettement_pct": "ratio_endettement_pct",
    "rotation_stocks_jours": "rotation_stocks_jours",
    "delai_clients_jours": "delai_paiement_clients_jours",
    "delai_fournisseurs_jours": "delai_paiement_fournisseurs_jours",
    "bfr_jours_ca": "bfr_jours_ca",
    "ratio_frais_personnel_ca_pct": "ratio_frais_personnel_ca_pct",
    "caf_pct_ca": "capacite_autofinancement_pct_ca",
}

INDICATORS_WHERE_HIGH_IS_GOOD = {
    "marge_brute_pct",
    "marge_nette_pct",
    "taux_valeur_ajoutee_pct",
    "caf_pct_ca",
    "ca_median",
}

INDICATORS_WHERE_LOW_IS_GOOD = {
    "ratio_endettement_pct",
    "rotation_stocks_jours",
    "delai_clients_jours",
    "delai_fournisseurs_jours",
    "bfr_jours_ca",
    "ratio_frais_personnel_ca_pct",
}


def round_float(value: float, decimals: int = 2) -> float:
    return round(value, decimals) if isinstance(value, (int, float)) else value


def determine_position_and_percentile(
    client_value: float,
    q1: float,
    median: float,
    q3: float,
    higher_is_better: bool = True,
) -> Tuple[str, str]:
    if higher_is_better:
        if client_value >= q3:
            return "above_median", "Q4"
        elif client_value >= median:
            return "above_median", "Q3"
        elif client_value >= q1:
            return "at_median", "Q2"
        else:
            return "below_median", "Q1"
    else:
        if client_value <= q1:
            return "above_median", "Q4"
        elif client_value <= median:
            return "above_median", "Q3"
        elif client_value <= q3:
            return "at_median", "Q2"
        else:
            return "below_median", "Q1"


def calculate_score(
    client_value: float,
    q1: float,
    median: float,
    q3: float,
    higher_is_better: bool = True,
) -> int:
    if higher_is_better:
        if client_value >= q3:
            return 9
        elif client_value >= median:
            return 6
        elif client_value >= q1:
            return 3
        else:
            return 1
    else:
        if client_value <= q1:
            return 9
        elif client_value <= median:
            return 6
        elif client_value <= q3:
            return 3
        else:
            return 1


def get_alert_severity(
    client_value: float,
    q1: float,
    median: float,
    q3: float,
    higher_is_better: bool = True,
) -> str:
    if higher_is_better:
        if client_value < q1:
            return "high"
        elif client_value < median:
            return "medium"
        else:
            return "low"
    else:
        if client_value > q3:
            return "high"
        elif client_value > median:
            return "medium"
        else:
            return "low"


def build_comparative_report(fec_json_path: str, benchmark_json_path: str, output_path: str) -> str:
    fec_data = json.loads(Path(fec_json_path).read_text(encoding="utf-8"))
    benchmark_data = json.loads(Path(benchmark_json_path).read_text(encoding="utf-8"))

    sector_code = benchmark_data.get("sector_code", "Unknown")
    sector_label = SECTOR_LABELS.get(sector_code, "Secteur non identifié")
    exercice = fec_data.get("exercice", "2025")

    agregats = fec_data.get("agregats", {})
    ratios = fec_data.get("ratios", {})
    metrics = benchmark_data.get("metrics", {})

    kpis = []
    scores = {"rentabilite": 0, "solvabilite": 0, "liquidite": 0, "activite": 0}
    score_counts = {"rentabilite": 0, "solvabilite": 0, "liquidite": 0, "activite": 0}

    ca = agregats.get("chiffre_affaires", 0)
    marge_brute_pct = ratios.get("marge_brute_pct", 0)
    marge_nette_pct = ratios.get("marge_nette_pct", 0)
    taux_va_pct = ratios.get("taux_valeur_ajoutee_pct", 0)
    ebe = agregats.get("ebe", 0)
    endettement_pct = ratios.get("ratio_endettement_pct", 0)
    rotation_stocks = ratios.get("rotation_stocks_jours", 0)
    delai_clients = ratios.get("delai_clients_jours", 0)
    delai_fournisseurs = ratios.get("delai_fournisseurs_jours", 0)
    bfr_jours = ratios.get("bfr_jours_ca", 0)
    frais_personnel_pct = ratios.get("ratio_frais_personnel_ca_pct", 0)
    caf_pct = ratios.get("caf_pct_ca", 0)
    tresorerie = ratios.get("tresorerie_nette", 0)
    fonds_roulement = ratios.get("fonds_roulement", 0)

    alerts = []
    forces = []
    faiblesses = []

    kpi_definitions = [
        {
            "name": "Chiffre d'affaires",
            "value": round_float(ca),
            "unit": "EUR",
            "metric_key": "ca_moyen_tpe",
            "higher_is_better": True,
            "category": "activite",
            "fec_value": ca,
        },
        {
            "name": "Marge brute",
            "value": round_float(marge_brute_pct),
            "unit": "%",
            "metric_key": "marge_brute_commerciale_pct",
            "higher_is_better": True,
            "category": "rentabilite",
            "fec_value": marge_brute_pct,
        },
        {
            "name": "Marge nette",
            "value": round_float(marge_nette_pct),
            "unit": "%",
            "metric_key": "marge_nette_pct",
            "higher_is_better": True,
            "category": "rentabilite",
            "fec_value": marge_nette_pct,
        },
        {
            "name": "Taux de valeur ajoutée",
            "value": round_float(taux_va_pct),
            "unit": "%",
            "metric_key": "taux_valeur_ajoutee_pct",
            "higher_is_better": True,
            "category": "rentabilite",
            "fec_value": taux_va_pct,
        },
        {
            "name": "EBIT",
            "value": round_float(ebe),
            "unit": "EUR",
            "metric_key": None,
            "higher_is_better": True,
            "category": "rentabilite",
            "fec_value": ebe,
        },
        {
            "name": "Ratio endettement",
            "value": round_float(endettement_pct),
            "unit": "%",
            "metric_key": "ratio_endettement_pct",
            "higher_is_better": False,
            "category": "solvabilite",
            "fec_value": endettement_pct,
        },
        {
            "name": "Rotation des stocks",
            "value": round_float(rotation_stocks),
            "unit": "jours",
            "metric_key": "rotation_stocks_jours",
            "higher_is_better": False,
            "category": "activite",
            "fec_value": rotation_stocks,
        },
        {
            "name": "Délai clients",
            "value": round_float(delai_clients),
            "unit": "jours",
            "metric_key": "delai_paiement_clients_jours",
            "higher_is_better": False,
            "category": "liquidite",
            "fec_value": delai_clients,
        },
        {
            "name": "Délai fournisseurs",
            "value": round_float(delai_fournisseurs),
            "unit": "jours",
            "metric_key": "delai_paiement_fournisseurs_jours",
            "higher_is_better": False,
            "category": "liquidite",
            "fec_value": delai_fournisseurs,
        },
        {
            "name": "BFR en jours de CA",
            "value": round_float(bfr_jours),
            "unit": "jours",
            "metric_key": "bfr_jours_ca",
            "higher_is_better": False,
            "category": "liquidite",
            "fec_value": bfr_jours,
        },
        {
            "name": "Frais personnel / CA",
            "value": round_float(frais_personnel_pct),
            "unit": "%",
            "metric_key": "ratio_frais_personnel_ca_pct",
            "higher_is_better": False,
            "category": "rentabilite",
            "fec_value": frais_personnel_pct,
        },
        {
            "name": "CAF / CA",
            "value": round_float(caf_pct),
            "unit": "%",
            "metric_key": "capacite_autofinancement_pct_ca",
            "higher_is_better": True,
            "category": "solvabilite",
            "fec_value": caf_pct,
        },
        {
            "name": "Trésorerie nette",
            "value": round_float(tresorerie),
            "unit": "EUR",
            "metric_key": None,
            "higher_is_better": True,
            "category": "liquidite",
            "fec_value": tresorerie,
        },
        {
            "name": "Fonds de roulement",
            "value": round_float(fonds_roulement),
            "unit": "EUR",
            "metric_key": None,
            "higher_is_better": True,
            "category": "liquidite",
            "fec_value": fonds_roulement,
        },
    ]

    for kpi_def in kpi_definitions:
        metric_key = kpi_def["metric_key"]
        fec_value = kpi_def["fec_value"]
        higher_is_better = kpi_def["higher_is_better"]
        category = kpi_def["category"]

        if metric_key and metric_key in metrics:
            benchmark_metric = metrics[metric_key]
            q1 = benchmark_metric.get("q1", 0)
            median = benchmark_metric.get("median", 0)
            q3 = benchmark_metric.get("q3", 0)

            position, percentile = determine_position_and_percentile(
                fec_value, q1, median, q3, higher_is_better
            )
            score = calculate_score(fec_value, q1, median, q3, higher_is_better)

            kpi_record = {
                "name": kpi_def["name"],
                "value": kpi_def["value"],
                "unit": kpi_def["unit"],
                "sector_median": round_float(median),
                "sector_q1": round_float(q1),
                "sector_q3": round_float(q3),
                "position": position,
                "percentile_estimate": percentile,
                "score": score,
                "comment": _get_kpi_comment(kpi_def["name"], fec_value, median, higher_is_better),
            }
            kpis.append(kpi_record)

            scores[category] += score
            score_counts[category] += 1

            severity = get_alert_severity(fec_value, q1, median, q3, higher_is_better)
            if severity == "high" or (kpi_def["name"] == "Marge nette" and fec_value < 1):
                alerts.append({
                    "severity": "high" if severity == "high" else "high",
                    "titre": f"{kpi_def['name']} alarmant",
                    "detail": f"{kpi_def['name']}: {fec_value}{kpi_def['unit']} (secteur: {median}{kpi_def['unit']})",
                    "kpi_associe": kpi_def["name"],
                    "questions_exploratoires": _get_exploratory_questions(kpi_def["name"]),
                })
            elif severity == "medium":
                alerts.append({
                    "severity": "medium",
                    "titre": f"{kpi_def['name']} en retrait",
                    "detail": f"{kpi_def['name']}: {fec_value}{kpi_def['unit']} (secteur: {median}{kpi_def['unit']})",
                    "kpi_associe": kpi_def["name"],
                    "questions_exploratoires": _get_exploratory_questions(kpi_def["name"]),
                })

            if position == "above_median" and higher_is_better:
                forces.append({
                    "titre": f"Force: {kpi_def['name']}",
                    "detail": f"{kpi_def['name']} de {fec_value}{kpi_def['unit']} dépasse la médiane du secteur ({median}{kpi_def['unit']})",
                    "kpi_associe": kpi_def["name"],
                })
            elif position == "below_median" and not higher_is_better:
                forces.append({
                    "titre": f"Force: {kpi_def['name']}",
                    "detail": f"{kpi_def['name']} de {fec_value}{kpi_def['unit']} est meilleur que la médiane ({median}{kpi_def['unit']})",
                    "kpi_associe": kpi_def["name"],
                })
            elif position == "below_median" and higher_is_better:
                faiblesses.append({
                    "titre": f"Faiblesse: {kpi_def['name']}",
                    "detail": f"{kpi_def['name']} de {fec_value}{kpi_def['unit']} est en retrait par rapport à la médiane ({median}{kpi_def['unit']})",
                    "kpi_associe": kpi_def["name"],
                })
            elif position == "above_median" and not higher_is_better:
                faiblesses.append({
                    "titre": f"Faiblesse: {kpi_def['name']}",
                    "detail": f"{kpi_def['name']} de {fec_value}{kpi_def['unit']} dépasse la médiane du secteur ({median}{kpi_def['unit']})",
                    "kpi_associe": kpi_def["name"],
                })
        else:
            kpi_record = {
                "name": kpi_def["name"],
                "value": kpi_def["value"],
                "unit": kpi_def["unit"],
                "sector_median": None,
                "position": "no_benchmark",
                "percentile_estimate": "N/A",
                "comment": "Pas de benchmark disponible",
            }
            kpis.append(kpi_record)

    if tresorerie < 0:
        alerts.append({
            "severity": "high",
            "titre": "Trésorerie négative",
            "detail": f"Trésorerie nette: {tresorerie} EUR - Situation de trésorerie critique",
            "kpi_associe": "Trésorerie nette",
            "questions_exploratoires": [
                "Quels sont les éléments d'actif qui peuvent être liquidés?",
                "Existe-t-il une ligne de crédit disponible?",
                "Quel est le calendrier de flux de trésorerie prévisionnel?",
            ],
        })

    for category in score_counts:
        if score_counts[category] > 0:
            scores[category] = round(scores[category] / score_counts[category])

    global_score = round(sum(scores.values()) / len(scores)) if scores else 0

    scoring = {
        "rentabilite": {"score": scores.get("rentabilite", 0), "label": _score_to_label(scores.get("rentabilite", 0))},
        "solvabilite": {"score": scores.get("solvabilite", 0), "label": _score_to_label(scores.get("solvabilite", 0))},
        "liquidite": {"score": scores.get("liquidite", 0), "label": _score_to_label(scores.get("liquidite", 0))},
        "activite": {"score": scores.get("activite", 0), "label": _score_to_label(scores.get("activite", 0))},
        "global": {"score": global_score, "label": _score_to_label(global_score)},
    }

    recommendations = _build_recommendations(scoring, alerts, forces, faiblesses)
    trends_impact = _build_trends_impact(benchmark_data)

    report = {
        "meta": {
            "generated_at": datetime.now().isoformat(),
            "exercice": exercice,
            "sector_code": sector_code,
            "sector_label": sector_label,
        },
        "kpis": kpis,
        "scoring": scoring,
        "forces": forces,
        "faiblesses": faiblesses,
        "alerts": alerts,
        "recommendations": recommendations,
        "trends_impact": trends_impact,
    }

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(out_path)


def _get_kpi_comment(name: str, value: float, median: float, higher_is_better: bool) -> str:
    if higher_is_better:
        if value >= median * 1.2:
            return f"Performance excellente, {value:.1f} au-dessus de la médiane du secteur"
        elif value >= median:
            return f"En ligne avec le secteur"
        else:
            return f"En retrait par rapport à la médiane du secteur"
    else:
        if value <= median * 0.8:
            return f"Performance excellente, {value:.1f} en dessous de la médiane"
        elif value <= median:
            return f"En ligne avec le secteur"
        else:
            return f"Au-dessus de la médiane du secteur"


def _get_exploratory_questions(kpi_name: str) -> List[str]:
    questions_map = {
        "Marge brute": [
            "Quel est le mix produit/service vendu?",
            "Avez-vous des clients/fournisseurs stratégiques imposant les prix?",
            "Quels sont les coûts directs les plus importants?",
        ],
        "Marge nette": [
            "Quels sont les postes de charges les plus importants?",
            "La structure de coûts fixes est-elle optimale?",
            "Y a-t-il des charges exceptionnelles impactant le résultat?",
        ],
        "Ratio endettement": [
            "Quel est le coût moyen de la dette?",
            "Quels investissements sont financés par la dette?",
            "Existe-t-il une marge de capacité d'emprunt?",
        ],
        "Rotation des stocks": [
            "Comment est gérée la rotation des stocks?",
            "Y a-t-il des stocks obsolètes ou surstock?",
            "Quelle est la politique de réapprovisionnement?",
        ],
        "Délai clients": [
            "Quelle est la politique de crédit clients?",
            "Comment est suivi le recouvrement des créances?",
            "Y a-t-il des clients en retard de paiement?",
        ],
        "Délai fournisseurs": [
            "Quels sont les termes de paiement négociés?",
            "Existe-t-il des opportunités d'optimisation?",
            "Comment les paiements sont-ils priorisés?",
        ],
        "BFR en jours de CA": [
            "Quel est le cycle d'exploitation?",
            "Comment optimiser l'équilibre actif/passif?",
            "Y a-t-il des améliorations de flux possibles?",
        ],
    }
    return questions_map.get(kpi_name, [
        "Comment améliorer ce ratio?",
        "Quels sont les benchmarks des compétiteurs?",
        "Existe-t-il un levier d'amélioration rapide?",
    ])


def _score_to_label(score: int) -> str:
    if score >= 8:
        return "Excellent"
    elif score >= 6:
        return "Bon"
    elif score >= 4:
        return "Moyen"
    else:
        return "Faible"


def _build_recommendations(
    scoring: Dict[str, Any],
    alerts: List[Dict[str, Any]],
    forces: List[Dict[str, Any]],
    faiblesses: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    recommendations = []
    priority = 1

    if scoring.get("rentabilite", {}).get("score", 0) < 5:
        recommendations.append({
            "priorite": priority,
            "titre": "Améliorer la rentabilité",
            "detail": "Analyser les marges et réduire les coûts de structure",
            "impact_attendu": "+2-3 points de marge nette",
            "horizon": "moyen_terme",
        })
        priority += 1

    if scoring.get("liquidite", {}).get("score", 0) < 5:
        recommendations.append({
            "priorite": priority,
            "titre": "Renforcer la liquidité",
            "detail": "Optimiser le BFR et les délais de paiement",
            "impact_attendu": "-10 jours de BFR",
            "horizon": "court_terme",
        })
        priority += 1

    if scoring.get("solvabilite", {}).get("score", 0) < 5:
        recommendations.append({
            "priorite": priority,
            "titre": "Réduire l'endettement",
            "detail": "Générer de la CAF et réduire progressivement le ratio d'endettement",
            "impact_attendu": "-5-10% du ratio d'endettement",
            "horizon": "long_terme",
        })
        priority += 1

    if len(alerts) > 0:
        high_alerts = [a for a in alerts if a.get("severity") == "high"]
        if len(high_alerts) > 0:
            recommendations.insert(0, {
                "priorite": 1,
                "titre": f"Traiter {len(high_alerts)} alerte(s) critique(s)",
                "detail": "Mettre en place un plan d'action immédiat",
                "impact_attendu": "Stabilisation de la situation",
                "horizon": "court_terme",
            })

    return recommendations


def _build_trends_impact(benchmark_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    trends_impact = []
    trends = benchmark_data.get("trends_2025_2026", [])

    for trend in trends[:5]:
        trends_impact.append({
            "trend": trend.get("description", "Tendance inconnue"),
            "impact_client": _get_trend_impact(trend.get("category", "")),
            "action_suggeree": _get_trend_action(trend.get("category", "")),
        })

    return trends_impact if trends_impact else [
        {
            "trend": "Inflation maîtrisée",
            "impact_client": "Stabilité des coûts attendue",
            "action_suggeree": "Maintenir les prix compétitifs",
        }
    ]


def _get_trend_impact(category: str) -> str:
    impact_map = {
        "consommation": "Demande clients variable",
        "emploi": "Coûts de personnel en hausse",
        "regulation": "Conformité accrue requise",
        "concurrence": "Pression sur les marges",
        "technologie": "Opportunités de digitalisation",
    }
    return impact_map.get(category, "Impact à évaluer")


def _get_trend_action(category: str) -> str:
    action_map = {
        "consommation": "Diversifier l'offre et les canaux de vente",
        "emploi": "Optimiser la productivité et l'automatisation",
        "regulation": "Mettre en place une veille réglementaire",
        "concurrence": "Différencier par la qualité ou les services",
        "technologie": "Investir dans les outils numériques",
    }
    return action_map.get(category, "Évaluer les opportunités")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 4:
        print("Usage: python comparative_analyzer.py <fec_json_path> <benchmark_json_path> <output_path>")
        sys.exit(1)

    fec_path = sys.argv[1]
    benchmark_path = sys.argv[2]
    output_file = sys.argv[3]

    result = build_comparative_report(fec_path, benchmark_path, output_file)
    print(f"Rapport généré: {result}")
