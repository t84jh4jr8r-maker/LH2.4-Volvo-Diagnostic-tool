"""Calculate provisional table interpretations from a caller-supplied image and offsets."""

from rom_reference import require_rom

TABLE_LENGTHS = {
    "idle_pn": 7,
    "idle_drive": 7,
    "amm": 256,
    "amm_boundaries": 2,
    "warmup": 15,
    "limp_warmup": 15,
    "cranking": 15,
    "voltage_raw": 18,
}


def read_tables(blob, offsets):
    require_rom(blob)
    if not isinstance(offsets, dict) or offsets.keys() - TABLE_LENGTHS.keys():
        raise ValueError("expected known 935-candidate table names and their byte offsets")
    tables = {}
    for name, start in offsets.items():
        length = TABLE_LENGTHS[name]
        if type(start) is not int or not 0 <= start <= len(blob) - length:
            raise ValueError(f"{name} table extends outside the image")
        tables[name] = blob[start:start + length]
    return tables


def amm_index(index, raw_table, boundaries):
    if type(index) is not int or not 0 <= index < len(raw_table):
        raise ValueError("internal ADC index required")
    low, high = boundaries
    if not 0 <= low < high < len(raw_table) - 1:
        raise ValueError("AMM boundaries must define three nonempty segments")
    multiplier = 1 if index <= low else 4 if index <= high else 16
    return {
        "status": "REFERENCE_ONLY",
        "index": index,
        "raw": raw_table[index],
        "scaled_candidate": raw_table[index] * multiplier,
        "unit_verified": False,
        "vehicle_verified": False,
        "boundary_semantics_verified": False,
    }


def analyze(data, blob=None, offsets=None):
    result = {
        "status": "REFERENCE_NOT_PROVIDED",
        "vehicle_verified": False,
        "temperature_axis_verified": False,
        "identity_verified": False,
        "amm_candidate": None,
    }
    if blob is None or offsets is None:
        return result
    tables = read_tables(blob, offsets)
    idle_candidates = {name: [25 * value for value in tables[name]]
                       for name in ("idle_pn", "idle_drive") if name in tables}
    voltage_raw = tables.get("voltage_raw", b"")
    result.update(
        status="REFERENCE_ONLY",
        idle_rpm_by_index=idle_candidates,
        table_lengths_bytes={name: len(value) for name, value in tables.items()},
        voltage_words_big_endian_candidate=[
            int.from_bytes(voltage_raw[i:i + 2], "big") for i in range(0, len(voltage_raw), 2)
        ],
    )
    index = data.get("rom935_adc_index")
    if index is not None and "amm" in tables and "amm_boundaries" in tables:
        result["amm_candidate"] = amm_index(index, tables["amm"], tables["amm_boundaries"])
    return result
