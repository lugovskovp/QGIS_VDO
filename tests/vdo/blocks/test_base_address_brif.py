import pytest   # noqa type: ignore

from QGIS_VDO.vdo.block_base_address import BRIF_ADDR
from QGIS_VDO.vdo.datatypes import VDO_FILE


# ======================================================================
# block_0x10. POI_BRIF(BRIF_ADDR)
#  — структура и поля
# ======================================================================

def test_addr_brif_size_constant():
    """4.1 BRIF_ADDR.size == 8"""
    assert BRIF_ADDR.size == 8


def test_addr_brif_slots():
    """4.2 BRIF_ADDR имеет __slots__"""
    raw = bytes(8)
    brif = BRIF_ADDR(raw, VDO_FILE())
    assert not hasattr(brif, '__dict__')
    assert set(BRIF_ADDR.__slots__) == {'_pstr_name', 'en_lang', '_pstr_location',
                                        'ptr_info', 'bitemask', 'name', 'location', 'parent'}


def test_addr_brif_init_with_bytes():
    """4.3 POI_BRIF инициализируется из байт"""
    # struct ">HBBHH": _ptr_name(H), alias(B), en_Lang(B), _ptr_locality(H), _ptr_more(H)
    raw = bytes([0x00, 0x01,   # _ptr_name = 1 (big-endian)
                 0x00,         # alias = 0
                 0x01,         # en_Lang = 1
                 0x01, 0x00,   # _ptr_locality = 0x100
                 0x01, 0x10])  # _ptr_more = 0x110
    brif = BRIF_ADDR(raw, VDO_FILE())
    assert brif._pstr_name == 1
    assert brif.is_non_askii_alias == 0
    assert brif.en_lang.value == 1
    assert brif._pstr_location == 0x100
    assert brif.ptr_info == 0x110


def test_addr_brif_init_with_memoryview():
    """4.4 POI_BRIF инициализируется из memoryview"""
    raw = bytearray([0x00, 0x02, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00])
    mv = memoryview(raw)
    brif = BRIF_ADDR(mv, VDO_FILE())
    assert brif._pstr_name == 2


def test_addr_brif_init_with_alias():
    """4.5 POI_BRIF с is_alias=1"""
    raw = bytes([0x00, 0x01, 0x13, 0x01, 0x00, 0x00, 0x00, 0x00])
    brif = BRIF_ADDR(raw, VDO_FILE())
    assert brif.is_non_askii_alias is True
    assert brif.is_another_lang_synonim is True
    assert brif.is_shifted_name is True


def test_addr_brif_repr():
    """4.6 POI_BRIF.__repr__ содержит язык и name"""
    raw = bytes([0x01, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00])
    brif = BRIF_ADDR(raw, VDO_FILE())
    brif.name = 'Test'
    repr_str = repr(brif)
    assert 'Test' in repr_str
