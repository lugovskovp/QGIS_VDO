import pytest     # type: ignore # noqa
import struct

from QGIS_VDO.vdo.geotypes import POI_CATEGORY
from QGIS_VDO.vdo.datatypes import VDO_FILE, FAR_LIST
from QGIS_VDO.vdo.enums import en_POI_CAT


# --------------------------------------------------------------------------
# Mock parent_block — имитирует block_base с методом read(offset, size)
# --------------------------------------------------------------------------

class _MockParentBlock:
    """Лёгкий mock родителя для POI_CATEGORY, не требует QGIS."""

    def __init__(self, vdo: VDO_FILE, data: bytearray) -> None:
        self.vdo = vdo
        self._data = data

    def read(self, offset: int, size: int) -> bytes:
        return bytes(self._data[offset:offset + size])


def _make_poi_category(data: bytearray, chidx: dict | None = None) -> POI_CATEGORY:
    """Создаёт POI_CATEGORY из буфера данных, подменяя get_ch_idxs для empty VDO."""
    if chidx is None:
        chidx = {}

    class _MockVdo(VDO_FILE):
        """Mock VDO_FILE — переопределяет get_ch_idxs, не вызывает __init__."""
        is_empty = True
        segsize = 0x800

        def get_ch_idxs(self, fl):
            return chidx

    parent = _MockParentBlock(_MockVdo.__new__(_MockVdo), data)
    return POI_CATEGORY(0, parent)


# --------------------------------------------------------------------------


def test_poi_category_successful_initialization():
    """Проверяем сборку POI_CATEGORY, чтение енамов и использование self.size."""
    mock_vdo = VDO_FILE()

    # Формируем 24 байта: первые 12 — данные POI_CATEGORY, следующие 12 —
    # padding для расчёта cnt_addinfo (ushort(22) - ushort(10)) / 12
    data = bytearray(24)
    struct.pack_into(">H", data, 8, 0x0C)       # poi_type = Gas_station 0x0C
    struct.pack_into(">H", data, 10, 0x0A50)   # p_addinfo = 0x0A50
    struct.pack_into(">H", data, 22, 0x0A68)   # next ptr = 0x0A68 → cnt = (0x0A68-0x0A50)/12 = 2

    poi_cat = _make_poi_category(data)

    assert isinstance(poi_cat.fl_0x11_chidx_POIs, FAR_LIST)
    assert poi_cat.fl_0x11_chidx_POIs.vdo is mock_vdo
    assert poi_cat.poi_type == en_POI_CAT.Gas_station
    assert poi_cat.li_brands.ptr == 0x0A50
    assert poi_cat.li_brands.cnt == 2
    assert poi_cat.size == 12
    assert len(poi_cat._raw) == 12


def test_poi_category_repr_formatting():
    """Проверяем корректность сборки отладочной строки."""
    # mock_vdo = VDO_FILE()
    data = bytearray(24)
    struct.pack_into(">H", data, 8, 0x15)       # Hotel
    struct.pack_into(">H", data, 10, 0x12F0)
    struct.pack_into(">H", data, 22, 0x1308)

    poi_cat = _make_poi_category(data)

    # Новый формат repr: "{poi_type.name}:{len(chidx)} [{keys}]"
    # chidx_POIs — пустой словарь (mock_vdo is_empty), поэтому len=0, chars=""
    assert repr(poi_cat) == "Hotel:0 []"
    assert str(poi_cat) == "Hotel:0 []"


def test_poi_category_slots_optimization():
    """Гарантируем, что у класса POI_CATEGORY отсутствуют динамические словари."""
    # mock_vdo = VDO_FILE()
    data = bytearray(24)
    struct.pack_into(">H", data, 8, 0x20)       # Museum 0x20

    poi_cat = _make_poi_category(data)

    assert not hasattr(poi_cat, '__dict__')

    with pytest.raises(AttributeError):
        poi_cat.injected_runtime_attribute = "denied"  # type: ignore


def test_poi_category_slots_contract():
    """Проверяем точное совпадение контракта слотов класса."""
    assert set(POI_CATEGORY.__slots__) == \
        {'vdo', 'fl_0x11_chidx_POIs', 'poi_type', 'li_brands', '_chidx_POIs', 'brands'}
