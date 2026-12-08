"""Hand-authored schematic map layout.

The layout is deliberately schematic: landmasses are convex blocks, and each
province is represented by a seed point inside its block.  The generator turns
the seeds into Voronoi cells clipped to the blocks.  Coordinates use the
1920x1080 logical map grid.

This file is the source of truth for geometry.  Edit it, rerun
``tools/mapgen/generate.py`` and review the preview instead of editing
``content/core/map.yaml`` by hand.
"""

from __future__ import annotations

from dataclasses import dataclass

Point = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Seed:
    """A province seed and the proconsulship it belongs to."""

    province_id: str
    point: Point
    proconsulship: str
    label_point: Point | None = None


@dataclass(frozen=True, slots=True)
class Block:
    """A convex landmass block subdivided into provinces."""

    block_id: str
    polygon: tuple[Point, ...]
    seeds: tuple[Seed, ...]


@dataclass(frozen=True, slots=True)
class SeaRoute:
    """A schematic sea connection between two port provinces."""

    route_id: str
    source: str
    target: str
    sea_regions: tuple[str, ...]
    distance: int = 1


@dataclass(frozen=True, slots=True)
class LandEdge:
    """A land connection that is not represented by a shared polygon edge."""

    source: str
    target: str
    reason: str


PROCONSULSHIPS: dict[str, str] = {
    "italia": "#b5533c",
    "hispania": "#c98b3e",
    "gallia": "#7b9e5a",
    "britannia": "#6f8fa8",
    "germania": "#8a7b6a",
    "danuvius": "#a8845a",
    "graecia": "#5f8f8a",
    "oriens": "#9b6b8f",
    "africa": "#c2a24a",
    "aegyptus": "#7f9a6a",
}

SEAS: dict[str, Point] = {
    "mare_atlanticum": (150, 500),
    "mare_internum_occidentale": (600, 780),
    "mare_tyrrhenum": (870, 730),
    "mare_adriaticum": (1215, 540),
    "mare_ionium": (1260, 700),
    "mare_aegaeum": (1490, 630),
    "mare_africanum": (1060, 882),
    "mare_internum_orientale": (1790, 870),
    "mare_ponticum": (1600, 230),
}

PORTS: dict[str, Point] = {
    "britannia": (320, 180),
    "armorica": (450, 260),
    "gallia_narbonensis": (700, 340),
    "hispania_citerior": (360, 470),
    "baetica": (270, 620),
    "latium": (1010, 600),
    "campania": (1040, 670),
    "apulia": (1180, 760),
    "venetia_et_histria": (1120, 400),
    "sicilia_occidentalis": (910, 820),
    "sicilia_orientalis": (980, 820),
    "sardinia": (770, 640),
    "corsica": (755, 530),
    "illyria": (1290, 400),
    "epirus": (1300, 500),
    "macedonia": (1400, 420),
    "achaia": (1370, 600),
    "thracia": (1460, 480),
    "asia": (1580, 440),
    "bithynia_et_pontus": (1660, 360),
    "cilicia": (1750, 560),
    "lycia_et_pamphylia": (1620, 600),
    "syria": (1760, 660),
    "judaea": (1690, 730),
    "aegyptus": (1580, 970),
    "libya": (1200, 950),
    "numidia": (850, 940),
    "mauretania": (620, 940),
    "africa_proconsularis": (1050, 930),
    "creta": (1365, 775),
    "cyprus": (1665, 835),
}

