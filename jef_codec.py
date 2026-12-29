"""Čitanje, transformacija, kombinovanje i snimanje Janome/Elna .jef i .jef+ fajlova.

Koordinatni sistem (potvrđen na pravom .jef+ fajlu iz ELNA.pcapng):
- 1 jedinica = 0.1 mm (10 jedinica = 1 mm)
- Centar rama = (0, 0)
- +X = desno, +Y = GORE (pri prikazu na ekranu Y se obrće)
- Zaglavlje sadrži 5 pravougaonika (bbox + margine za standardne ramove),
  spisak kodova boja i tipova konca (0x0d = Janome Polyester), pa tok bodova
  završen sa 0x80 0x10. Kod .jef+ fajlova iza 0x80 0x10 sledi dodatni
  EmbroideryEditor blok koji se pri čitanju bezbedno preskače.
"""

from __future__ import annotations

import colorsys
import dataclasses
import datetime
import math
import pathlib
import struct
import uuid
from typing import Optional

# Janome / Elna standardna paleta konaca (indeks -> (ime, #RRGGBB))
JANOME_PALETTE: dict[int, tuple[str, str]] = {
    0: ("Nepoznata (crna)", "#1c1e21"),
    1: ("Crna", "#1c1e21"),
    2: ("Bela", "#f2f2ef"),
    3: ("Suncokret", "#f5d423"),
    4: ("Narandžasta", "#f08c3a"),
    5: ("Maslinasto zelena", "#4c7a34"),
    6: ("Zelena", "#0b876e"),
    7: ("Nebesko plava", "#5b9fd6"),
    8: ("Ljubičasta", "#8c3d9c"),
    9: ("Roze", "#ea86b8"),
    10: ("Crvena", "#d92626"),
    11: ("Braon", "#7a4a2a"),
    12: ("Žuta", "#f2e100"),
    13: ("Tamno siva", "#595e66"),
    14: ("Tamno crvena", "#a6172a"),
    15: ("Mornarsko plava", "#1f3266"),
    16: ("Svetlo plava", "#7ec4ea"),
    17: ("Tamno zelena", "#185936"),
    18: ("Zlatna", "#cfa12d"),
    19: ("Svetlo roze", "#f5b8d0"),
    20: ("Breskva", "#f4b08c"),
    21: ("Svetlo ljubičasta", "#b58bd6"),
    22: ("Svetlo zelena", "#78c26d"),
    23: ("Svetlo siva", "#b5bac2"),
    24: ("Bež", "#d9c29c"),
    25: ("Koralna", "#e8685a"),
    26: ("Tirkizna", "#1fa3a8"),
    27: ("Kraljevsko plava", "#2655b5"),
    28: ("Smaragdna", "#0f7a5c"),
    29: ("Bordo", "#781d38"),
    30: ("Sienna", "#a8522d"),
    31: ("Krem", "#efe6c8"),
    32: ("Limun žuta", "#f5ec6b"),
    33: ("Jorgovan", "#a87cc7"),
    34: ("Magenta", "#c92c7a"),
    35: ("Teget", "#182442"),
    36: ("Bronza", "#8f6a34"),
    37: ("Maslina", "#6b7030"),
    38: ("Mint", "#66cfb4"),
    39: ("Čelično plava", "#4d7496"),
    40: ("Srebrna", "#cfd4dc"),
    41: ("Karmin", "#c41e3a"),
    42: ("Indigo", "#38358a"),
    43: ("Boja mesa", "#e6b89c"),
    44: ("Kesten", "#633628"),
    45: ("Šumsko zelena", "#1b4d2e"),
    46: ("Oker", "#cc8f2e"),
    47: ("Petrol", "#1d4e4f"),
    48: ("Šljiva", "#5e2554"),
    49: ("Ciklama", "#d9418a"),
    50: ("Nana", "#41a883"),
    51: ("Cimet", "#9c5938"),
    52: ("Grafit", "#3a3f47"),
    53: ("Terakota", "#c95b3c"),
    54: ("Kaki", "#8c8456"),
    55: ("Lavanda", "#9d96d6"),
    56: ("Ponoćno plava", "#13203b"),
    57: ("Senf", "#c9a422"),
    58: ("Malina", "#b81d52"),
    59: ("Limeta", "#8bc34a"),
    60: ("Golubije siva", "#8e99a8"),
    61: ("Kafa", "#4a3020"),
    62: ("Kobaltno plava", "#1a479e"),
    63: ("Morska pena", "#8cd9cc"),
    64: ("Karamel", "#bf7d3b"),
    65: ("Patlidžan", "#47224d"),
    66: ("Kajsija", "#f5a562"),
    67: ("Borovo zelena", "#235e4a"),
    68: ("Hladno siva", "#6e7885"),
    69: ("Bakar", "#b55d35"),
    70: ("Akvamarin", "#45bfd4"),
    71: ("Tamna čokolada", "#362016"),
    72: ("Šafran", "#e0a512"),
    73: ("Višnja", "#8a162b"),
    74: ("Prljavo roze", "#c98b9b"),
    75: ("Žad", "#388e68"),
    76: ("Pesak", "#cfb892"),
    77: ("Škriljac", "#485261"),
    78: ("Ledeno plava", "#b5d9ed"),
}


