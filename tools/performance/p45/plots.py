"""Private report on top of aggregate.py. Dependencies: Matplotlib, numpy."""

import csv, statistics as st, textwrap, json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MaxNLocator

blue = "#153552"
green = "#008579"
red = "#bd4331"
gray = "#587084"
light = "#e7eef4"
plt.rcParams.update(
    {
        "text.color": blue,
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.edgecolor": light,
        "xtick.color": gray,
        "ytick.color": gray,
        "axes.labelcolor": gray,
        "axes.titleweight": "bold",
        "axes.titlecolor": blue,
        "legend.frameon": False,
    }
)


def read(name):
    return list(
        csv.DictReader(
            open("tables/" + name + ".csv", encoding="utf-8-sig"), delimiter=";"
        )
    )


def raw(name):
    return [json.loads(x) for x in open("raw/" + name)]


def wrap(text, w=120):
    return "\n".join(textwrap.wrap(text, w))


pdf = PdfPages("P45-Bericht.pdf")
num = 0


def page(title, lead):
    global fig, num
    num += 1
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(
        0.063,
        0.94,
        "PLANCHECK   /   0.17     •     P.4.5                                        PERFORMANCE     /     VERTRAULICH",
        color=green,
        weight="bold",
        size=10,
    )
    fig.text(0.063, 0.868, title, size=21, weight="bold")
    fig.text(0.063, 0.827, wrap(lead, 111), size=11, va="top", linespacing=1.35)
    fig.text(
        0.063,
        0.04,
        "LINUX    /    VIER CPU-ZEITANTEILE    /    MESSUNG UNTER PARALLELLAST, SOFERN NICHT ANDERS ANGEGEBEN",
        size=8,
        color=gray,
    )
    fig.text(0.928, 0.04, str(num).zfill(2), weight="bold", ha="right")


def finish(note):
    fig.text(
        0.063, 0.153, wrap(note, 128), size=10, va="top", color=gray, linespacing=1.35
    )
    pdf.savefig(fig)
    plt.close(fig)


def table(headers, data):
    ax = fig.add_axes([0.059, 0.215, 0.884, 0.525])
    ax.axis("off")
    t = ax.table(cellText=data, colLabels=headers, cellLoc="center", bbox=[0, 0, 1, 1])
    t.auto_set_font_size(False)
    t.set_fontsize(9.4)
    for (r, c), cell in t.get_celld().items():
        cell.set_linewidth(0)
        cell.set_facecolor(blue if not r else "#eef4f7" if r % 2 else "#fafbfc")
        cell.set_text_props(
            color="white" if not r else green if c == 0 else blue,
            weight="bold" if not c or not r else "normal",
        )


def panel(pos, title):
    ax = fig.add_axes(pos)
    ax.set_title(title, loc="left", pad=10, size=11)
    ax.grid(axis="y", color=light)
    ax.set_axisbelow(True)
    return ax


def pair(left, right):
    return panel([0.105, 0.255, 0.36, 0.435], left), panel(
        [0.575, 0.255, 0.36, 0.435], right
    )


def fmt(x, n=2):
    return f"{float(x):.{n}f}".replace(".", ",")


sheets = range(1, 11)


def med(name, key, i=None, label=None, default=None):
    v = [
        float(r[key])
        for r in cache[name]
        if (i is None or int(r["sheet"]) == i)
        and (label is None or r["name"] == label)
        and r[key] != ""
    ]
    return st.median(v) if v else default


cache = {
    k: read(k)
    for k in [
        "core",
        "navigation",
        "layers",
        "export",
        "dual",
        "ink-solo",
        "viewer",
        "cache",
    ]
}


def core(i, k):
    return med("core", k, i)


def series(k):
    return [core(i, k) for i in sheets]


def bars(ax, data, color):
    ax.bar(list(sheets), data, color=color)
    ax.set_xticks(list(sheets))
    ax.set_xlabel("Blatt")


