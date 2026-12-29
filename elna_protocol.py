"""USB protokol, pregled .jef/.jef+ zaglavlja i CLI za Elna eXpressive 830.

Potvrđeno iz USBPcap snimka (ELNA.pcapng):
- VID:PID = 0x0a77:0x0007 (Vendor-Specific klasa 0xff/0x00/0xff, config 1, interface 0)
- Bulk OUT endpoint: 0x01 (512 B blokovi), Bulk IN endpoint: 0x82 (512 B, ne koristi se pri slanju)
- Kontrolni paketi: bmRequestType=0xC3 (Vendor IN), wLength=8
- Putanja fajla ima dve vodeće obrnute kose crte: \\EMB\IME.jef+\0
  (npr. \\EMB\AAA.jef+\0 = 5c 5c 45 4d 42 5c 41 41 41 2e 6a 65 66 2b 00 = 15 B = 0x0f)
- Veličina fajla se šalje kao 16-bitni wValue u komandi 0x0A (trenutni bezbedni limit: 65.535 B)
"""

from __future__ import annotations

import argparse
import ctypes.util
import pathlib
import re
import struct
import sys
import time
from typing import Callable, Optional

VID = 0x0A77
PID = 0x0007
EP_OUT = 0x01
BM_REQ_IN = 0xC3
BLOCK_SIZE = 512
MAX_FILE_SIZE = 65535
REMOTE_DIR_PREFIX = "\\\\EMB\\"  # Tacno 6 znakova: \\EMB\

SERBIAN_TRANSLIT = str.maketrans(
    {
        "č": "c", "Č": "C",
        "ć": "c", "Ć": "C",
        "đ": "dj", "Đ": "Dj",
        "š": "s", "Š": "S",
        "ž": "z", "Ž": "Z",
    }
)

ProgressCallback = Optional[Callable[[str, int, str], None]]
LogCallback = Optional[Callable[[str], None]]


def sanitize_filename(name: str) -> str:
    """Pretvara naziv fajla u bezbedan ASCII oblik za mašinu, čuvajući .jef/.jef+ ekstenziju."""
    cleaned = name.strip().replace("\\", "/").split("/")[-1]
    cleaned = cleaned.translate(SERBIAN_TRANSLIT)

    lower = cleaned.lower()
    if lower.endswith(".jef+"):
        stem, ext = cleaned[:-5], ".jef+"
    elif lower.endswith(".jef"):
        stem, ext = cleaned[:-4], ".jef"
    else:
        p = pathlib.PurePosixPath(cleaned)
        stem, ext = p.stem, p.suffix

    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("._-")
    if not stem:
        stem = "DIZAJN"
    if not ext:
        ext = ".jef+"
    return f"{stem}{ext}"


def build_remote_path_bytes(remote_name: str) -> tuple[str, bytes]:
    """Vraća (putanja_teksta, bajtovi_sa_null_terminatorom).

    Primer: 'AAA.jef+' -> ('\\\\EMB\\AAA.jef+', b'\\\\EMB\\AAA.jef+\\x00') -> 15 bajtova (0x0f).
    """
    cleaned = re.sub(r"^[\\]+(?:EMB[\\]+)?", "", remote_name.strip(), flags=re.IGNORECASE)
    if not cleaned:
        raise ValueError("Ime fajla za mašinu ne sme biti prazno.")
    if "/" in cleaned or "\\" in cleaned:
        raise ValueError("Ime fajla ne sme sadržati kose crte (/ ili \\).")

    remote_path = f"{REMOTE_DIR_PREFIX}{cleaned}"
    try:
        raw = remote_path.encode("ascii") + b"\x00"
    except UnicodeEncodeError as exc:
        raise ValueError(
            f"Naziv '{remote_name}' sadrži nedozvoljene karaktere (koristi samo engleska slova, brojeve, _ i -)."
        ) from exc

    if len(raw) > 255:
        raise ValueError("Putanja fajla na mašini je predugačka (maksimalno 254 znaka).")
    return remote_path, raw


