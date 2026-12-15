lazy import io
lazy import logging
lazy import re
lazy import xml.etree.ElementTree as ET
lazy import zipfile
lazy from collections import Counter
lazy from dataclasses import dataclass, field

lazy from ..constants import (
    CABLE_TYPE_PREFIXES,
    EXCLUDED_CABLE_PREFIXES,
    MAX_KML_BYTES,
    UNKNOWN_CABLE_TYPE,
)
lazy from .errors import AnalysisError
lazy from .geometry import LonLat

logger = logging.getLogger(__name__)

ZIP_MAGIC = b'PK'
# Longest prefix first, so a shorter one can't steal its match
CABLE_TYPE = re.compile(
    r'\s*('
    + '|'.join(
        re.escape(prefix)
        for prefix in sorted(CABLE_TYPE_PREFIXES, key=len, reverse=True)
    )
    + r')[-_ ]?(\d+)',
    re.IGNORECASE,
)
_TYPE_LABELS = {p.upper(): label for p, label in CABLE_TYPE_PREFIXES.items()}
# A KML coordinate is lon,lat[,alt]
MIN_COORDINATES = 2
MAX_MARKER_NAME = 255

# lon, lat, name
Marker = tuple[float, float, str]


@dataclass
class Cable:
    folder: str
    name: str
    cable_type: str
    lines: list[list[LonLat]]
    # Filled by engine.analyze()
    length_m: float = 0.0
    unique_length_m: float = 0.0
    no_pole_m: float = 0.0
    # pole index -> distance (m), for the poles near the cable
    near: dict[int, float] = field(default_factory=dict)


def cable_type(name: str) -> str:
    match = CABLE_TYPE.match(name)
    if not match:
        return UNKNOWN_CABLE_TYPE
    label = _TYPE_LABELS[match.group(1).upper()]
    return f'{label}-{int(match.group(2)):02d}'


def excluded_prefix(name: str) -> str | None:
    """The EXCLUDED_CABLE_PREFIXES entry the name starts with, if any."""
    upper = name.strip().upper()
    return next(
        (p for p in EXCLUDED_CABLE_PREFIXES if upper.startswith(p.upper())),
        None,
    )


def kml_bytes(content: bytes) -> bytes:
    """The KML of a KMZ, or the content itself when it is a plain KML."""
    if content[:2] != ZIP_MAGIC:
        return content
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as kmz:
            return _main_kml(kmz)
    except zipfile.BadZipFile:
        raise AnalysisError('Corrupted KMZ file.') from None


def _main_kml(kmz: zipfile.ZipFile) -> bytes:
    kmls = [
        info
        for info in kmz.infolist()
        if info.filename.lower().endswith('.kml')
    ]
    if not kmls:
        raise AnalysisError('The KMZ has no .kml file inside.')
    main = next((info for info in kmls if info.filename == 'doc.kml'), kmls[0])
    if main.file_size > MAX_KML_BYTES:
        raise AnalysisError(
            f'KML too large ({main.file_size / 1e6:.0f} MB uncompressed).'
        )
    return kmz.read(main)


def _tag(element) -> str:
    return element.tag.rsplit('}', 1)[-1]


def _child(element, name: str):
    return next((c for c in element if _tag(c) == name), None)


def _text(element, name: str) -> str:
    child = _child(element, name)
    return (child.text or '').strip() if child is not None else ''


def _lines(placemark) -> list[list[LonLat]]:
    lines = []
    for geometry in placemark.iter():
        if _tag(geometry) != 'LineString':
            continue
        points = []
        for token in _text(geometry, 'coordinates').split():
            values = token.split(',')
            if len(values) >= MIN_COORDINATES:
                points.append((float(values[0]), float(values[1])))
        if points:
            lines.append(points)
    return lines


def _parse(content: bytes):
    try:
        return ET.fromstring(kml_bytes(content))
    except ET.ParseError as error:
        raise AnalysisError(
            f'The file is not a valid KML ({error}).'
        ) from None


def read_markers(content: bytes) -> list[Marker]:
    """The markers (Placemarks with a point) of a KMZ/KML, as (lon, lat,
    name). The description stands in for a missing name.
    """
    markers = []
    for placemark in _parse(content).iter():
        if _tag(placemark) != 'Placemark':
            continue
        name = (_text(placemark, 'name') or _text(placemark, 'description'))[
            :MAX_MARKER_NAME
        ]
        for geometry in placemark.iter():
            if _tag(geometry) != 'Point':
                continue
            coordinates = _text(geometry, 'coordinates')
            values = coordinates.split(',')
            if len(values) < MIN_COORDINATES:
                continue
            try:
                markers.append((float(values[0]), float(values[1]), name))
            except ValueError:
                raise AnalysisError(
                    f"Invalid marker coordinates '{coordinates}'."
                ) from None
    return markers


def read_cables(content: bytes) -> list[Cable]:
    """The cables (Placemarks with lines) of a KMZ/KML, in file order.

    The order matters: where cables overlap, the first one keeps the length.
    """
    root = _parse(content)
    cables = []
    excluded: Counter[str] = Counter()

    def walk(element, folders: list[str]) -> None:
        for child in element:
            tag = _tag(child)
            if tag in {'Document', 'Folder'}:
                walk(child, [*folders, _text(child, 'name')])
            elif tag == 'Placemark':
                name = _text(child, 'name')
                lines = _lines(child)
                if not lines:
                    continue
                if prefix := excluded_prefix(name):
                    excluded[prefix] += 1
                    continue
                # The first level is the document itself
                folder = '/'.join(f for f in folders[1:] if f) or (
                    folders[0] if folders else ''
                )
                cables.append(Cable(folder, name, cable_type(name), lines))

    walk(root, [])
    if excluded:
        logger.info('cables left out by name prefix: %s', dict(excluded))
    return cables