@dataclasses.dataclass(frozen=True)
class HoopSpec:
    id: str
    name: str
    width_mm: float
    height_mm: float
    jef_code: int
    description: str = ""

    @property
    def half_w(self) -> float:
        return self.width_mm / 2.0

    @property
    def half_h(self) -> float:
        return self.height_mm / 2.0


# Ramovi za Elna eXpressive 830 (+ standardni JEF formati)
HOOPS: list[HoopSpec] = [
    HoopSpec("RE28b", "RE28b (200 × 280 mm)", 200.0, 280.0, 4, "Najveći ram za Elna 830"),
    HoopSpec("SQ20b", "SQ20b (200 × 200 mm)", 200.0, 200.0, 3, "Veliki kvadratni ram"),
    HoopSpec("RE20b", "RE20b (140 × 200 mm)", 140.0, 200.0, 2, "Standardni pravougaoni ram"),
    HoopSpec("SQ14b", "SQ14b (140 × 140 mm)", 140.0, 140.0, 0, "Srednji kvadratni ram"),
    HoopSpec("STD110", "110 × 110 mm", 110.0, 110.0, 0, "Klasični kvadratni ram"),
    HoopSpec("RE10b", "RE10b / FA10 (100 × 40 mm)", 100.0, 40.0, 1, "Mali ram (rukavi / džepovi)"),
    HoopSpec("MINI50", "50 × 50 mm", 50.0, 50.0, 1, "Mini ram"),
]

DEFAULT_HOOP_ID = "RE28b"


def get_hoop(hoop_id: str) -> HoopSpec:
    for h in HOOPS:
        if h.id == hoop_id:
            return h
    return HOOPS[0]


def palette_color_hex(index: int) -> str:
    if index in JANOME_PALETTE:
        return JANOME_PALETTE[index][1]
    hue = (index * 47) % 360
    r, g, b = colorsys.hsv_to_rgb(hue / 360.0, 0.72, 0.78)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def palette_color_name(index: int) -> str:
    if index in JANOME_PALETTE:
        return JANOME_PALETTE[index][0]
    return f"Konac #{index}"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return (28, 30, 33)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def nearest_janome_index(hex_color: str) -> int:
    r0, g0, b0 = hex_to_rgb(hex_color)
    best_idx = 1
    best_dist = 10**9
    for idx in range(1, 79):
        r1, g1, b1 = hex_to_rgb(JANOME_PALETTE[idx][1])
        dist = (r0 - r1) ** 2 + (g0 - g1) ** 2 + (b0 - b1) ** 2
        if dist < best_dist:
            best_dist = dist
            best_idx = idx
    return best_idx


@dataclasses.dataclass
class ColorBlock:
    """Jedna promena boje unutar dizajna. Koordinate su u 0.1 mm (+Y = gore)."""
    color_index: int
    thread_type: int
    rgb_hex: str
    commands: list[tuple[str, float, float]] = dataclasses.field(default_factory=list)

    @property
    def stitch_count(self) -> int:
        return sum(1 for k, _, _ in self.commands if k == "stitch")

    @property
    def jump_count(self) -> int:
        return sum(1 for k, _, _ in self.commands if k == "jump")


