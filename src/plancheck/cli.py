"""Kommandozeileneinstieg für Analyse und Vergleich."""

import argparse
from pathlib import Path
import sys

import pikepdf
import pypdfium2
from shapely.errors import GEOSException

from .compare import ComparisonOptions, compare_pdfs
from .extract import analyze_pdf
from .json_export import write_json
from .normalize import KINDS
from .pdf_export import (
    DEFAULT_NEW_COLOR, DEFAULT_OLD_COLOR, PdfExportOptions, export_pdf_result, protect_pdf_inputs,
)


def main() -> int:
    if sys.argv[1:2] in (["compare"], ["export-pdf"]):
        exporting = sys.argv[1] == "export-pdf"
        parser = argparse.ArgumentParser(prog=f"plancheck {sys.argv[1]}", description="Zwei Vektor-PDFs vergleichen")
        parser.add_argument("before", type=Path, help="PDF des früheren Stands")
        parser.add_argument("after", type=Path, help="PDF des neuen Stands")
        parser.add_argument("destination", type=Path, help="Ergebnis-PDF" if exporting else "JSON-Ausgabedatei")
        parser.add_argument("--tolerance-mm", type=float, default=ComparisonOptions().tolerance_mm, help="Geometrietoleranz auf dem Blatt")
        parser.add_argument("--max-move-mm", type=float, default=10.0, help="Suchradius für Verschiebungen auf dem Blatt")
        parser.add_argument("--exclude", choices=KINDS, action="append", default=[], help="Typ vom Vergleich ausschließen, wiederholbar")
        parser.add_argument("--compare-hatches", action="store_true", help="Schraffuren vergleichen")
        parser.add_argument("--compare-dimensions", action="store_true", help="Bemaßungen vergleichen")
        parser.add_argument("--experimental-dimensions", action="store_true",
                            help="Experimentelle Maßkettenerkennung und abschnittsgenaue Markierung")
        if exporting:
            parser.add_argument("--new-color", default=DEFAULT_NEW_COLOR, help="Farbe der neuen Darstellung als #RRGGBB")
            parser.add_argument("--old-color", default=DEFAULT_OLD_COLOR, help="Farbe der alten Darstellung als #RRGGBB")
            parser.add_argument(
                "--plan-colors", choices=("original", "black", "gray", "grayscale"), default="original",
                help="Farbmodus für den zugrunde liegenden Plan",
            )
            parser.add_argument(
                "--hide-excluded", choices=KINDS, action="append", default=[],
                help="Schon vom Vergleich ausgeschlossenen Typ auch aus der PDF entfernen, wiederholbar",
            )
        args = parser.parse_args(sys.argv[2:])
        try:
            protect_pdf_inputs(args.destination, args.before, args.after)
            excluded = frozenset(args.exclude)
            if not args.compare_hatches:
                excluded |= {"hatch"}
            if not args.compare_dimensions:
                excluded |= {"dimension"}
            options = ComparisonOptions(args.tolerance_mm, args.max_move_mm, excluded,
                                        experimental_dimensions=args.experimental_dimensions)
            if exporting:
                export_options = PdfExportOptions(
                    args.new_color, args.old_color, args.plan_colors, frozenset(args.hide_excluded),
                )
                report = export_pdf_result(args.before, args.after, args.destination, options, export_options)
                if report.uncertain_changes:
                    print(f"plancheck: {report.uncertain_changes} unsichere Zuordnungen ohne Markierung", file=sys.stderr)
                for warning in report.warnings:
                    print(f"plancheck: {warning}", file=sys.stderr)
            else:
                write_json(compare_pdfs(args.before, args.after, options), args.destination)
        except (OSError, ValueError, pikepdf.PdfError, pypdfium2.PdfiumError, GEOSException) as error:
            parser.exit(1, f"plancheck: {error}\n")
        return 0

    parser = argparse.ArgumentParser(
        description="Elemente einer Vektor-PDF als JSON ausgeben",
        epilog="Vergleichen mit plancheck compare, Ergebnis-PDF mit plancheck export-pdf",
    )
    parser.add_argument("source", type=Path, help="PDF-Eingabedatei")
    parser.add_argument("destination", type=Path, help="JSON-Ausgabedatei")
    args = parser.parse_args()
    try:
        protect_pdf_inputs(args.destination, args.source)
        write_json(analyze_pdf(args.source), args.destination)
    except (OSError, ValueError, pikepdf.PdfError, pypdfium2.PdfiumError) as error:
        parser.exit(1, f"plancheck: {error}\n")
    return 0
