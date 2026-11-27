"""Gera lançamentos fictícios com datas relativas ao dia da demonstração."""

from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from random import Random

from openpyxl import Workbook

from src.config.settings import ROOT, business_date
from src.schema import COLUMNS


def generate_sample(path: Path | BytesIO, today: date) -> None:
    rng = Random(42)
    suppliers = ["Papelaria Horizonte Fictícia", "Rede Cedro Fictícia", "Serviços Mirante Fictícios",
                 "Transporte Aurora Fictício", "Tecnologia Pátio Fictícia"]
    categories = ["Materiais", "Serviços", "Logística", "Tecnologia", "Infraestrutura"]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Lançamentos"
    sheet.append(COLUMNS)
    rows = []
    for number in range(1, 101):
        due = today + timedelta(days=rng.randint(-30, 30))
        rows.append([
            f"ADM-{number:03d}", rng.choice(suppliers), f"NF-{1000 + number}",
            "Lançamento administrativo fictício", rng.choice(categories),
            rng.randint(3_000, 380_000) / 100, due - timedelta(days=30), due,
            rng.choice(["Pendente", "Concluído"]),
        ])
    rows[2][1:] = rows[1][1:]
    rows[3][1:] = rows[1][1:]
    rows[6][3] = None
    rows[7][5] = "R$ 1.234,56"
    rows[8][5] = "a conferir"
    rows[9][5] = -50
    rows[10][4] = " "
    rows[11][7:] = [today - timedelta(days=1), "Pendente"]
    for row in rows:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    if isinstance(path, Path):
        path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)


if __name__ == "__main__":
    generate_sample(ROOT / "data" / "sample.xlsx", business_date())