@dataclasses.dataclass
class DesignData:
    source_name: str
    source_ext: str
    source_bytes: bytes
    blocks: list[ColorBlock]
    file_date: str = ""
    hoop_code: int = 0

    @property
    def stitch_count(self) -> int:
        return sum(b.stitch_count for b in self.blocks)

    @property
    def jump_count(self) -> int:
        return sum(b.jump_count for b in self.blocks)

    @property
    def color_count(self) -> int:
        return len(self.blocks)

    def raw_bounds(self) -> tuple[float, float, float, float]:
        """Vraća (min_x, min_y, max_x, max_y) u 0.1 mm nad stvarnim bodovima."""
        xs: list[float] = []
        ys: list[float] = []
        for blk in self.blocks:
            for kind, x, y in blk.commands:
                if kind == "stitch":
                    xs.append(x)
                    ys.append(y)
        if not xs:
            for blk in self.blocks:
                for _kind, x, y in blk.commands:
                    xs.append(x)
                    ys.append(y)
        if not xs:
            return (0.0, 0.0, 0.0, 0.0)
        return (min(xs), min(ys), max(xs), max(ys))


@dataclasses.dataclass
class DesignLayer:
    """Sloj (instanca dizajna) na ramu sa nedestruktivnim transformacijama."""
    layer_id: str
    name: str
    data: DesignData
    pos_x_mm: float = 0.0
    pos_y_mm: float = 0.0
    angle_deg: float = 0.0
    flip_h: bool = False
    flip_v: bool = False
    scale_pct: float = 100.0
    visible: bool = True
    color_overrides: dict[int, tuple[int, str]] = dataclasses.field(default_factory=dict)

    def is_unmodified_transform(self) -> bool:
        min_x, min_y, max_x, max_y = self.data.raw_bounds()
        orig_cx_mm = ((min_x + max_x) / 2.0) / 10.0
        orig_cy_mm = ((min_y + max_y) / 2.0) / 10.0
        return (
            abs(self.pos_x_mm - orig_cx_mm) <= 0.06
            and abs(self.pos_y_mm - orig_cy_mm) <= 0.06
            and abs(self.angle_deg % 360.0) < 0.05
            and not self.flip_h
            and not self.flip_v
            and abs(self.scale_pct - 100.0) < 0.05
            and not self.color_overrides
        )

    def clone_state(self) -> dict:
        return {
            "layer_id": self.layer_id,
            "name": self.name,
            "data": self.data,
            "pos_x_mm": self.pos_x_mm,
            "pos_y_mm": self.pos_y_mm,
            "angle_deg": self.angle_deg,
            "flip_h": self.flip_h,
            "flip_v": self.flip_v,
            "scale_pct": self.scale_pct,
            "visible": self.visible,
            "color_overrides": dict(self.color_overrides),
        }

    @classmethod
    def from_state(cls, st: dict) -> "DesignLayer":
        return cls(
            layer_id=st["layer_id"],
            name=st["name"],
            data=st["data"],
            pos_x_mm=st["pos_x_mm"],
            pos_y_mm=st["pos_y_mm"],
            angle_deg=st["angle_deg"],
            flip_h=st["flip_h"],
            flip_v=st["flip_v"],
            scale_pct=st["scale_pct"],
            visible=st["visible"],
            color_overrides=dict(st["color_overrides"]),
        )

    def transform_blocks(self) -> list[ColorBlock]:
        """Primeni ogledalo, skalu, rotaciju i translaciju oko centra sirovog dizajna."""
        min_x, min_y, max_x, max_y = self.data.raw_bounds()
        cx = (min_x + max_x) / 2.0
        cy = (min_y + max_y) / 2.0

        s = self.scale_pct / 100.0
        rad = math.radians(self.angle_deg)
        # Pozitivan ugao = rotacija u smeru kazaljke na satu na ekranu (+Y dole => -rad u JEF)
        cos_a = math.cos(-rad)
        sin_a = math.sin(-rad)
        tx = self.pos_x_mm * 10.0
        ty = self.pos_y_mm * 10.0
        fh = -1.0 if self.flip_h else 1.0
        fv = -1.0 if self.flip_v else 1.0

        out: list[ColorBlock] = []
        for idx, blk in enumerate(self.data.blocks):
            if idx in self.color_overrides:
                c_idx, c_hex = self.color_overrides[idx]
            else:
                c_idx, c_hex = blk.color_index, blk.rgb_hex
            new_cmds: list[tuple[str, float, float]] = []
            for kind, x, y in blk.commands:
                lx = (x - cx) * fh * s
                ly = (y - cy) * fv * s
                rx = lx * cos_a - ly * sin_a + tx
                ry = lx * sin_a + ly * cos_a + ty
                new_cmds.append((kind, rx, ry))
            out.append(ColorBlock(c_idx, blk.thread_type, c_hex, new_cmds))
        return out

    def bounds_mm(self) -> tuple[float, float, float, float]:
        """Vraća (min_x, min_y, max_x, max_y) u mm u koordinatama rama (+Y gore)."""
        blocks = self.transform_blocks()
        xs: list[float] = []
        ys: list[float] = []
        for blk in blocks:
            for kind, x, y in blk.commands:
                if kind == "stitch":
                    xs.append(x)
                    ys.append(y)
        if not xs:
            for blk in blocks:
                for _kind, x, y in blk.commands:
                    xs.append(x)
                    ys.append(y)
        if not xs:
            return (self.pos_x_mm, self.pos_y_mm, self.pos_x_mm, self.pos_y_mm)
        return (min(xs) / 10.0, min(ys) / 10.0, max(xs) / 10.0, max(ys) / 10.0)