SEA_ROUTES: tuple[SeaRoute, ...] = (
    SeaRoute("britannia_armorica", "britannia", "armorica", ("mare_atlanticum",)),
    SeaRoute(
        "citerior_mauretania",
        "hispania_citerior",
        "mauretania",
        ("mare_internum_occidentale",),
    ),
    SeaRoute("baetica_mauretania", "baetica", "mauretania", ("mare_internum_occidentale",)),
    SeaRoute("latium_sardinia", "latium", "sardinia", ("mare_tyrrhenum",)),
    SeaRoute("latium_corsica", "latium", "corsica", ("mare_tyrrhenum",)),
    SeaRoute("latium_sicilia", "latium", "sicilia_occidentalis", ("mare_tyrrhenum",)),
    SeaRoute("corsica_sardinia", "corsica", "sardinia", ("mare_tyrrhenum",)),
    SeaRoute(
        "sicilia_africa",
        "sicilia_occidentalis",
        "africa_proconsularis",
        ("mare_africanum",),
    ),
    SeaRoute(
        "sicilia_orientalis_africa",
        "sicilia_orientalis",
        "africa_proconsularis",
        ("mare_africanum",),
    ),
    SeaRoute("sardinia_africa", "sardinia", "africa_proconsularis", ("mare_africanum",)),
    SeaRoute(
        "venetia_illyria",
        "venetia_et_histria",
        "illyria",
        ("mare_adriaticum",),
    ),
    SeaRoute("apulia_epirus", "apulia", "epirus", ("mare_ionium",)),
    SeaRoute("sicilia_achaia", "sicilia_orientalis", "achaia", ("mare_ionium",)),
    SeaRoute("achaia_asia", "achaia", "asia", ("mare_aegaeum",)),
    SeaRoute("achaia_creta", "achaia", "creta", ("mare_aegaeum",)),
    SeaRoute("creta_asia", "creta", "asia", ("mare_aegaeum",)),
    SeaRoute(
        "asia_cyprus",
        "asia",
        "cyprus",
        ("mare_internum_orientale",),
    ),
    SeaRoute("syria_cyprus", "syria", "cyprus", ("mare_internum_orientale",)),
    SeaRoute("aegyptus_cyprus", "aegyptus", "cyprus", ("mare_internum_orientale",)),
    SeaRoute("syria_aegyptus", "syria", "aegyptus", ("mare_internum_orientale",)),
    SeaRoute(
        "lycia_cyprus",
        "lycia_et_pamphylia",
        "cyprus",
        ("mare_internum_orientale",),
    ),
    SeaRoute(
        "bithynia_thracia",
        "bithynia_et_pontus",
        "thracia",
        ("mare_ponticum",),
    ),
)

EXTRA_LAND_EDGES: tuple[LandEdge, ...] = (LandEdge("judaea", "aegyptus", "sinai"),)


