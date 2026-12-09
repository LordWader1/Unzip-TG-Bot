import zipfile
import os
import re
import struct
import asyncio
from concurrent.futures import ThreadPoolExecutor
import config

executor = ThreadPoolExecutor(max_workers=5)

CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB streaming buffer

SIG_LOCAL_FILE = b"PK\x03\x04"
SIG_CENTRAL_DIR = b"PK\x01\x02"
SIG_EOCD = b"PK\x05\x06"
SIG_ZIP64_EOCD = b"PK\x06\x06"
SIG_ZIP64_LOCATOR = b"PK\x06\x07"

_NON_ZIP_ARCHIVE_BASES = (".7z", ".rar", ".tar", ".gz", ".bz2", ".xz", ".iso")
_RE_ZIP_NUMERIC = re.compile(r"^(?P<base>.+\.zip)\.(?P<num>\d{1,5})$", re.IGNORECASE)
_RE_ZIP_PART = re.compile(r"^(?P<base>.+\.zip)\.part(?P<num>\d{1,5})$", re.IGNORECASE)
_RE_Z_VOLUME = re.compile(r"^(?P<base>.+)\.z(?P<num>\d{2,5})$", re.IGNORECASE)
_RE_RAW_NUMERIC = re.compile(r"^(?P<base>.+)\.(?P<num>\d{3,5})$", re.IGNORECASE)


def parse_split_zip_filename(filename: str, allow_generic_numeric: bool = False):
    """Parse a split ZIP part filename into metadata, or return None if not a split part."""
    name = os.path.basename((filename or "").strip())
    if not name:
        return None

    m = _RE_ZIP_NUMERIC.match(name)
    if m:
        num_str = m.group("num")
        return {
            "mode": "raw",
            "base": m.group("base"),
            "part_num": int(num_str),
            "pad": len(num_str),
            "pattern": "zip_numeric",
            "is_final_zip": False,
            "filename": name,
        }

    m = _RE_ZIP_PART.match(name)
    if m:
        num_str = m.group("num")
        return {
            "mode": "raw",
            "base": m.group("base"),
            "part_num": int(num_str),
            "pad": len(num_str),
            "pattern": "zip_part",
            "is_final_zip": False,
            "filename": name,
        }

    m = _RE_Z_VOLUME.match(name)
    if m:
        num_str = m.group("num")
        part_num = int(num_str)
        if part_num >= 1:
            return {
                "mode": "volume",
                "base": m.group("base"),
                "part_num": part_num,
                "pad": len(num_str),
                "pattern": "z_volume",
                "is_final_zip": False,
                "filename": name,
            }

    if allow_generic_numeric:
        m = _RE_RAW_NUMERIC.match(name)
        if m:
            base = m.group("base")
            if not base.lower().endswith(_NON_ZIP_ARCHIVE_BASES):
                num_str = m.group("num")
                return {
                    "mode": "raw",
                    "base": base,
                    "part_num": int(num_str),
                    "pad": len(num_str),
                    "pattern": "raw_numeric",
                    "is_final_zip": False,
                    "filename": name,
                }

    return None


def parse_volume_final_zip(filename: str):
    """Parse a `.zip` filename as the final volume of a `.z01`+`.zip` split archive."""
    name = os.path.basename((filename or "").strip())
    if name.lower().endswith(".zip") and len(name) > 4:
        return {
            "mode": "volume",
            "base": name[:-4],
            "part_num": None,
            "pad": 2,
            "pattern": "z_volume_final",
            "is_final_zip": True,
            "filename": name,
        }
    return None


def _format_missing_list(missing: list) -> str:
    if len(missing) <= 10:
        return "Missing part(s): " + ", ".join(missing)
    return "Missing part(s): " + ", ".join(missing[:10]) + f", ... and {len(missing) - 10} more"