def inspect_jef_header(raw_data: bytes) -> dict:
    """Bezbedno čita osnovne metapodatke iz .jef / .jef+ zaglavlja bez rizika od pada."""
    info: dict = {}
    if len(raw_data) < 52:
        return info

    try:
        data_offset = struct.unpack_from("<I", raw_data, 0x00)[0]
        if 116 <= data_offset < len(raw_data):
            info["data_offset"] = data_offset

        ts_raw = raw_data[0x08:0x16]
        if len(ts_raw) == 14 and ts_raw.isdigit():
            ts = ts_raw.decode("ascii")
            y, mo, d, h, mi = ts[0:4], ts[4:6], ts[6:8], ts[8:10], ts[10:12]
            if 1990 <= int(y) <= 2100 and 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
                info["date"] = f"{d}.{mo}.{y}. {h}:{mi}"

        colors, points = struct.unpack_from("<II", raw_data, 0x18)
        if 1 <= colors <= 256:
            info["colors"] = colors
        if 1 <= points <= 5_000_000:
            info["points"] = points

        left, top, right, bottom = struct.unpack_from("<IIII", raw_data, 0x24)
        w_mm = (left + right) / 10.0
        h_mm = (top + bottom) / 10.0
        if 0.5 <= w_mm <= 450.0 and 0.5 <= h_mm <= 450.0:
            info["width_mm"] = round(w_mm, 1)
            info["height_mm"] = round(h_mm, 1)
    except Exception:  # noqa: BLE001
        return info

    return info


def pad512(data: bytes) -> bytes:
    rem = len(data) % BLOCK_SIZE
    return data if rem == 0 else data + b"\x00" * (BLOCK_SIZE - rem)


def _find_libusb_backend():
    """Pronalazi libusb-1.0 unutar PyInstaller .app paketa ili preko Homebrew-a (Apple Silicon / Intel)."""
    import usb.backend.libusb1 as libusb1

    candidates: list[str] = []

    dylib_names = ("libusb-1.0.dylib", "libusb-1.0.0.dylib")

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mp = pathlib.Path(meipass)
        for name in dylib_names:
            candidates.append(str(mp / name))
            candidates.append(str(mp / "lib" / name))

    exe_dir = pathlib.Path(sys.executable).resolve().parent
    for name in dylib_names:
        candidates.append(str(exe_dir.parent / "Frameworks" / name))
        candidates.append(str(exe_dir / name))

    candidates.extend(
        [
            "/opt/homebrew/opt/libusb/lib/libusb-1.0.dylib",
            "/opt/homebrew/lib/libusb-1.0.dylib",
            "/usr/local/opt/libusb/lib/libusb-1.0.dylib",
            "/usr/local/lib/libusb-1.0.dylib",
            "/opt/local/lib/libusb-1.0.dylib",
        ]
    )

    for path in candidates:
        if pathlib.Path(path).exists():
            backend = libusb1.get_backend(find_library=lambda _name, p=path: p)
            if backend is not None:
                return backend

    found = ctypes.util.find_library("usb-1.0") or ctypes.util.find_library("libusb-1.0")
    if found:
        backend = libusb1.get_backend(find_library=lambda _name, p=found: p)
        if backend is not None:
            return backend

    return libusb1.get_backend()


def _import_usb():
    try:
        import usb.core
        import usb.util
    except ImportError as exc:
        raise RuntimeError(
            "Nedostaje modul 'pyusb'. Ponovo napravi aplikaciju pomoću build_mac_app.py "
            "ili instaliraj: pip install pyusb"
        ) from exc
    return usb.core, usb.util


def list_usb_devices_brief() -> list[str]:
    """Vraća kratak spisak VID:PID povezanih USB uređaja radi dijagnostike."""
    items: list[str] = []
    try:
        usb_core, _ = _import_usb()
        backend = _find_libusb_backend()
        if backend is None:
            return items
        for dev in usb_core.find(find_all=True, backend=backend) or []:
            try:
                items.append(f"{dev.idVendor:04x}:{dev.idProduct:04x}")
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return []
    return sorted(set(items))


def open_machine():
    usb_core, usb_util = _import_usb()
    backend = _find_libusb_backend()
    if backend is None:
        raise RuntimeError(
            "Nije pronađen 'libusb'. Na Mac-u pokreni u Terminalu: brew install libusb"
        )

    dev = usb_core.find(idVendor=VID, idProduct=PID, backend=backend)
    if dev is None:
        found = list_usb_devices_brief()
        extra = f" (viđeni USB uređaji: {', '.join(found[:8])})" if found else ""
        raise ConnectionError(
            "Elna eXpressive 830 (0a77:0007) nije pronađena. "
            "Proveri USB kabl/adapter i da li je mašina uključena." + extra
        )

    try:
        if dev.is_kernel_driver_active(0):
            dev.detach_kernel_driver(0)
    except (NotImplementedError, usb_core.USBError):
        pass

    try:
        cfg = dev.get_active_configuration()
        if cfg.bConfigurationValue != 1:
            dev.set_configuration(1)
    except usb_core.USBError:
        dev.set_configuration(1)

    try:
        usb_util.claim_interface(dev, 0)
    except usb_core.USBError as exc:
        raise RuntimeError(
            f"USB interfejs mašine je zauzet ili nemaš dozvolu ({exc}). "
            "Zatvori CrossOver/EmbroideryEditor ako rade u pozadini, pa pokušaj ponovo."
        ) from exc

    return dev, usb_util


