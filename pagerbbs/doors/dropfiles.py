"""BBS door "dropfile" generation for external-door interoperability.

Dropfiles are how classic doors learn about the connected user. The bundled
games run in-process and don't need these, but generating them lets Pager BBS
launch third-party doors later (e.g. Usurper via a door server), and interop
with the wider scene. Formats per the DOOR32.SYS spec (NuSkooler/ansi-bbs) and
the Synchronet references. All files are CRLF-terminated ASCII.
"""

from __future__ import annotations

from pathlib import Path


def _write(path: str | Path, lines: list[str]) -> None:
    # CRLF line endings are mandatory for dropfiles.
    with open(path, "w", newline="") as fh:
        fh.write("".join(f"{ln}\r\n" for ln in lines))


def write_door32(
    path: str | Path,
    *,
    comm_type: int = 2,        # 0=local, 1=serial, 2=telnet
    socket_handle: int = 0,    # inheritable TCP socket fd for telnet doors
    baud: int = 38400,
    bbs_name: str = "Pager BBS",
    user_record: int = 1,
    real_name: str = "",
    handle: str = "",
    security: int = 10,
    minutes_left: int = 60,
    emulation: int = 1,        # 0=ascii,1=ansi,2=avatar,3=rip,4=max
    node: int = 1,
) -> None:
    """Write DOOR32.SYS (11 lines) — the modern telnet-era dropfile."""
    _write(path, [
        str(comm_type), str(socket_handle), str(baud), bbs_name,
        str(user_record), real_name or handle, handle, str(security),
        str(minutes_left), str(emulation), str(node),
    ])


def write_dorinfo1(
    path: str | Path,
    *,
    bbs_name: str = "Pager BBS",
    sysop_first: str = "Sysop",
    sysop_last: str = "",
    user_first: str = "",
    user_last: str = "",
    location: str = "",
    emulation: int = 1,        # 0=ascii,1=ansi,2=avatar
    security: int = 10,
    minutes_left: int = 60,
) -> None:
    """Write DORINFO1.DEF (12 lines) — the RemoteAccess/RBBS format."""
    _write(path, [
        bbs_name, sysop_first, sysop_last, "COM0", "0 BAUD,N,8,1", "0",
        user_first, user_last, location, str(emulation), str(security),
        str(minutes_left),
    ])


def write_doorsys(
    path: str | Path,
    *,
    node: int = 1,
    baud: int = 38400,
    full_name: str = "",
    location: str = "",
    security: int = 10,
    handle: str = "",
    minutes_left: int = 60,
    user_record: int = 1,
    sysop_name: str = "Sysop",
    graphics: str = "GR",      # GR=ansi, NG=none
    page_len: int = 24,
) -> None:
    """Write DOOR.SYS (52 lines, GAP format) — key fields populated, the rest
    are sensible/blank defaults."""
    lines = [""] * 52
    lines[0] = "COM1:"
    lines[1] = str(baud)
    lines[2] = "8"
    lines[3] = str(node)
    lines[4] = str(baud)
    lines[5] = "Y"; lines[6] = "N"; lines[7] = "N"; lines[8] = "N"
    lines[9] = full_name or handle
    lines[10] = location
    lines[14] = str(security)
    lines[17] = str(minutes_left * 60)
    lines[18] = str(minutes_left)
    lines[19] = graphics
    lines[20] = str(page_len)
    lines[21] = "N"
    lines[25] = str(user_record)
    lines[34] = sysop_name
    lines[35] = handle
    _write(path, lines)
