import json
from pathlib import Path
from datetime import datetime
from collections import defaultdict

import pandas as pd


def parse_fec_to_json(fec_path: str, output_path: str) -> str:
    """
    Parse un FEC ANONYMISE au format A47A-1 LPF et produit un JSON structuré
    avec balances, bilan, compte de résultat, agrégats et ratios.
    """
    fec_file = Path(fec_path)
    if not fec_file.exists():
        raise FileNotFoundError(f"FEC anonymisé introuvable : {fec_file}")

    df = pd.read_csv(
        fec_file,
        sep="\t",
        dtype={
            "JournalCode": str,
            "EcritureNum": str,
            "EcritureDate": str,
            "CompteNum": str,
            "CompAuxNum": str,
            "PieceRef": str,
            "PieceDate": str,
            "EcritureLet": str,
            "DateLet": str,
            "ValidDate": str,
            "Idevise": str,
        },
    )

    df["Debit"] = pd.to_numeric(df["Debit"], errors="coerce").fillna(0.0)
    df["Credit"] = pd.to_numeric(df["Credit"], errors="coerce").fillna(0.0)
    df["Montantdevise"] = pd.to_numeric(df["Montantdevise"], errors="coerce").fillna(0.0)
    df["EcritureDate"] = pd.to_datetime(df["EcritureDate"], format="%Y%m%d")

    date_min = df["EcritureDate"].min()
    date_max = df["EcritureDate"].max()
    exercice = str(date_min.year)

    comptes_dict = defaultdict(lambda: {"lib": "", "debit": 0.0, "credit": 0.0})
    for _, row in df.iterrows():
        compte = row["CompteNum"]
        comptes_dict[compte]["lib"] = row["CompteLib"]
        comptes_dict[compte]["debit"] += row["Debit"]
        comptes_dict[compte]["credit"] += row["Credit"]

    comptes_list = []
    for compte_num in sorted(comptes_dict.keys()):
        info = comptes_dict[compte_num]
        solde = info["debit"] - info["credit"]
        comptes_list.append({
            "compte_num": compte_num,
            "compte_lib": info["lib"],
            "solde_debit": round(info["debit"], 2),
            "solde_credit": round(info["credit"], 2),
            "solde": round(solde, 2),
        })

    def get_compte_solde(compte_prefix):
        """Somme des soldes pour les comptes commençant par prefix"""
        return sum(
            info["debit"] - info["credit"]
            for compte, info in comptes_dict.items()
            if compte.startswith(compte_prefix)
        )

    def get_compte_debit(compte_prefix):
        """Somme débits pour les comptes commençant par prefix"""
        return sum(
            info["debit"]
            for compte, info in comptes_dict.items()
            if compte.startswith(compte_prefix)
        )

    def get_compte_credit(compte_prefix):
        """Somme crédits pour les comptes commençant par prefix"""
        return sum(
            info["credit"]
            for compte, info in comptes_dict.items()
            if compte.startswith(compte_prefix)
        )

    immob_brutes = get_compte_debit("2") - get_compte_credit("28")
    amortissements = get_compte_credit("28")
    immob_nettes = immob_brutes - amortissements
    stocks = get_compte_solde("3")
    creances_clients = max(0, get_compte_solde("41"))
    autres_creances = max(0, get_compte_solde("44"))
    tresorerie_active = get_compte_solde("51") + get_compte_solde("53")
    total_actif = immob_nettes + stocks + creances_clients + autres_creances + tresorerie_active

    capital = get_compte_solde("101")
    reserves = get_compte_solde("106")
    report_a_nouveau = get_compte_solde("11")
    emprunts = get_compte_solde("16")
    fournisseurs = max(0, get_compte_credit("40") - get_compte_debit("40"))
    dettes_fiscales_sociales = (
        max(0, get_compte_credit("42") - get_compte_debit("42")) +
        max(0, get_compte_credit("43") - get_compte_debit("43")) +
        max(0, get_compte_credit("44") - get_compte_debit("44"))
    )

    ventes_marchandises = get_compte_credit("707")
    total_produits = get_compte_credit("70")

    achats_marchandises = get_compte_debit("607")
    variation_stocks = get_compte_debit("603")
    services_exterieurs = get_compte_debit("61") + get_compte_debit("62")
    impots_taxes = get_compte_debit("63")
    charges_personnel = get_compte_debit("64")
    charges_financieres = get_compte_debit("66")
    dotations_amortissements = get_compte_debit("68")
    impot_benefices = get_compte_debit("695")
    total_charges = (
        achats_marchandises +
        variation_stocks +
        services_exterieurs +
        impots_taxes +
        charges_personnel +
        charges_financieres +
        dotations_amortissements +
        impot_benefices
    )

    resultat_exercice = total_produits - total_charges
    total_capitaux_propres = capital + reserves + report_a_nouveau + resultat_exercice
    total_dettes = emprunts + fournisseurs + dettes_fiscales_sociales
    total_passif = total_capitaux_propres + total_dettes

    marge_brute_commerciale = ventes_marchandises - achats_marchandises + variation_stocks
    valeur_ajoutee = marge_brute_commerciale - services_exterieurs
    ebe = valeur_ajoutee - impots_taxes - charges_personnel
    resultat_exploitation = ebe - dotations_amortissements
    resultat_courant = resultat_exploitation - charges_financieres
    resultat_net = resultat_courant - impot_benefices

    ca = ventes_marchandises
    marge_brute_pct = (marge_brute_commerciale / ca * 100) if ca > 0 else 0.0
    marge_nette_pct = (resultat_net / ca * 100) if ca > 0 else 0.0
    taux_valeur_ajoutee_pct = (valeur_ajoutee / ca * 100) if ca > 0 else 0.0
    ratio_endettement_pct = (total_dettes / total_passif * 100) if total_passif > 0 else 0.0
    rotation_stocks_jours = (stocks / achats_marchandises * 365) if achats_marchandises > 0 else 0.0
    delai_clients_jours = (creances_clients / (ca * 1.2) * 365) if ca > 0 else 0.0
    delai_fournisseurs_jours = (fournisseurs / (achats_marchandises * 1.2) * 365) if achats_marchandises > 0 else 0.0
    bfr = stocks + creances_clients - fournisseurs
    bfr_jours_ca = (bfr / ca * 365) if ca > 0 else 0.0
    capitaux_permanents = total_capitaux_propres + emprunts
    actif_immobilise = immob_nettes
    fonds_roulement = capitaux_permanents - actif_immobilise
    tresorerie_nette = fonds_roulement - bfr
    ratio_frais_personnel_ca_pct = (charges_personnel / ca * 100) if ca > 0 else 0.0
    capacite_autofinancement = resultat_net + dotations_amortissements
    caf_pct_ca = (capacite_autofinancement / ca * 100) if ca > 0 else 0.0

    df["YearMonth"] = df["EcritureDate"].dt.strftime("%Y-%m")
    evolution_mensuelle = []
    for ym in sorted(df["YearMonth"].unique()):
        month_data = df[df["YearMonth"] == ym]
        ca_mensuel = month_data[month_data["CompteNum"].str.startswith("707", na=False)]["Credit"].sum()
        achats_mensuels = month_data[month_data["CompteNum"].str.startswith("607", na=False)]["Debit"].sum()
        evolution_mensuelle.append({
            "mois": ym,
            "ca_mensuel": round(ca_mensuel, 2),
            "achats_mensuels": round(achats_mensuels, 2),
        })

    data = {
        "source_file": str(fec_file),
        "exercice": exercice,
        "date_debut": date_min.strftime("%Y-%m-%d"),
        "date_fin": date_max.strftime("%Y-%m-%d"),
        "nb_ecritures": len(df),
        "nb_comptes": len(comptes_list),
        "comptes": comptes_list,
        "bilan": {
            "actif": {
                "immobilisations_brutes": round(immob_brutes, 2),
                "amortissements": round(amortissements, 2),
                "immobilisations_nettes": round(immob_nettes, 2),
                "stocks": round(stocks, 2),
                "creances_clients": round(creances_clients, 2),
                "autres_creances": round(autres_creances, 2),
                "tresorerie_active": round(tresorerie_active, 2),
                "total_actif": round(total_actif, 2),
            },
            "passif": {
                "capitaux_propres": {
                    "capital": round(capital, 2),
                    "reserves": round(reserves, 2),
                    "report_a_nouveau": round(report_a_nouveau, 2),
                    "resultat_exercice": round(resultat_exercice, 2),
                    "total_capitaux_propres": round(total_capitaux_propres, 2),
                },
                "dettes": {
                    "emprunts": round(emprunts, 2),
                    "fournisseurs": round(fournisseurs, 2),
                    "dettes_fiscales_sociales": round(dettes_fiscales_sociales, 2),
                    "total_dettes": round(total_dettes, 2),
                },
                "total_passif": round(total_passif, 2),
            },
        },
        "compte_resultat": {
            "produits": {
                "ventes_marchandises": round(ventes_marchandises, 2),
                "total_produits": round(total_produits, 2),
            },
            "charges": {
                "achats_marchandises": round(achats_marchandises, 2),
                "variation_stocks": round(variation_stocks, 2),
                "services_exterieurs": round(services_exterieurs, 2),
                "impots_taxes": round(impots_taxes, 2),
                "charges_personnel": round(charges_personnel, 2),
                "charges_financieres": round(charges_financieres, 2),
                "dotations_amortissements": round(dotations_amortissements, 2),
                "impot_benefices": round(impot_benefices, 2),
                "total_charges": round(total_charges, 2),
            },
            "resultat_net": round(resultat_net, 2),
        },
        "agregats": {
            "chiffre_affaires": round(ca, 2),
            "marge_brute_commerciale": round(marge_brute_commerciale, 2),
            "valeur_ajoutee": round(valeur_ajoutee, 2),
            "ebe": round(ebe, 2),
            "resultat_exploitation": round(resultat_exploitation, 2),
            "resultat_courant": round(resultat_courant, 2),
            "resultat_net": round(resultat_net, 2),
        },
        "ratios": {
            "marge_brute_pct": round(marge_brute_pct, 2),
            "marge_nette_pct": round(marge_nette_pct, 2),
            "taux_valeur_ajoutee_pct": round(taux_valeur_ajoutee_pct, 2),
            "ratio_endettement_pct": round(ratio_endettement_pct, 2),
            "rotation_stocks_jours": round(rotation_stocks_jours, 2),
            "delai_clients_jours": round(delai_clients_jours, 2),
            "delai_fournisseurs_jours": round(delai_fournisseurs_jours, 2),
            "bfr": round(bfr, 2),
            "bfr_jours_ca": round(bfr_jours_ca, 2),
            "fonds_roulement": round(fonds_roulement, 2),
            "tresorerie_nette": round(tresorerie_nette, 2),
            "ratio_frais_personnel_ca_pct": round(ratio_frais_personnel_ca_pct, 2),
            "capacite_autofinancement": round(capacite_autofinancement, 2),
            "caf_pct_ca": round(caf_pct_ca, 2),
        },
        "evolution_mensuelle": evolution_mensuelle,
    }

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(out_path)


if __name__ == "__main__":
    parse_fec_to_json("input_anonymized/fec_2025_FEC_anonyme.txt", "data/fec_parsed.json")