BLOCKS: tuple[Block, ...] = (
    Block(
        "iberia",
        (
            (80, 360),
            (180, 300),
            (350, 310),
            (440, 400),
            (430, 560),
            (350, 690),
            (170, 710),
            (70, 560),
        ),
        (
            Seed("gallaecia", (160, 370), "hispania"),
            Seed("celtiberia", (280, 380), "hispania"),
            Seed("lusitania", (150, 530), "hispania"),
            Seed("hispania_citerior", (360, 470), "hispania"),
            Seed("baetica", (270, 620), "hispania"),
        ),
    ),
    Block(
        "europe",
        (
            (350, 310),
            (430, 180),
            (800, 60),
            (1050, 60),
            (1250, 80),
            (1450, 120),
            (1520, 220),
            (1500, 300),
            (1250, 340),
            (850, 380),
            (650, 400),
            (500, 410),
            (440, 400),
        ),
        (
            Seed("armorica", (450, 260), "gallia"),
            Seed("belgica", (650, 180), "gallia"),
            Seed("celtica", (570, 290), "gallia"),
            Seed("aquitania", (480, 350), "gallia"),
            Seed("gallia_narbonensis", (700, 340), "gallia"),
            Seed("germania_inferior", (780, 160), "germania"),
            Seed("germania_superior", (880, 140), "germania"),
            Seed("germania_magna", (960, 200), "germania"),
            Seed("raetia", (900, 260), "danuvius"),
            Seed("noricum", (1000, 250), "danuvius"),
            Seed("pannonia", (1100, 230), "danuvius"),
            Seed("moesia", (1200, 220), "danuvius"),
            Seed("dacia", (1300, 210), "danuvius"),
            Seed("sarmatia", (1400, 200), "danuvius"),
            Seed("scythia", (1470, 180), "danuvius"),
        ),
    ),
    Block(
        "britannia",
        (
            (240, 120),
            (300, 60),
            (390, 70),
            (420, 150),
            (370, 230),
            (270, 220),
            (220, 170),
        ),
        (
            Seed("caledonia", (310, 110), "britannia"),
            Seed("britannia", (320, 180), "britannia"),
        ),
    ),
    Block(
        "italia_north",
        (
            (850, 380),
            (1000, 365),
            (1150, 350),
            (1200, 430),
            (1120, 500),
            (950, 500),
            (880, 440),
        ),
        (
            Seed("liguria", (900, 430), "italia"),
            Seed("gallia_cispadana", (1030, 410), "italia"),
            Seed("venetia_et_histria", (1120, 400), "italia"),
        ),
    ),
    Block(
        "italia_central",
        (
            (950, 500),
            (1120, 500),
            (1200, 600),
            (1160, 700),
            (1050, 720),
            (960, 650),
            (900, 560),
        ),
        (
            Seed("etruria", (980, 540), "italia"),
            Seed("umbria", (1080, 530), "italia"),
            Seed("picenum", (1140, 560), "italia"),
            Seed("latium", (1010, 600), "italia"),
            Seed("samnium", (1100, 620), "italia"),
            Seed("campania", (1040, 670), "italia"),
        ),
    ),
    Block(
        "italia_south",
        (
            (1050, 720),
            (1160, 700),
            (1240, 780),
            (1210, 860),
            (1100, 880),
            (1020, 800),
        ),
        (
            Seed("apulia", (1180, 760), "italia"),
            Seed("lucania", (1100, 800), "italia"),
            Seed("bruttium", (1120, 850), "italia"),
        ),
    ),
    Block(
        "sicilia",
        (
            (840, 800),
            (980, 780),
            (1020, 850),
            (930, 890),
            (830, 850),
        ),
        (
            Seed("sicilia_occidentalis", (910, 820), "italia", (905, 812)),
            Seed("sicilia_orientalis", (970, 830), "italia", (988, 845)),
        ),
    ),
    Block(
        "sardinia",
        ((720, 600), (800, 590), (820, 680), (740, 700)),
        (Seed("sardinia", (770, 640), "italia"),),
    ),
    Block(
        "corsica",
        ((720, 500), (790, 490), (800, 560), (730, 570)),
        (Seed("corsica", (755, 530), "italia"),),
    ),
    Block(
        "graecia",
        (
            (1250, 340),
            (1450, 308),
            (1520, 420),
            (1500, 560),
            (1400, 660),
            (1300, 680),
            (1240, 560),
            (1220, 440),
        ),
        (
            Seed("illyria", (1290, 400), "graecia"),
            Seed("epirus", (1300, 500), "graecia"),
            Seed("macedonia", (1400, 420), "graecia"),
            Seed("thracia", (1460, 480), "graecia"),
            Seed("achaia", (1370, 600), "graecia"),
        ),
    ),
    Block(
        "oriens",
        (
            (1540, 300),
            (1780, 280),
            (1880, 400),
            (1880, 620),
            (1800, 760),
            (1600, 780),
            (1540, 640),
            (1540, 440),
        ),
        (
            Seed("asia", (1580, 440), "oriens"),
            Seed("bithynia_et_pontus", (1660, 360), "oriens"),
            Seed("galatia", (1730, 430), "oriens"),
            Seed("cappadocia", (1810, 470), "oriens"),
            Seed("cilicia", (1750, 560), "oriens"),
            Seed("lycia_et_pamphylia", (1620, 600), "oriens"),
            Seed("armenia", (1820, 340), "oriens"),
            Seed("mesopotamia", (1860, 520), "oriens"),
            Seed("syria", (1760, 660), "oriens"),
            Seed("judaea", (1690, 730), "oriens"),
            Seed("arabia_petraea", (1810, 700), "oriens"),
        ),
    ),
    Block(
        "africa",
        (
            (450, 915),
            (1200, 900),
            (1360, 920),
            (1300, 1020),
            (600, 1040),
            (430, 980),
        ),
        (
            Seed("mauretania", (620, 940), "africa"),
            Seed("numidia", (850, 940), "africa"),
            Seed("africa_proconsularis", (1050, 930), "africa"),
            Seed("libya", (1200, 950), "africa"),
        ),
    ),
    Block(
        "aegyptus",
        (
            (1420, 900),
            (1700, 880),
            (1760, 980),
            (1720, 1050),
            (1480, 1050),
            (1300, 1020),
            (1360, 920),
        ),
        (Seed("aegyptus", (1580, 970), "aegyptus"),),
    ),
    Block(
        "creta",
        ((1320, 760), (1390, 750), (1410, 790), (1340, 800)),
        (Seed("creta", (1365, 775), "aegyptus"),),
    ),
    Block(
        "cyprus",
        ((1620, 820), (1690, 810), (1710, 850), (1640, 860)),
        (Seed("cyprus", (1665, 835), "aegyptus"),),
    ),
)

ALL_PROVINCE_IDS: tuple[str, ...] = tuple(
    seed.province_id for block in BLOCKS for seed in block.seeds
)