def _s8(val: int) -> int:
    return val - 256 if val >= 128 else val


def parse_jef_bytes(raw: bytes, source_name: str = "dizajn.jef") -> DesignData:
    """Čita .jef ili .jef+ fajl u strukturisan DesignData objekat."""
    if len(raw) < 120:
        raise ValueError(f"Fajl '{source_name}' je premali da bi bio validan .jef/.jef+ ({len(raw)} B).")

    stitch_offset, _flags = struct.unpack_from("<II", raw, 0x00)
    if stitch_offset < 116 or stitch_offset >= len(raw):
        raise ValueError(f"Neispravan početak bodova u zaglavlju (offset {stitch_offset}).")

    ts_raw = raw[0x08:0x16]
    file_date = ""
    if len(ts_raw) == 14 and ts_raw.isdigit():
        ts = ts_raw.decode("ascii")
        y, mo, d, h, mi = ts[0:4], ts[4:6], ts[6:8], ts[8:10], ts[10:12]
        if 1990 <= int(y) <= 2100 and 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
            file_date = f"{d}.{mo}.{y}. {h}:{mi}"

    num_colors, _point_count, hoop_code = struct.unpack_from("<III", raw, 0x18)
    if num_colors < 1 or num_colors > 256:
        raise ValueError(f"Neočekivan broj boja u zaglavlju: {num_colors}.")

    color_table_end = 0x74 + 8 * num_colors
    if color_table_end > len(raw):
        raise ValueError("Zaglavlje fajla je skraćeno (nedostaje tabela boja).")

    color_indices = list(struct.unpack_from(f"<{num_colors}I", raw, 0x74))
    thread_types = list(struct.unpack_from(f"<{num_colors}I", raw, 0x74 + 4 * num_colors))

    blocks: list[ColorBlock] = []
    current_color = 0

    def ensure_block(idx: int) -> ColorBlock:
        while len(blocks) <= idx:
            i = len(blocks)
            ci = color_indices[i] if i < len(color_indices) else 1
            tt = thread_types[i] if i < len(thread_types) else 13
            blocks.append(ColorBlock(ci, tt, palette_color_hex(ci)))
        return blocks[idx]

    cur_blk = ensure_block(0)

    p = stitch_offset
    x = 0.0
    y = 0.0
    n = len(raw)

    while p + 1 < n:
        b0 = raw[p]
        b1 = raw[p + 1]
        p += 2
        if b0 == 0x80:
            if b1 == 0x10:
                break
            if b1 == 0x01:
                # Standardni 4-bajtni JEF zapis je 80 01 00 00; ako odmah sledi 80 01/02/10, bio je 2-bajtni
                if p + 1 < n and not (raw[p] == 0x80 and raw[p + 1] in (0x01, 0x02, 0x10)):
                    p += 2
                current_color += 1
                cur_blk = ensure_block(current_color)
                continue
            if b1 == 0x02:
                if p + 1 >= n:
                    break
                dx = _s8(raw[p])
                dy = _s8(raw[p + 1])
                p += 2
                x += dx
                y += dy
                cur_blk.commands.append(("jump", x, y))
                continue
            # Drugi eventualni 4-bajtni escape kod (npr. trim/stop) — preskoči argument
            if p + 1 < n and not (raw[p] == 0x80 and raw[p + 1] in (0x01, 0x02, 0x10)):
                p += 2
            continue
        else:
            dx = _s8(b0)
            dy = _s8(b1)
            x += dx
            y += dy
            cur_blk.commands.append(("stitch", x, y))

    non_empty = [b for b in blocks if any(k == "stitch" for k, _, _ in b.commands)]
    if non_empty:
        blocks = non_empty
    elif not blocks:
        blocks = [ColorBlock(1, 13, palette_color_hex(1))]

    ext = ".jef+" if source_name.lower().endswith(".jef+") else ".jef"
    return DesignData(
        source_name=source_name,
        source_ext=ext,
        source_bytes=raw,
        blocks=blocks,
        file_date=file_date,
        hoop_code=hoop_code,
    )