page(
    "Die erste Ebenenschaltung bleibt zu teuer",
    "Die Architekturentscheidung betrifft zuerst die Arbeit vor dem ersten korrekten Bild. Die Freigabe der Leistungsziele bleibt offen. Fachliche Referenzen und Produktcode sind unverändert.",
)
for n, (tag, body) in enumerate(
    [
        (
            "01     Rahmenbasis zuerst messen und wiederverwenden",
            "Der erste Wechsel baut eine geschützte Kopie auf. Beim erneuten Abruf kann eine fertige Vorschau vorliegen. Für unzugeordnete Inhalte kommt das Umschreiben von Zeichenanweisungen hinzu.",
        ),
        (
            "02     Aktive Auswahl früher bedienen",
            "Die serielle Analyse gibt die Ausführung erst an sicheren Punkten ab. Die nominellen 400 ms begrenzen weder einen einzelnen Aufruf noch die Wartezeit bis zur Markierung.",
        ),
        (
            "03     Markierungen gezielt absichern",
            "Viele lange, sich kreuzende Segmente belasten den weißen Zeichenpass im kontrollierten Versuch. Den Effekt auf echte Linienauswahlen mit identischer Bildqualität nachmessen.",
        ),
        (
            "04     Fachliche Abnahme getrennt führen",
            "276 von 283 Achsen erfüllen R und S. Alle 616 Gegenprüfungen bestehen. Vier der 470 Maßproben weichen von Phase 5.1.2 ab, alle 470 entsprechen P.4.4. Diese Abweichungen bleiben offen.",
        ),
    ]
):
    y = 0.715 - n * 0.14
    fig.text(0.063, y, tag, size=13, color=green, weight="bold")
    fig.text(0.063, y - 0.03, wrap(body, 114), size=10.4, va="top", linespacing=1.35)
finish(
    "Messbasis sind zehn Originale, Qt offscreen und gesonderte Xvfb-Proben. Die Zahlen sind keine Vorhersage für einen Windows-Arbeitsplatz. Technische Details stehen im begleitenden Bericht und in den Tabellen."
)
page(
    "Zehn Originale im Vergleich",
    "Fünf frische Anwendungsprozesse pro Blatt. Zeit in Sekunden, Median je Blatt. Erster Klick nach vollständiger Vorbereitung bis zur Rückmeldung der Analyse. PSS in GiB.",
)
table(
    [
        "Blatt",
        "Vorschau",
        "Bereit¹",
        "Analyse",
        "Klick",
        "Ebene",
        "Zurück",
        "Erneut",
        "PSS",
    ],
    [
        [i]
        + [
            fmt(core(i, k), 3)
            for k in [
                "first_image",
                "open",
                "prepare",
                "first_pick",
                "switch",
                "back",
                "repeat",
            ]
        ]
        + [fmt(core(i, "PSS") / 1024)]
        for i in sheets
    ],
)
finish(
    "¹ Planinformationen vorhanden und Canvas intern scharf. Der erste Bildpuffer kann früher vorliegen. Die Schaltzeit endet beim scharfen Zustand der neuen Revision. Blätter 2, 3 und 6 haben keine echten OCG-Ebenen."
)
page(
    "Wo die Auswahlvorbereitung Zeit bindet",
    "Die Komponenten summieren die Aufrufzeiten einschließlich Prozesskommunikation. Der längste einzelne Aufruf ist für die Reaktion auf einen Klick besonders relevant.",
)
a, b = pair(
    "Worker-Aufrufe je Phase · Sekunden", "Längster Einzelaufruf pro Lauf · Sekunden"
)
bottom = np.zeros(10)
for k, name, color in [
    ("slice", "Extraktion", green),
    ("normalize", "Normierung", blue),
    ("prepare", "Abschluss", red),
]:
    v = np.array(series(k + "_sum"))
    a.bar(list(sheets), v, bottom=bottom, color=color, label=name)
    bottom += v
a.set_xticks(list(sheets))
a.legend(fontsize=8)
bars(
    b,
    [
        st.median(
            max(float(r[k + "_max"]) for k in ("slice", "normalize", "prepare"))
            for r in cache["core"]
            if int(r["sheet"]) == i
        )
        for i in sheets
    ],
    red,
)
finish(
    "Links addierte Einzelmediane, rechts der Median der Maxima. Worker-Aufrufe laufen abseits des GUI-Threads. Der gesamte Zeitraum ist keine durchgehende Blockierung der Oberfläche."
)
page(
    "Ebenenwechsel nach Verarbeitungsschritt",
    "Isolierter FrameBases-Versuch, jeweils fünf frische Basen. Erstes sichtbares Element aus der Ebenenliste ausblenden. Bei „Alle aus“ wird dieselbe Basis innerhalb eines Durchgangs wiederverwendet.",
)


