from zipfile import ZipFile

from research.maf_reference import AMM_OFFSET, ROM_SIZE, compare


def test_comparison_uses_column_b_and_preserves_source_files(tmp_path):
    workbook = tmp_path / "reference.ods"
    with ZipFile(workbook, "w") as archive:
        archive.writestr("content.xml", """
            <table:table xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
                         xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
                         table:name="Sheet2">
                <table:table-row table:number-rows-repeated="12"/>
                <table:table-row table:number-rows-repeated="256">
                    <table:table-cell/>
                    <table:table-cell office:value="151"/>
                </table:table-row>
            </table:table>
        """)
    match = tmp_path / "match.bin"
    mismatch = tmp_path / "mismatch.bin"
    payload = bytearray(ROM_SIZE)
    payload[AMM_OFFSET:AMM_OFFSET + 256] = bytes([151]) * 256
    match.write_bytes(payload)
    payload[AMM_OFFSET + 4] = 0
    mismatch.write_bytes(payload)
    report = compare(workbook, [match, mismatch])
    assert [entry["matching_bytes"] for entry in report["images"]] == [256, 255]
    assert [entry["matches_reference"] for entry in report["images"]] == [True, False]
    assert report["image_identity_verified"] is report["flow_calibration_verified"] is False
    assert mismatch.read_bytes() == payload
