"""
Cong cu CLO4 - Nhom 06 (De 6: Khach san 5 tang)
Doc file CSV (switch_name, vlan_id, vlan_name, port_mode, ports),
kiem tra hop le (validate) va sinh lenh CLI cau hinh Switch Cisco 2960-24TT.
"""

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

REQUIRED_COLUMNS = ["switch_name", "vlan_id", "vlan_name", "port_mode", "ports"]
VALID_MODES = {"access", "trunk", "vlan_only", "basic"}
RESERVED_VLANS = {1002, 1003, 1004, 1005}

DEFAULT_BANNER = (
    "HE THONG MANG KHACH SAN 5 TANG - NHOM 06 (DE 6) - "
    "CHI NHAN VIEN DUOC UY QUYEN MOI TRUY CAP"
)

# Regex khop cong Cisco 2960-24TT: Fa0/1-24 hoac Gi0/1-2 (ho tro don le hoac dai)
PORT_TOKEN_RE = re.compile(
    r"^(Fa|FastEthernet|Gi|GigabitEthernet)0/(\d+)(?:-(\d+))?$",
    re.IGNORECASE,
)
VLAN_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def configure_console_encoding():
    """De tranh UnicodeEncodeError khi duong dan co dau tren Windows console."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def parse_ports(port_spec: str, line_num: int):
    """
    Phan tich chuoi cong (VD: 'Fa0/1', 'Fa0/1-5', 'Fa0/1, Fa0/3-5', 'Gi0/1').
    Tra ve:
      - expanded_ports: danh sach tung cong cu the de kiem tra trung lap
      - cli_tokens: danh sach chuoi da chuan hoa de dua vao lenh interface / interface range
      - errors: danh sach loi neu co
    """
    expanded_ports = []
    cli_tokens = []
    errors = []

    raw_tokens = [t.strip() for t in port_spec.split(",") if t.strip()]
    if not raw_tokens:
        errors.append(f"Dong {line_num}: Cot 'ports' khong duoc de trong.")
        return expanded_ports, cli_tokens, errors

    for token in raw_tokens:
        match = PORT_TOKEN_RE.match(token)
        if not match:
            errors.append(
                f"Dong {line_num}: Dinh dang cong khong hop le '{token}' "
                "(ho tro Fa0/1-24 hoac Gi0/1-2)."
            )
            continue

        raw_prefix, start_str, end_str = match.groups()
        is_fast = raw_prefix.lower().startswith("f")
        prefix = "Fa" if is_fast else "Gi"
        max_port = 24 if is_fast else 2

        start = int(start_str)
        end = int(end_str) if end_str is not None else start

        if start < 1 or start > max_port or end < 1 or end > max_port:
            errors.append(
                f"Dong {line_num}: Cong '{token}' vuot gioi han Cisco 2960-24TT "
                f"({prefix}0/1..{max_port})."
            )
            continue

        if start > end:
            errors.append(
                f"Dong {line_num}: Dai cong nguoc '{token}' (cong bat dau > cong ket thuc)."
            )
            continue

        for p in range(start, end + 1):
            expanded_ports.append(f"{prefix}0/{p}")

        if start == end:
            cli_tokens.append(f"{prefix}0/{start}")
        else:
            cli_tokens.append(f"{prefix}0/{start}-{end}")

    return expanded_ports, cli_tokens, errors


def validate_vlan(vlan_id_str: str, vlan_name: str, line_num: int):
    """Kiem tra tinh hop le cua VLAN ID va VLAN Name."""
    errors = []
    vlan_id = None

    if not vlan_id_str:
        errors.append(f"Dong {line_num}: Thieu 'vlan_id'.")
    else:
        try:
            vlan_id = int(vlan_id_str)
            if vlan_id < 2 or vlan_id > 4094 or vlan_id in RESERVED_VLANS:
                errors.append(
                    f"Dong {line_num}: VLAN ID '{vlan_id}' khong hop le "
                    "(phai nam trong 2..4094 va khong thuoc 1002..1005)."
                )
        except ValueError:
            errors.append(f"Dong {line_num}: VLAN ID '{vlan_id_str}' phai la so nguyen.")

    if not vlan_name:
        errors.append(f"Dong {line_num}: Thieu 'vlan_name'.")
    elif not VLAN_NAME_RE.match(vlan_name):
        errors.append(
            f"Dong {line_num}: Ten VLAN '{vlan_name}' khong hop le "
            "(chi dung chu, so, '_', '-', khong khoang trang, toi da 32 ky tu)."
        )

    return vlan_id, errors


def load_and_validate_csv(csv_path: Path):
    """Doc file CSV, gom du lieu theo tung switch va kiem tra toan bo loi."""
    if not csv_path.exists():
        return None, [f"Khong tim thay file dau vao: {csv_path}"]

    errors = []
    switches = defaultdict(
        lambda: {
            "vlans": {},       # {vlan_id: vlan_name}
            "interfaces": [],  # list of dicts: {mode, vlan_id, cli_tokens, count}
            "used_ports": {},  # {port: line_num}
        }
    )
    global_vlan_names = {}  # Kiem tra nhat quan ten VLAN giua cac switch

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return None, ["File CSV rong hoac khong co dong tieu de."]

        cleaned_headers = [h.strip() for h in reader.fieldnames]
        missing_cols = [c for c in REQUIRED_COLUMNS if c not in cleaned_headers]
        if missing_cols:
            return None, [f"Thieu cot bat buoc trong CSV: {', '.join(missing_cols)}"]

        # Map lai ten cot da strip phong truong hop file co khoang trang o header
        reader.fieldnames = cleaned_headers

        for line_num, row in enumerate(reader, start=2):
            # Chan du cot, thuong do quen boc chuoi nhieu cong trong dau ngoac kep.
            extra_columns = row.get(None)
            if extra_columns:
                errors.append(
                    f"Dong {line_num}: Du cot trong CSV "
                    "(neu nhieu cong cach nhau bang dau phay, hay boc trong dau ngoac kep)."
                )
                continue

            # Bo qua dong trang hoan toan
            if not any(
                (row.get(column) or "").strip()
                for column in REQUIRED_COLUMNS
            ):
                continue

            sw_name = (row.get("switch_name") or "").strip()
            vlan_id_str = (row.get("vlan_id") or "").strip()
            vlan_name = (row.get("vlan_name") or "").strip()
            port_mode = (row.get("port_mode") or "").strip().lower()
            ports_str = (row.get("ports") or "").strip()

            if not sw_name:
                errors.append(f"Dong {line_num}: Thieu 'switch_name'.")
                continue

            if " " in sw_name:
                errors.append(
                    f"Dong {line_num}: Ten switch '{sw_name}' khong duoc chua khoang trang."
                )
                continue

            if port_mode not in VALID_MODES:
                errors.append(
                    f"Dong {line_num}: port_mode '{port_mode}' khong hop le "
                    f"(chi chap nhan: {', '.join(sorted(VALID_MODES))})."
                )
                continue

            sw = switches[sw_name]

            # 1. Mode basic: chi tao hostname + banner (dung cho N06-SW-NH)
            if port_mode == "basic":
                if vlan_id_str or vlan_name or ports_str:
                    errors.append(
                        f"Dong {line_num} ({sw_name}): Mode 'basic' phai de trong "
                        "vlan_id, vlan_name va ports."
                    )
                continue

            # 2. Mode vlan_only: chi khai bao VLAN, khong gan cong
            if port_mode == "vlan_only":
                vlan_id, v_errs = validate_vlan(vlan_id_str, vlan_name, line_num)
                errors.extend(v_errs)
                if ports_str:
                    errors.append(
                        f"Dong {line_num} ({sw_name}): Mode 'vlan_only' khong duoc dien cot 'ports'."
                    )
                if not v_errs:
                    _register_vlan(sw, sw_name, vlan_id, vlan_name, line_num, global_vlan_names, errors)
                continue

            # 3. Mode access: tao VLAN + gan cong access
            if port_mode == "access":
                vlan_id, v_errs = validate_vlan(vlan_id_str, vlan_name, line_num)
                errors.extend(v_errs)

                expanded, cli_tokens, p_errs = parse_ports(ports_str, line_num)
                errors.extend(p_errs)

                if not v_errs:
                    _register_vlan(sw, sw_name, vlan_id, vlan_name, line_num, global_vlan_names, errors)

                if not p_errs:
                    _register_ports(sw, sw_name, expanded, line_num, errors)
                    if not v_errs:
                        sw["interfaces"].append(
                            {
                                "mode": "access",
                                "vlan_id": vlan_id,
                                "cli_tokens": cli_tokens,
                                "count": len(expanded),
                            }
                        )
                continue

            # 4. Mode trunk: cau hinh cong trunk 802.1Q
            if port_mode == "trunk":
                if vlan_id_str and vlan_id_str.lower() != "all":
                    errors.append(
                        f"Dong {line_num} ({sw_name}): Mode 'trunk' nen de trong vlan_id hoac ghi 'all'."
                    )
                expanded, cli_tokens, p_errs = parse_ports(ports_str, line_num)
                errors.extend(p_errs)

                if not p_errs:
                    _register_ports(sw, sw_name, expanded, line_num, errors)
                    sw["interfaces"].append(
                        {
                            "mode": "trunk",
                            "vlan_id": None,
                            "cli_tokens": cli_tokens,
                            "count": len(expanded),
                        }
                    )

    if not switches and not errors:
        errors.append("Khong co du lieu cau hinh nao trong file CSV.")

    return switches, errors


def _register_vlan(sw, sw_name, vlan_id, vlan_name, line_num, global_vlan_names, errors):
    """Luu VLAN vao switch (chong lap) va kiem tra xung dot ten VLAN."""
    existing_local = sw["vlans"].get(vlan_id)
    if existing_local and existing_local != vlan_name:
        errors.append(
            f"Dong {line_num} ({sw_name}): Xung dot ten VLAN {vlan_id} "
            f"('{existing_local}' vs '{vlan_name}')."
        )
        return

    existing_global = global_vlan_names.get(vlan_id)
    if existing_global and existing_global != vlan_name:
        errors.append(
            f"Dong {line_num} ({sw_name}): VLAN {vlan_id} dat ten '{vlan_name}' "
            f"khong dong nhat voi cac switch khac ('{existing_global}')."
        )
        return

    sw["vlans"][vlan_id] = vlan_name
    global_vlan_names[vlan_id] = vlan_name


def _register_ports(sw, sw_name, expanded_ports, line_num, errors):
    """Kiem tra trung cong trong cung mot switch (ke ca khi bung dai interface range)."""
    seen_in_row = set()
    for port in expanded_ports:
        if port in seen_in_row:
            errors.append(
                f"Dong {line_num} ({sw_name}): Cong '{port}' bi lap lai ngay trong cung 1 dong."
            )
        elif port in sw["used_ports"]:
            prev_line = sw["used_ports"][port]
            errors.append(
                f"Dong {line_num} ({sw_name}): Trung cong '{port}' "
                f"(da duoc cau hinh o dong {prev_line})."
            )
        else:
            sw["used_ports"][port] = line_num
            seen_in_row.add(port)


def generate_cli(sw_name: str, sw_data: dict, banner: str, save_config: bool) -> str:
    """Sinh chuoi lenh Cisco IOS chuan cho Cisco 2960-24TT."""
    lines = [
        f"! ============================================================",
        f"! Cau hinh tu dong cho Switch: {sw_name}",
        f"! Sinh boi Cong cu CLO4 - Nhom 06 (De 6: Khach san 5 tang)",
        f"! ============================================================",
        "enable",
        "configure terminal",
        f"hostname {sw_name}",
        "no ip domain-lookup",
        f"banner motd # {banner} #",
    ]

    # Khoi tao VLAN (sap xep theo ID tang dan, khong trung lap)
    if sw_data["vlans"]:
        lines.append("!")
        lines.append("! --- Khoi tao VLAN ---")
        for vlan_id in sorted(sw_data["vlans"].keys()):
            vlan_name = sw_data["vlans"][vlan_id]
            lines.append(f"vlan {vlan_id}")
            lines.append(f" name {vlan_name}")
            lines.append(" exit")

    # Khoi cau hinh cong (Access & Trunk)
    if sw_data["interfaces"]:
        lines.append("!")
        lines.append("! --- Cau hinh cong Access / Trunk ---")
        for iface in sw_data["interfaces"]:
            port_expr = ", ".join(iface["cli_tokens"])
            if iface["count"] > 1:
                lines.append(f"interface range {port_expr}")
            else:
                lines.append(f"interface {port_expr}")

            if iface["mode"] == "access":
                lines.append(" switchport mode access")
                lines.append(f" switchport access vlan {iface['vlan_id']}")
                lines.append(" no shutdown")
            elif iface["mode"] == "trunk":
                # Cisco 2960 chi ho tro 802.1Q, KHONG dung lenh trunk encapsulation
                lines.append(" switchport mode trunk")
                lines.append(" no shutdown")

            lines.append(" exit")

    lines.append("!")
    lines.append("end")
    if save_config:
        lines.append("write memory")

    return "\n".join(lines) + "\n"


def main():
    configure_console_encoding()
    parser = argparse.ArgumentParser(
        description="Bo sinh lenh cau hinh Switch Cisco 2960 tu file CSV (CLO4 - Nhom 06)."
    )
    parser.add_argument(
        "-i", "--input",
        default="switches_nhom06.csv",
        help="Duong dan file CSV dau vao (mac dinh: switches_nhom06.csv)",
    )
    parser.add_argument(
        "-o", "--output",
        default="output_configs",
        help="Thu muc xuat cac file cau hinh .txt (mac dinh: output_configs)",
    )
    parser.add_argument(
        "--banner",
        default=DEFAULT_BANNER,
        help="Noi dung banner MOTD (khong chua ky tu '#')",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Khong them lenh 'write memory' o cuoi file cau hinh",
    )
    args = parser.parse_args()

    if "#" in args.banner:
        print("[LOI] Banner MOTD khong duoc chua ky tu phan tach '#'.")
        sys.exit(1)

    csv_path = Path(args.input)
    out_dir = Path(args.output)

    print(f"[*] Dang doc va kiem tra file: {csv_path}")
    switches, errors = load_and_validate_csv(csv_path)

    if errors:
        print(f"\n[THAT BAI] Phat hien {len(errors)} loi trong file CSV:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[OK] Du lieu hop le! Dang sinh cau hinh cho {len(switches)} switch...\n")
    print(f"{'Switch':<16} | {'So VLAN':<8} | {'So cong':<8} | {'File xuat'}")
    print("-" * 68)

    for sw_name, sw_data in switches.items():
        cli_text = generate_cli(sw_name, sw_data, args.banner, save_config=not args.no_save)
        out_file = out_dir / f"{sw_name}.txt"
        out_file.write_text(cli_text, encoding="utf-8")
        print(
            f"{sw_name:<16} | {len(sw_data['vlans']):<8} | "
            f"{len(sw_data['used_ports']):<8} | {out_file}"
        )

    print(f"\n[HOAN TAT] Da xuat {len(switches)} file cau hinh vao thu muc '{out_dir}/'.")


if __name__ == "__main__":
    main()