def layer(i, k, name="off"):
    return med("layers", k, i, name, 0)


table(
    [
        "Blatt",
        "OCG",
        "Basis s",
        "Rahmen¹",
        "Rewrite¹",
        "Schreiben²",
        "Übersicht",
        "Alle aus³",
        "Alle ein³",
    ],
    [
        [i, read("inventory")[i - 1]["OCG"]]
        + [
            fmt(layer(i, k), 3)
            for k in [
                "stage__build",
                "stage_preview_frames",
                "stage_rewrite_preview",
                "stage_write_layer_preview",
                "overview",
            ]
        ]
        + [fmt(layer(i, "total", label), 3) for label in ("all", "show")]
        for i in sheets
    ],
)
finish(
    "¹ Teilzeiten innerhalb der Basis. ² write_layer_preview nach Basis. ³ Direktaufruf inklusive Neuzeichnung ohne GUI-Cache. Null bei fehlendem Einzelpfad. „Alle ein“ setzt die zuvor sichtbaren Einträge auf sichtbar, andere verbleiben im Ausgangszustand."
)
page(
    "Frühe Auswahl bei laufender Analyse",
    "Je Blatt ein gezielter Versuch nach rund 0,5 s Vorbereitung. Die Wartezeit endet mit dem eigentlichen pick-Aufruf. Die letzte Phase umfasst Rückgabe und scharfe Zeichnung. Angaben in Sekunden.",
)
intr = read("interrupt")
table(
    ["Blatt", "Aktiv", "Bis Start", "pick", "Danach", "Gesamt", "Qt-Lücke", "Ebene"],
    [
        [r["sheet"], r["active"]]
        + [fmt(r[k], 3) for k in ["wait_pick", "pick", "after_pick", "total", "gap"]]
        + [
            fmt(
                next(
                    x["total"]
                    for x in intr
                    if x["sheet"] == r["sheet"] and x["name"] == "layer"
                ),
                3,
            )
        ]
        for r in sorted(intr, key=lambda x: int(x["sheet"]))
        if r["name"] == "pick"
    ],
)
finish(
    "Einzelproben, keine Verteilungswerte. Die Ebenenprobe nutzt ein neues Fenster im selben Prozess. Die Qt-Lücke ist die größte beobachtete Pause im Prüfzyklus, kein Beweis einer gleich langen Eingabesperre."
)
page(
    "Navigation und Schärfe",
    "Isoliertes Qt-Canvas mit 800 × 580 Pixeln. Zeit vom letzten set_view bis zur internen Schärfe und einer leeren Auftragsliste. Alle 49 Zoomstufen in einem schnellen Durchlauf, ohne Einzelabnahme jeder Stufe.",
)
table(
    [
        "Blatt",
        "300 %",
        "Ziehen",
        "Zurück",
        "Wieder",
        "Richtungsw.",
        "bis 2500 %",
        "bis 100 %",
    ],
    [
        [i]
        + [
            fmt(med("navigation", "after_last", i, label), 3)
            for label in ["zoom", "pan", "return", "warm", "reverse", "all", "back"]
        ]
        for i in sheets
    ],
)
finish(
    "Median in Sekunden aus fünf Durchgängen. Der Test läuft mit reduzierter Prozesspriorität. Er misst die Folgen von Ressourcenknappheit. paintEvent liefert keine Monitor-FPS. Übersicht, Nachbarkacheln und scharfe Pixel sind getrennte Zustände."
)
page(
    "Prozessspeicher und CPU-Verlauf",
    "Links die gemeinsam betrachteten Prozesse bei Blatt 5 in Lauf 1. Rechts der 30-Minuten-Test der Vorschau mit wechselnden Dokumenten und Zoom bis 2500 %.",
)
a, b = pair(
    "Blatt 5 · PSS in GiB und CPU-Kerne", "Dauertest · RSS nach Dokumentwechsel in MiB"
)
r = [x for x in read("resources") if x["sheet"] == "5" and x["run"] == "1"]
t = np.array([float(x["t"]) for x in r])
cpu = np.array([float(x["cpu"]) for x in r])
a.plot(t, [float(x["PSS"]) / 1024 for x in r], label="PSS", color=blue)
a.plot(t[1:], np.diff(cpu) / np.diff(t), alpha=0.7, color=green, label="CPU")
a.legend()
s = read("soak")
b.plot([float(x["time"]) for x in s], [float(x["cleared"]) for x in s], color=blue)
for ax in [a, b]:
    ax.set_xlabel("Zeit in Sekunden")
    ax.set_ylim(bottom=0)