def validate_split_parts(parts: list, mode: str, base_name: str):
    """Validate that a split ZIP session has a complete contiguous set of parts.

    Returns `(True, "")` when valid, or `(False, reason)` describing missing parts.
    """
    if not parts:
        return False, "No split ZIP parts have been added yet."

    if mode == "volume":
        has_final_zip = any(p["is_final_zip"] for p in parts)
        vol_nums = sorted(p["part_num"] for p in parts if not p["is_final_zip"])

        if not vol_nums:
            return False, f"Missing volume parts (e.g., `{base_name}.z01`)."

        max_num = vol_nums[-1]
        missing = [f"`{base_name}.z{n:02d}`" for n in range(1, max_num + 1) if n not in vol_nums]
        if not has_final_zip:
            missing.append(f"`{base_name}.zip`")

        if missing:
            return False, _format_missing_list(missing)
        return True, ""

    # Raw split mode (.zip.001, .zip.part1, .001)
    nums = sorted(p["part_num"] for p in parts)
    if len(nums) < 2:
        sample = parts[0]
        next_num = nums[0] + 1
        pad = sample.get("pad", 3)
        if sample["pattern"] == "zip_part":
            hint = f"`{base_name}.part{next_num}`"
        else:
            hint = f"`{base_name}.{str(next_num).zfill(pad)}`"
        return False, f"A split archive needs at least 2 parts. Please send {hint} (or more parts)."

    start_num = 0 if nums[0] == 0 else 1
    end_num = nums[-1]
    pad = parts[0].get("pad", 3)
    pattern = parts[0].get("pattern", "zip_numeric")
    missing = []
    for n in range(start_num, end_num + 1):
        if n not in nums:
            if pattern == "zip_part":
                missing.append(f"`{base_name}.part{n}`")
            else:
                missing.append(f"`{base_name}.{str(n).zfill(pad)}`")

    if missing:
        return False, _format_missing_list(missing)
    return True, ""


def is_safe_path(basedir, path, follow_symlinks=True):
    if follow_symlinks:
        real_base = os.path.realpath(basedir)
        resolved_path = os.path.realpath(os.path.abspath(os.path.join(basedir, path)))
    else:
        real_base = os.path.abspath(basedir)
        resolved_path = os.path.abspath(os.path.join(basedir, path))
    try:
        return os.path.commonpath([real_base, resolved_path]) == real_base
    except ValueError:
        return False


def extract_sync(zip_path, extract_to):
    extracted_files = []
    max_extract_bytes = config.MAX_EXTRACT_SIZE_MB * 1024 * 1024 if config.MAX_EXTRACT_SIZE_MB > 0 else 0
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        safe_members = []
        total_uncompressed = 0
        for info in zip_ref.infolist():
            if not is_safe_path(extract_to, info.filename):
                continue  # Prevent directory traversal attacks
            total_uncompressed += max(0, info.file_size)
            if max_extract_bytes and total_uncompressed > max_extract_bytes:
                raise ValueError(
                    f"Archive uncompressed size exceeds maximum allowed limit of {config.MAX_EXTRACT_SIZE_MB} MB."
                )
            safe_members.append(info)

        for info in safe_members:
            zip_ref.extract(info, extract_to)
            extracted_files.append(os.path.join(extract_to, info.filename))
    return extracted_files


def _concat_files_with_offsets(part_paths: list, output_zip: str):
    """Stream-concatenate files into `output_zip` and return `(disk_start_offsets, total_size)`."""
    offsets = []
    total_written = 0
    with open(output_zip, "wb") as out_f:
        for path in part_paths:
            offsets.append(total_written)
            with open(path, "rb") as in_f:
                while True:
                    chunk = in_f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    out_f.write(chunk)
                    total_written += len(chunk)
    return offsets, total_written


def _rewrite_zip64_extra(extra_bytes: bytes, orig_uncomp: int, orig_comp: int,
                         need_uncomp64: bool, need_comp64: bool,
                         new_offset: int, need_offset64: bool,
                         old_rel_offset: int, old_disk_num: int):
    """Return `(actual_disk_num, actual_rel_offset, updated_extra_bytes)` from a CD entry extra field."""
    actual_disk = old_disk_num
    actual_rel_offset = old_rel_offset

    parsed_fields = []
    z64_uncomp = None
    z64_comp = None

    idx = 0
    while idx + 4 <= len(extra_bytes):
        header_id, data_size = struct.unpack_from("<HH", extra_bytes, idx)
        data_start = idx + 4
        data_end = data_start + data_size
        if data_end > len(extra_bytes):
            break
        data = extra_bytes[data_start:data_end]
        if header_id == 0x0001:
            z_idx = 0
            if orig_uncomp == 0xFFFFFFFF and z_idx + 8 <= len(data):
                z64_uncomp = struct.unpack_from("<Q", data, z_idx)[0]
                z_idx += 8
            if orig_comp == 0xFFFFFFFF and z_idx + 8 <= len(data):
                z64_comp = struct.unpack_from("<Q", data, z_idx)[0]
                z_idx += 8
            if old_rel_offset == 0xFFFFFFFF and z_idx + 8 <= len(data):
                actual_rel_offset = struct.unpack_from("<Q", data, z_idx)[0]
                z_idx += 8
            if old_disk_num == 0xFFFF and z_idx + 4 <= len(data):
                actual_disk = struct.unpack_from("<I", data, z_idx)[0]
                z_idx += 4
        else:
            parsed_fields.append((header_id, data))
        idx = data_end

    # Preserve any trailing unparsed bytes if extra was malformed
    trailing = extra_bytes[idx:] if idx < len(extra_bytes) else b""

    # Caller may invoke twice or once; if new_offset is provided, rebuild 0x0001 cleanly
    if new_offset is not None:
        z64_payload = bytearray()
        if need_uncomp64 and z64_uncomp is not None:
            z64_payload.extend(struct.pack("<Q", z64_uncomp))
        if need_comp64 and z64_comp is not None:
            z64_payload.extend(struct.pack("<Q", z64_comp))
        if need_offset64:
            z64_payload.extend(struct.pack("<Q", new_offset))

        rebuilt = bytearray()
        if z64_payload:
            rebuilt.extend(struct.pack("<HH", 0x0001, len(z64_payload)))
            rebuilt.extend(z64_payload)
        for hid, hdata in parsed_fields:
            rebuilt.extend(struct.pack("<HH", hid, len(hdata)))
            rebuilt.extend(hdata)
        rebuilt.extend(trailing)
        return actual_disk, actual_rel_offset, bytes(rebuilt)

    return actual_disk, actual_rel_offset, extra_bytes