def load_jef_file(path: str | pathlib.Path) -> DesignLayer:
    p = pathlib.Path(path)
    raw = p.read_bytes()
    data = parse_jef_bytes(raw, p.name)
    min_x, min_y, max_x, max_y = data.raw_bounds()
    cx_mm = round(((min_x + max_x) / 2.0) / 10.0, 2)
    cy_mm = round(((min_y + max_y) / 2.0) / 10.0, 2)
    return DesignLayer(
        layer_id=uuid.uuid4().hex[:10],
        name=p.stem,
        data=data,
        pos_x_mm=cx_mm,
        pos_y_mm=cy_mm,
    )


def duplicate_layer(layer: DesignLayer, offset_mm: float = 10.0) -> DesignLayer:
    return DesignLayer(
        layer_id=uuid.uuid4().hex[:10],
        name=f"{layer.name} (kopija)",
        data=layer.data,
        pos_x_mm=round(layer.pos_x_mm + offset_mm, 1),
        pos_y_mm=round(layer.pos_y_mm - offset_mm, 1),
        angle_deg=layer.angle_deg,
        flip_h=layer.flip_h,
        flip_v=layer.flip_v,
        scale_pct=layer.scale_pct,
        visible=True,
        color_overrides=dict(layer.color_overrides),
    )


def _encode_step(buf: bytearray, kind: str, dx: int, dy: int) -> None:
    """Upisuje pomeraj (dx, dy) deleći ga na korake unutar [-127, 127] (nikad -128 / 0x80!)."""
    if dx == 0 and dy == 0 and kind == "jump":
        return
    steps = max(
        1,
        math.ceil(abs(dx) / 127.0),
        math.ceil(abs(dy) / 127.0),
    )
    acc_x = 0
    acc_y = 0
    for i in range(1, steps + 1):
        nx = int(round(dx * i / steps))
        ny = int(round(dy * i / steps))
        sx = max(-127, min(127, nx - acc_x))
        sy = max(-127, min(127, ny - acc_y))
        acc_x += sx
        acc_y += sy
        if kind == "jump":
            buf.extend((0x80, 0x02, sx & 0xFF, sy & 0xFF))
        else:
            buf.extend((sx & 0xFF, sy & 0xFF))


def _hoop_rect(half_w: int, half_h: int, min_x: int, min_y: int, max_x: int, max_y: int) -> tuple[int, int, int, int]:
    lm = half_w + min_x
    tm = half_h - max_y
    rm = half_w - max_x
    bm = half_h + min_y
    if lm < 0 or tm < 0 or rm < 0 or bm < 0:
        return (-1, -1, -1, -1)
    return (lm, tm, rm, bm)


def choose_best_hoop(min_x_mm: float, min_y_mm: float, max_x_mm: float, max_y_mm: float) -> HoopSpec:
    """Bira najmanji ram za Elna 830 u koji zadati bounding box potpuno staje."""
    candidates = sorted(HOOPS, key=lambda h: h.width_mm * h.height_mm)
    for h in candidates:
        if (
            min_x_mm >= -h.half_w
            and max_x_mm <= h.half_w
            and min_y_mm >= -h.half_h
            and max_y_mm <= h.half_h
        ):
            return h
    return HOOPS[0]


def combined_bounds_mm(layers: list[DesignLayer]) -> Optional[tuple[float, float, float, float]]:
    vis = [ly for ly in layers if ly.visible]
    if not vis:
        return None
    b_list = [ly.bounds_mm() for ly in vis]
    return (
        min(b[0] for b in b_list),
        min(b[1] for b in b_list),
        max(b[2] for b in b_list),
        max(b[3] for b in b_list),
    )