finish(
    "PSS teilt gemeinsame Seiten anteilig auf. CPU-Schätzung aus Stichproben, bei kurzlebigen Prozessen unvollständig. RSS nach Freigabe umfasst auch vom Allokator behaltene Seiten. Das Plateau beweist keine Leckfreiheit."
)
page(
    "Last, Ereignisschleife und Kontrollläufe",
    "Links die Abstände der Qt-Pumpvorgänge über alle 50 Läufe. Rechts gesonderte Einzelläufe nach Abschluss der parallelen Reihen. Die Phasen starten jeweils mit einem frischen Prozess.",
)
a, b = pair(
    "Häufigkeit je Zeitklasse · logarithmisch", "Erster Ebenenwechsel · Sekunden"
)
g = np.array([float(x["ms"]) for x in read("gaps")])
counts = np.histogram(g, [0, 16.7, 33, 50, 100, 250, 500, 1000, np.inf])[0]
a.bar(range(8), counts, color=[green] * 3 + [red] * 5)
a.set_yscale("log")
a.set_xticks(
    range(8), ["<17", "<33", "<50", "<100", "<250", "<500", "<1 s", "≥1 s"], rotation=35
)
a.set_xlabel("Obergrenze in ms, soweit nicht anders angegeben")
idle = sorted(read("idle"), key=lambda x: int(x["sheet"]))
x = np.arange(len(idle))
b.bar(
    x - 0.16,
    [core(int(r["sheet"]), "switch") for r in idle],
    0.32,
    color=red,
    label="Last",
)
b.bar(x + 0.16, [float(r["switch"]) for r in idle], 0.32, color=blue, label="Kontrolle")
b.set_xticks(x, ["Blatt " + r["sheet"] for r in idle])
b.legend()
finish(
    "Der Prüfzyklus enthält 5 ms Schlaf und die Laufzeit des Testcodes. Ein hoher Wert kann auch durch CPU-Drosselung entstehen. Für den Vergleich mit früheren Versionen sind reproduzierbare Bedingungen erforderlich."
)
page(
    "Konturen und Vergleichsergebnis",
    "Links kontrollierte Vektorprobe mit 0,5 pt Strichstärke, 0,18 mm Kontur, 1024 × 768 Pixeln und vielen Kreuzungen. Rechts die vorhandenen kleinen PDF-Testpläne mit drei Änderungen.",
)
a, b = pair(
    "Kreuzende Linien · Median in ms (log)", "Vergleich und PDF-Erzeugung · CPU in ms"
)
for k, label, color in [(0, "ohne", green), (1, "mit", red)]:
    a.plot(
        [20, 100, 500],
        [
            1000 * med("ink-solo", "wall", n, "cross-0.5-" + str(k))
            for n in (20, 100, 500)
        ],
        "o-",
        color=color,
        label=label,
    )
a.set_yscale("log")
a.legend()
a.set_xticks([20, 100, 500])
a.set_xlabel("Segmente")
for k, label, color in [(0, "old", blue), (1, "now", green)]:
    b.bar(
        np.arange(4) + k * 0.35,
        [
            1000 * med("export", "cpu", 0, label + "-" + mode)
            for mode in ("original", "black", "gray", "grayscale")
        ],
        0.35,
        color=color,
        label=["P.4.4", "0.17"][k],
    )
b.set_xticks(
    np.arange(4) + 0.175, ["Original", "Schwarz", "Grau", "Graustufen"], rotation=15
)
b.legend()
finish(
    "Der Linientest ist ein gezielter Extremfall ohne CAD-Auswahl. Er beschreibt weder typische Markierungen noch den gesamten PDF-Export. Die Farbmessung vergleicht Gesamtstände. Unterschiede sind keiner einzelnen Änderung zurechenbar."
)
page(
    "Referenzviewer unter Xvfb",
    "Okular und MuPDF im eigenen virtuellen Display. Je fünf Zoomaktionen pro Richtung. Erste Änderung im Messfenster, Median in Sekunden. Fehlende Änderungen sind keine Nullzeiten.",
)
rows = []
for i in sheets:
    row = [i]
    for name in ["okular", "mupdf"]:
        for k in (1, -1):
            v = med("viewer", "first", i, name + str(k))
            row.append(fmt(v, 3) if v is not None else "–")
        row.append(
            sum(
                r["first"] != ""
                for r in cache["viewer"]
                if int(r["sheet"]) == i and r["name"].startswith(name)
            )
        )
    rows.append(row)