def _emit_log(line: str, log: Optional[list[str]], on_log: LogCallback) -> None:
    if log is not None:
        log.append(line)
    if on_log is not None:
        on_log(line)


def _ctrl(
    dev,
    req: int,
    val: int = 0,
    idx: int = 0,
    label: str = "",
    log: Optional[list[str]] = None,
    on_log: LogCallback = None,
) -> bytes:
    resp = bytes(dev.ctrl_transfer(BM_REQ_IN, req, val, idx, 8, timeout=5000))
    line = f"[CTRL {label:10s}] req=0x{req:02x} val=0x{val:04x} idx=0x{idx:04x} -> {resp.hex(' ')}"
    _emit_log(line, log, on_log)
    return resp


def _bulk_out(
    dev,
    payload: bytes,
    label: str = "",
    log: Optional[list[str]] = None,
    on_log: LogCallback = None,
    on_chunk: Optional[Callable[[int, int], None]] = None,
) -> None:
    total = 0
    total_len = len(payload)
    blocks = max(1, total_len // BLOCK_SIZE)
    for i in range(0, total_len, BLOCK_SIZE):
        chunk = payload[i : i + BLOCK_SIZE]
        sent = dev.write(EP_OUT, chunk, timeout=10000)
        total += sent
        if on_chunk is not None:
            on_chunk(total, total_len)
    line = f"[BULK {label:10s}] poslato {total} B ({blocks} x {BLOCK_SIZE} B)"
    _emit_log(line, log, on_log)


def _check_ack(resp: bytes, step: str, expected_b0: int = 0x01) -> None:
    if len(resp) < 2 or resp[0] != expected_b0:
        raise RuntimeError(
            f"Neočekivan odgovor mašine na koraku {step}: {resp.hex(' ')} "
            f"(očekivano 0x{expected_b0:02x} na prvom bajtu)."
        )


def _poll_ready(
    dev,
    timeout_s: float = 30.0,
    log: Optional[list[str]] = None,
    on_log: LogCallback = None,
    on_progress: ProgressCallback = None,
    stage: str = "poll",
    pct: int = 50,
    initial_delay_s: float = 0.25,
    poll_interval_s: float = 0.25,
) -> bytes:
    if initial_delay_s > 0:
        time.sleep(initial_delay_s)
    deadline = time.monotonic() + timeout_s
    polls = 0
    while time.monotonic() < deadline:
        resp = _ctrl(dev, 0x02, 0x0001, 0x0000, "POLL", log, on_log)
        polls += 1
        if resp[0] == 0x01:
            return resp
        if resp[0] in (0x00, 0x02):
            if on_progress and polls % 2 == 1:
                on_progress(stage, pct, "Mašina upisuje podatke...")
            time.sleep(poll_interval_s)
            continue
        if resp[0] == 0x66:
            raise RuntimeError(
                f"Mašina je vratila kod 0x66 ({resp.hex(' ')}). "
                "Taj kod nije viđen u malom Windows snimku; kod većih fajlova (~50 KB+) obično "
                "znači zauzetu/punu memoriju ili drugačiji način slanja većeg fajla. "
                "Ugasi/upali mašinu, proveri slobodnu memoriju ili probaj manji fajl."
            )
        raise RuntimeError(f"Neočekivan status mašine tokom čekanja: {resp.hex(' ')}")
    raise TimeoutError("Mašina nije potvrdila spremnost u predviđenom roku.")


def _run_transfer(
    dev,
    raw_data: bytes,
    remote_name: str,
    on_progress: ProgressCallback = None,
    on_log: LogCallback = None,
    log: Optional[list[str]] = None,
) -> dict:
    if log is None:
        log = []

    def emit(stage: str, pct: int, msg: str) -> None:
        if on_progress:
            on_progress(stage, pct, msg)

    size = len(raw_data)
    if size == 0:
        raise ValueError("Fajl je prazan (0 B).")
    if size > MAX_FILE_SIZE:
        raise ValueError(
            f"Fajl ima {size:,} B (preko trenutnog bezbednog limita od {MAX_FILE_SIZE:,} B). "
            "Za veće fajlove je potreban još jedan Wireshark snimak prenosa preko 65 KB."
        )

    remote_path, path_bytes = build_remote_path_bytes(remote_name)
    padded_path = pad512(path_bytes)
    padded_file = pad512(raw_data)

    emit("status", 5, "Proveravam status mašine...")
    _ctrl(dev, 0x15, 0x0000, 0x0000, "STATUS", log, on_log)

    emit("prep", 15, "Pripremam prenos...")
    _ctrl(dev, 0x02, 0x0003, 0x0000, "PREP_3", log, on_log)
    _ctrl(dev, 0x02, 0x0004, 0x0000, "PREP_4", log, on_log)

    is_dry = isinstance(dev, _DryRunDevice)
    poll_d = 0.01 if is_dry else 0.25
    poll_i = 0.02 if is_dry else 0.25
    session_opened = False

    try:
        emit("open", 25, f"Otvaram {remote_path}...")
        resp = _ctrl(dev, 0x09, 0x0001, len(path_bytes), "OPEN", log, on_log)
        _check_ack(resp, "OPEN", 0x01)
        session_opened = True
        _bulk_out(dev, padded_path, "OPEN_PATH", log, on_log)
        _poll_ready(
            dev, timeout_s=30.0, log=log, on_log=on_log, on_progress=on_progress,
            stage="open", pct=32, initial_delay_s=poll_d, poll_interval_s=poll_i,
        )

        emit("write", 40, f"Šaljem fajl ({size:,} B)...")
        resp = _ctrl(dev, 0x0A, size, 0x0000, "WRITE_CMD", log, on_log)
        _check_ack(resp, "WRITE_CMD", 0x01)

        def chunk_cb(done: int, total: int) -> None:
            p = 40 + int(30 * (done / max(1, total)))
            emit("write", p, f"Šaljem podatke ({done:,} / {total:,} B)...")

        _bulk_out(dev, padded_file, "FILE_DATA", log, on_log, on_chunk=chunk_cb)
        emit("wait", 75, "Čekam da mašina upiše dizajn...")
        _poll_ready(
            dev, timeout_s=60.0, log=log, on_log=on_log, on_progress=on_progress,
            stage="wait", pct=80, initial_delay_s=poll_d, poll_interval_s=poll_i,
        )

        _ctrl(dev, 0x15, 0x0000, 0x0000, "STATUS_MID", log, on_log)

        emit("commit", 86, "Potvrđujem fajl na mašini...")
        resp = _ctrl(dev, 0x0D, 0x0001, len(path_bytes), "COMMIT", log, on_log)
        _check_ack(resp, "COMMIT", 0x01)
        _bulk_out(dev, padded_path, "COMMIT_PATH", log, on_log)
        _poll_ready(
            dev, timeout_s=30.0, log=log, on_log=on_log, on_progress=on_progress,
            stage="commit", pct=91, initial_delay_s=poll_d, poll_interval_s=poll_i,
        )

        emit("close", 95, "Zatvaram sesiju...")
        resp = _ctrl(dev, 0x10, 0x0000, 0x0000, "CLOSE", log, on_log)
        _check_ack(resp, "CLOSE", 0x01)
        session_opened = False
        _poll_ready(
            dev, timeout_s=30.0, log=log, on_log=on_log, on_progress=on_progress,
            stage="close", pct=97, initial_delay_s=poll_d, poll_interval_s=poll_i,
        )
        _ctrl(dev, 0x15, 0x0000, 0x0000, "STATUS_END", log, on_log)
    except Exception:
        if session_opened and not is_dry:
            try:
                _emit_log("[CLEANUP] Pokušavam zatvaranje sesije (0x10) posle greške...", log, on_log)
                _ctrl(dev, 0x10, 0x0000, 0x0000, "CLOSE_ERR", log, on_log)
            except Exception:  # noqa: BLE001
                pass
        raise

    emit("done", 100, f"Uspešno poslato: {remote_path}")
    return {
        "remote_path": remote_path,
        "file_size": size,
        "padded_size": len(padded_file),
        "blocks": len(padded_file) // BLOCK_SIZE,
        "path_len": len(path_bytes),
        "log": log,
    }


def probe_machine(on_log: LogCallback = None) -> dict:
    """Proverava USB vezu i vraća status mašine bez ikakvog upisa."""
    log: list[str] = []
    dev, usb_util = open_machine()
    try:
        resp = _ctrl(dev, 0x15, 0x0000, 0x0000, "STATUS", log, on_log)
        return {
            "connected": True,
            "vid_pid": f"{VID:04x}:{PID:04x}",
            "status_hex": resp.hex(" "),
            "log": log,
        }
    finally:
        usb_util.release_interface(dev, 0)
        usb_util.dispose_resources(dev)


class _DryRunDevice:
    """Simulirani USB uređaj za bezbedno testiranje toka i interfejsa bez mašine."""

    def __init__(self) -> None:
        self._busy_left = 0

    def ctrl_transfer(self, bm_req: int, req: int, val: int, idx: int, length: int, timeout: int = 5000) -> bytes:
        assert bm_req == BM_REQ_IN and length == 8
        time.sleep(0.04)
        if req == 0x15:
            return bytes([0x00, 0x15, 0x02, 0, 0, 0, 0, 0])
        if req == 0x02 and val in (3, 4):
            return bytes([0x00, 0x02, val, 0, 0, 0, 0, 0])
        if req == 0x02 and val == 1:
            if self._busy_left > 0:
                self._busy_left -= 1
                return bytes([0x02, 0x02, 0x01, 0, 0, 0, 0, 0])
            return bytes([0x01, 0x02, 0x01, 0, 0, 0, 0, 0])
        if req in (0x09, 0x0A, 0x0D, 0x10):
            if req == 0x0A:
                self._busy_left = 3
            return bytes([0x01, req, 0x00, 0, 0, 0, 0, 0])
        raise ValueError(f"Nepoznata komanda u simulaciji: 0x{req:02x}")

    def write(self, ep: int, data: bytes, timeout: int = 10000) -> int:
        assert ep == EP_OUT and len(data) <= BLOCK_SIZE
        time.sleep(0.02)
        return len(data)


def send_bytes(
    raw_data: bytes,
    remote_name: str,
    dry_run: bool = False,
    on_progress: ProgressCallback = None,
    on_log: LogCallback = None,
) -> dict:
    log: list[str] = []
    if dry_run:
        _emit_log("[INFO] SIMULACIJA — nijedan podatak nije poslat pravoj mašini.", log, on_log)
        result = _run_transfer(
            _DryRunDevice(), raw_data, remote_name, on_progress=on_progress, on_log=on_log, log=log
        )
        result["dry_run"] = True
        return result

    dev, usb_util = open_machine()
    try:
        result = _run_transfer(
            dev, raw_data, remote_name, on_progress=on_progress, on_log=on_log, log=log
        )
        result["dry_run"] = False
        return result
    finally:
        usb_util.release_interface(dev, 0)
        usb_util.dispose_resources(dev)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Direktno slanje .jef / .jef+ fajlova na Elna eXpressive 830 preko USB-a."
    )
    parser.add_argument("file", nargs="?", help="Putanja do lokalnog .jef+ ili .jef fajla")
    parser.add_argument("--name", help="Ime fajla na mašini (npr. TEST1.jef+)")
    parser.add_argument("--probe", action="store_true", help="Samo provera veze i statusa mašine")
    parser.add_argument("--dry-run", action="store_true", help="Simulacija bez priključene mašine")
    args = parser.parse_args()

    if args.probe:
        info = probe_machine(on_log=print)
        print(f"Veza radi! Uređaj {info['vid_pid']}, status: {info['status_hex']}")
        return

    if not args.file:
        parser.error("Navedi putanju do fajla ili koristi --probe.")

    fp = pathlib.Path(args.file)
    if not fp.exists():
        sys.exit(f"GREŠKA: Ne nalazim fajl: {fp}")

    raw = fp.read_bytes()
    target_name = args.name or sanitize_filename(fp.name)
    res = send_bytes(
        raw,
        target_name,
        dry_run=args.dry_run,
        on_progress=lambda _s, pct, msg: print(f"[{pct:3d}%] {msg}"),
        on_log=print,
    )
    print(f"Gotovo! {'[SIMULACIJA] ' if res['dry_run'] else ''}Proveri ekran mašine ({res['remote_path']}).")


if __name__ == "__main__":
    main()