def export_jef_bytes(layers: list[DesignLayer], hoop: Optional[HoopSpec] = None) -> bytes:
    """Spaja sve vidljive slojeve u standardan, čist Janome/Elna .jef fajl."""
    active_blocks: list[ColorBlock] = []
    for layer in layers:
        if not layer.visible:
            continue
        for blk in layer.transform_blocks():
            if any(k == "stitch" for k, _, _ in blk.commands):
                active_blocks.append(blk)

    if not active_blocks:
        raise ValueError("Nema vidljivih bodova za izvoz.")

    color_indices: list[int] = []
    thread_types: list[int] = []
    stitch_buf = bytearray()

    cur_x = 0
    cur_y = 0
    min_x = 10**9
    max_x = -10**9
    min_y = 10**9
    max_y = -10**9

    for b_idx, blk in enumerate(active_blocks):
        if b_idx > 0:
            stitch_buf.extend((0x80, 0x01, 0x00, 0x00))
        color_indices.append(max(0, int(blk.color_index)))
        thread_types.append(int(blk.thread_type or 13))

        first_stitch_seen = False
        pending_jump: Optional[tuple[int, int]] = None
        for kind, fx, fy in blk.commands:
            tx = int(round(fx))
            ty = int(round(fy))
            if kind == "jump":
                if first_stitch_seen:
                    pending_jump = (tx, ty)
                continue

            if not first_stitch_seen:
                dx, dy = tx - cur_x, ty - cur_y
                if dx != 0 or dy != 0:
                    _encode_step(stitch_buf, "jump", dx, dy)
                    cur_x, cur_y = tx, ty
                first_stitch_seen = True
                pending_jump = None
            elif pending_jump is not None:
                jx, jy = pending_jump
                if jx != cur_x or jy != cur_y:
                    _encode_step(stitch_buf, "jump", jx - cur_x, jy - cur_y)
                    cur_x, cur_y = jx, jy
                pending_jump = None

            dx, dy = tx - cur_x, ty - cur_y
            _encode_step(stitch_buf, "stitch", dx, dy)
            cur_x, cur_y = tx, ty
            if cur_x < min_x:
                min_x = cur_x
            if cur_x > max_x:
                max_x = cur_x
            if cur_y < min_y:
                min_y = cur_y
            if cur_y > max_y:
                max_y = cur_y

    stitch_buf.extend((0x80, 0x10))

    if min_x > max_x:
        min_x = max_x = min_y = max_y = 0

    num_colors = len(color_indices)
    stitch_offset = 0x74 + 8 * num_colors
    point_count = len(stitch_buf) // 2

    if hoop is not None:
        hoop_code = hoop.jef_code
    else:
        hoop_code = choose_best_hoop(min_x / 10.0, min_y / 10.0, max_x / 10.0, max_y / 10.0).jef_code

    now_str = datetime.datetime.now().strftime("%Y%m%d%H%M%S").encode("ascii")

    hdr = bytearray()
    hdr.extend(struct.pack("<II", stitch_offset, 1))
    hdr.extend(now_str)
    hdr.extend(b"\x00\x00")
    hdr.extend(struct.pack("<III", num_colors, point_count, hoop_code))

    # rect[0]: rastojanja od centra rama (bez negativnih brojeva radi kompatibilnosti)
    r0_l = max(0, -min_x)
    r0_t = max(0, max_y)
    r0_r = max(0, max_x)
    r0_b = max(0, -min_y)
    hdr.extend(struct.pack("<iiii", r0_l, r0_t, r0_r, r0_b))

    # rect[1..4]: margine za 110x110, 50x50, 140x200, 140x200 (isti raspored kao u ELNA.pcapng)
    for hw, hh in ((550, 550), (250, 250), (700, 1000), (700, 1000)):
        hdr.extend(struct.pack("<iiii", *_hoop_rect(hw, hh, min_x, min_y, max_x, max_y)))

    for ci in color_indices:
        hdr.extend(struct.pack("<I", ci))
    for tt in thread_types:
        hdr.extend(struct.pack("<I", tt))

    return bytes(hdr) + bytes(stitch_buf)