table(
    [
        "Blatt",
        "Okular +",
        "Okular −",
        "Treffer /10",
        "MuPDF +",
        "MuPDF −",
        "Treffer /10",
    ],
    rows,
)
finish(
    "1024 × 768, Beobachtung eines 400 × 280 Pixel großen Bereichs. Fensterbedienung und Zoomstufen sind programmspezifisch. Der Messbereich kann auch Statusmeldungen erfassen. Keine direkte Rangfolge gegenüber PlanChecks Qt-Callbacks."
)
page(
    "Kontrollläufe ohne parallele Prüfungen",
    "Sekunden je Aktion. Die Einzelmessung ohne weitere Prüfungen zeigt, wie viel Wartezeit auch bei geringerer Auslastung verbleibt.",
)
rows = []
for r in sorted(read("idle"), key=lambda r: int(r["sheet"])):
    i = int(r["sheet"])
    for label, values in [
        ("einzeln", r),
        (
            "parallel · Median",
            {k: core(i, k) for k in ("open", "prepare", "switch", "repeat")},
        ),
    ]:
        rows.append(
            [i, label]
            + [fmt(values[k], 3) for k in ("open", "prepare", "switch", "repeat")]
        )
table(["Blatt", "Betrieb", "Öffnen", "Analyse", "Erster Wechsel", "Wiederholung"], rows)
finish(
    "Je Blatt ein Einzelversuch und fünf Läufe unter Last. Die Messreihen erlauben keine Aussage über eine Regression gegenüber P.4.4. Für den Versionsvergleich abwechselnd auf demselben Rechner testen."
)
page(
    "Fahrplan und Bedingungen für die Freigabe",
    "Die folgenden Schwellen sind Vorschläge für den nächsten Versionsvergleich. Die Messung liefert die Ausgangsbasis.",
)
for n, (tag, body) in enumerate(
    [
        (
            "P.4.6     Ersten Ebenenwechsel beschleunigen",
            "Rahmensuche und Umschreiben getrennt optimieren. Auf beiden teuersten OCG-Blättern mindestens 30 % kürzerer Median bis zum scharfen, korrekten Bild. Langfristig unter 1 s einzeln und 2 s global.",
        ),
        (
            "P.4.7 – P.4.8     Bedienung während der Analyse",
            "Aktive Eingaben priorisieren, Analyse in fortsetzbare Abschnitte teilen. Danach Gruppierung nach Bedarf und Konturen mit realen Auswahlen prüfen. Ziel für das 95. Perzentil der Eingabereaktion unter 50 ms.",
        ),
        (
            "P.4.9 – P.4.11     Weiteren Aufwand begründen",
            "Native Verarbeitung nur bei nachgewiesenen Übergabekosten. Persistente Daten nur mit sicherer Invalidierung und Datenschutz. Unter Windows auf echter Anzeige abschließend testen.",
        ),
        (
            "Abnahme     Alle zehn Blätter, mindestens fünf Läufe je Zustand",
            "Öffnen, Navigation und bekannte Zustände im Gesamtmedian höchstens 5 % langsamer, Spitzen-PSS höchstens 10 % höher. Alle bisherigen Treffer erhalten. Keine neuen Fehlverbindungen oder falschen Ebenenbilder.",
        ),
    ]
):
    y = 0.715 - n * 0.14
    fig.text(0.063, y, tag, color=green, size=13, weight="bold")
    fig.text(0.063, y - 0.025, wrap(body, 113), va="top", size=10)
finish(
    "410 Tests bestanden. Die vier bekannten Maßabweichungen separat verfolgen. Für die Endabnahme fehlen ein echtes Revisionspaar und Messungen auf dem Windows-Zielsystem."
)
pdf.close()