def merge_multivolume_zip(volume_paths: list, final_zip_path: str, output_zip: str):
    """Merge multi-volume `.z01, .z02, ..., .zip` parts into a single standard ZIP file."""
    all_parts = list(volume_paths) + [final_zip_path]
    disk_offsets, total_size = _concat_files_with_offsets(all_parts, output_zip)

    with open(output_zip, "r+b") as f:
        tail_size = min(total_size, 65535 + 22)
        tail_start = total_size - tail_size
        f.seek(tail_start)
        tail = f.read(tail_size)

        eocd_pos = tail.rfind(SIG_EOCD)
        while eocd_pos != -1:
            if eocd_pos + 22 <= len(tail):
                comment_len = struct.unpack_from("<H", tail, eocd_pos + 20)[0]
                if eocd_pos + 22 + comment_len == len(tail):
                    break
            eocd_pos = tail.rfind(SIG_EOCD, 0, eocd_pos)

        if eocd_pos == -1:
            raise zipfile.BadZipFile("Invalid split ZIP: End of Central Directory not found in final .zip part.")

        eocd_offset = tail_start + eocd_pos
        eocd_data = tail[eocd_pos:]
        archive_comment = eocd_data[22:]

        (_, cd_start_disk, _, total_entries, cd_size, cd_offset, _) = struct.unpack_from("<HHHHIIH", eocd_data, 4)

        has_zip64 = False
        ver_made = 45
        ver_needed = 45

        if eocd_offset >= 20:
            f.seek(eocd_offset - 20)
            loc_bytes = f.read(20)
            if loc_bytes[:4] == SIG_ZIP64_LOCATOR:
                z64_loc_disk, z64_eocd_rel_offset, _ = struct.unpack_from("<IQI", loc_bytes, 4)
                if z64_loc_disk >= len(disk_offsets):
                    raise zipfile.BadZipFile("Invalid split ZIP: ZIP64 locator references missing volume.")
                z64_eocd_global = disk_offsets[z64_loc_disk] + z64_eocd_rel_offset
                f.seek(z64_eocd_global)
                z64_eocd = f.read(56)
                if len(z64_eocd) < 56 or z64_eocd[:4] != SIG_ZIP64_EOCD:
                    raise zipfile.BadZipFile("Invalid split ZIP: corrupted ZIP64 EOCD record.")
                (_, ver_made, ver_needed, _, cd_start_disk, _, total_entries, cd_size, cd_offset) = struct.unpack_from(
                    "<QHHIIQQQQ", z64_eocd, 4
                )
                has_zip64 = True

        if cd_start_disk >= len(disk_offsets):
            raise zipfile.BadZipFile(
                f"Invalid split ZIP: Central Directory references disk {cd_start_disk + 1}, "
                f"but only {len(disk_offsets)} part(s) were provided."
            )

        cd_global_offset = disk_offsets[cd_start_disk] + cd_offset
        f.seek(cd_global_offset)
        cd_bytes = f.read(cd_size)
        if len(cd_bytes) != cd_size:
            raise zipfile.BadZipFile("Invalid split ZIP: truncated Central Directory.")

        new_cd = bytearray()
        cursor = 0
        for _ in range(total_entries):
            if cursor + 46 > len(cd_bytes) or cd_bytes[cursor:cursor + 4] != SIG_CENTRAL_DIR:
                raise zipfile.BadZipFile("Invalid split ZIP: corrupted Central Directory entry.")

            header = bytearray(cd_bytes[cursor:cursor + 46])
            orig_comp = struct.unpack_from("<I", header, 20)[0]
            orig_uncomp = struct.unpack_from("<I", header, 24)[0]
            fn_len, ex_len, cm_len, old_disk_num = struct.unpack_from("<HHHH", header, 28)
            old_rel_offset = struct.unpack_from("<I", header, 42)[0]

            fn_start = cursor + 46
            ex_start = fn_start + fn_len
            cm_start = ex_start + ex_len
            next_cursor = cm_start + cm_len
            if next_cursor > len(cd_bytes):
                raise zipfile.BadZipFile("Invalid split ZIP: truncated Central Directory metadata.")

            filename_bytes = cd_bytes[fn_start:ex_start]
            extra_bytes = cd_bytes[ex_start:cm_start]
            comment_bytes = cd_bytes[cm_start:next_cursor]

            actual_disk, actual_rel_offset, _ = _rewrite_zip64_extra(
                extra_bytes, orig_uncomp, orig_comp,
                orig_uncomp == 0xFFFFFFFF, orig_comp == 0xFFFFFFFF,
                None, False, old_rel_offset, old_disk_num
            )

            if actual_disk >= len(disk_offsets):
                raise zipfile.BadZipFile(
                    f"Invalid split ZIP: entry references disk {actual_disk + 1}, "
                    f"but only {len(disk_offsets)} part(s) were provided."
                )

            new_offset = disk_offsets[actual_disk] + actual_rel_offset
            need_offset64 = (old_rel_offset == 0xFFFFFFFF) or (new_offset >= 0xFFFFFFFF)

            _, _, new_extra = _rewrite_zip64_extra(
                extra_bytes, orig_uncomp, orig_comp,
                orig_uncomp == 0xFFFFFFFF, orig_comp == 0xFFFFFFFF,
                new_offset, need_offset64, old_rel_offset, old_disk_num
            )

            struct.pack_into("<H", header, 30, len(new_extra))
            struct.pack_into("<H", header, 34, 0)
            struct.pack_into("<I", header, 42, 0xFFFFFFFF if need_offset64 else new_offset)

            new_cd.extend(header)
            new_cd.extend(filename_bytes)
            new_cd.extend(new_extra)
            new_cd.extend(comment_bytes)
            cursor = next_cursor

        new_cd_size = len(new_cd)
        needs_zip64 = (
            has_zip64
            or total_entries >= 0xFFFF
            or new_cd_size >= 0xFFFFFFFF
            or cd_global_offset >= 0xFFFFFFFF
        )

        f.seek(cd_global_offset)
        f.write(new_cd)

        if needs_zip64:
            z64_eocd_offset = cd_global_offset + new_cd_size
            f.write(SIG_ZIP64_EOCD)
            f.write(struct.pack(
                "<QHHIIQQQQ",
                44, ver_made, ver_needed,
                0, 0,
                total_entries, total_entries,
                new_cd_size, cd_global_offset
            ))
            f.write(SIG_ZIP64_LOCATOR)
            f.write(struct.pack("<IQI", 0, z64_eocd_offset, 1))

        f.write(SIG_EOCD)
        f.write(struct.pack(
            "<HHHHIIH",
            0, 0,
            min(total_entries, 0xFFFF),
            min(total_entries, 0xFFFF),
            min(new_cd_size, 0xFFFFFFFF),
            min(cd_global_offset, 0xFFFFFFFF),
            len(archive_comment)
        ))
        f.write(archive_comment)
        f.truncate()


def merge_and_extract_split_sync(part_paths: list, mode: str, output_zip: str, extract_to: str, final_zip_path: str = None):
    """Merge split ZIP parts into `output_zip` and extract contents into `extract_to`."""
    if mode == "volume":
        if not final_zip_path:
            raise ValueError("Missing final .zip volume for split archive.")
        merge_multivolume_zip(part_paths, final_zip_path, output_zip)
    else:
        _concat_files_with_offsets(part_paths, output_zip)

    if not zipfile.is_zipfile(output_zip):
        raise zipfile.BadZipFile("Merged file is not a valid ZIP archive. Please verify all parts belong together.")

    return extract_sync(output_zip, extract_to)


async def extract_zip(zip_path: str, extract_to: str):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(executor, extract_sync, zip_path, extract_to)


async def extract_split_zip(part_paths: list, mode: str, output_zip: str, extract_to: str, final_zip_path: str = None):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        executor, merge_and_extract_split_sync, part_paths, mode, output_zip, extract_to, final_zip_path
    )
