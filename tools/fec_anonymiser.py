import csv
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

FEC_COLUMNS_TO_ANON = ["EcritureLib", "CompAuxLib", "CompAuxNum"]


def detect_delimiter(file_path: Path, sample_size: int = 5) -> str:
    with file_path.open("r", encoding="utf-8", errors="ignore") as f:
        sample_lines = []
        for _ in range(sample_size):
            try:
                sample_lines.append(next(f))
            except StopIteration:
                break
        sample = "".join(sample_lines)
    sniffer = csv.Sniffer()
    dialect = sniffer.sniff(sample)
    return dialect.delimiter


def anonymize_fec(input_path: str, output_path: str) -> str:
    """
    Anonymise un FEC et écrit la version anonymisée à output_path.
    Retourne le chemin du fichier anonymisé.
    """
    in_path = Path(input_path)
    out_path = Path(output_path)

    if not in_path.exists():
        raise FileNotFoundError(f"Fichier FEC introuvable : {in_path}")

    delimiter = detect_delimiter(in_path)
    df = pd.read_csv(in_path, sep=delimiter, dtype=str)

    for col in FEC_COLUMNS_TO_ANON:
        if col in df.columns:
            mapping = {
                v: f"{col}_ANON_{i}"
                for i, v in enumerate(df[col].dropna().unique(), start=1)
            }
            df[col] = df[col].map(mapping).fillna(df[col])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, sep=delimiter, index=False)

    return str(out_path)


def log_anonymisation(raw_path: str, anon_path: str, log_path: str = "logs/anonymisation_log.json"):
    log_file = Path(log_path)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    entry = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "raw_fec_path": raw_path,
        "anonymised_fec_path": anon_path,
        "tool_version": "1.0.0",
        "notes": "Anonymisation FEC avant analyse."
    }

    if log_file.exists():
        try:
            data = json.loads(log_file.read_text(encoding="utf-8"))
            if not isinstance(data, list):
                data = [data]
        except Exception:
            data = []
    else:
        data = []

    data.append(entry)
    log_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
