"""Generate the synthetic sample statements (CSV + PDF) and the trained categoriser."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from wdmmg.categoriser import train  # noqa: E402
from wdmmg.synth import generate_statement  # noqa: E402

DATA = ROOT / "data"


def write_pdf(df, path):
    """A plain text-based statement PDF (last 2 months) to exercise the PDF parser."""
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    y = h - 20 * mm

    def header():
        nonlocal y
        c.setFont("Helvetica-Bold", 11)
        c.drawString(15 * mm, y, "DEMO BANK - ACCOUNT STATEMENT (synthetic data)")
        y -= 8 * mm
        c.setFont("Helvetica-Bold", 8)
        c.drawString(15 * mm, y, "Date        Narration                                                    Amount       Balance")
        y -= 5 * mm
        c.setFont("Courier", 7)

    header()
    for r in df.itertuples():
        amt = r.debit or r.credit
        line = f"{r.date:%d/%m/%Y}  {r.description[:62]:<62}  {amt:>11,.2f}  {r.balance:>12,.2f}"
        c.drawString(15 * mm, y, line)
        y -= 4 * mm
        if y < 15 * mm:
            c.showPage()
            y = h - 20 * mm
            header()
    c.save()


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    df = generate_statement()
    df.to_csv(DATA / "sample_statement.csv", index=False, date_format="%Y-%m-%d")
    write_pdf(df[df["date"] >= "2026-11-01"], DATA / "sample_statement.pdf")
    train()
    print(f"{len(df)} transactions, {df['date'].min():%b %Y} to {df['date'].max():%b %Y}")
