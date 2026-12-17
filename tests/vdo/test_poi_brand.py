import pytest     # type: ignore # noqa
import struct

from QGIS_VDO.vdo.geotypes import POI_BRAND
from QGIS_VDO.vdo.datatypes import VDO_FILE, FAR_LIST


# --------------------------------------------------------------------------
# Mock parent_block — имитирует block_base с методом read(offset, size)
# --------------------------------------------------------------------------

class _MockParentBlock:
    """Лёгкий mock родителя для POI_BRAND, не требует QGIS."""

    def __init__(self, vdo: VDO_FILE, data: bytearray) -> None:
        self.vdo = vdo
        self._data = data

    def read(self, offset: int, size: int) -> bytes:
        return bytes(self._data[offset:offset + size])

    def read_str(self, ptr: int, max_len: int | None = None) -> str:
        """Чтение 0-ended строки из mock-буфера."""
        sub = bytes(self._data[ptr:ptr + (max_len or 255)])
        null_idx = sub.find(b'\x00')
        if null_idx != -1:
            sub = sub[:null_idx]
        return sub.decode("latin-1")


def _make_poi_brand(data: bytearray, chidx: dict | None = None) -> POI_BRAND:
    """Создаёт POI_BRAND из буфера данных, подменяя get_ch_idxs для empty VDO."""
    if chidx is None:
        chidx = {}

    class _MockVdo(VDO_FILE):
        """Mock VDO_FILE — переопределяет get_ch_idxs, не вызывает __init__."""
        is_empty = True
        segsize = 0x800

        def get_ch_idxs(self, fl):
            return chidx

    # object.__new__ пропускает VDO_FILE.__new__ (который возвращает синглтон)
    # и VDO_FILE.__init__ (который читает файл)
    vdo = object.__new__(_MockVdo)
    parent = _MockParentBlock(vdo, data)
    return POI_BRAND(0, parent)


# --------------------------------------------------------------------------
# Тесты
# --------------------------------------------------------------------------

def test_poi_brand_successful_initialization():
    """Проверяем сборку POI_BRAND с непустым FAR_LIST, чтение имени и chidx."""
    # struct_0C_S5_BRANDS = ">LLHH" (bladdr=4, list=4, pstr=2, align=2) = 12 байт
    # BLADDR: blocknumber=0x10203 -> value = 0x1020300 (>>8)
    data = bytearray(12)
    struct.pack_into(">L", data, 0, 0x1020300)   # FAR_LIST bladdr
    struct.pack_into(">L", data, 4, 0x00000000)   # FAR_LIST list ptr
    struct.pack_into(">H", data, 8, 0x0C)         # pstr = 12
    struct.pack_into(">H", data, 10, 0x0000)      # align

    # Строка бренда по смещению 12, завершается \x00
    data.extend(b"Shell\x00")

    poi_brand = _make_poi_brand(data, chidx={"a": (1, b"a", 0, 2)})

    assert isinstance(poi_brand.fl_0x11_chidx_POIs, FAR_LIST)
    assert poi_brand.fl_0x11_chidx_POIs.bladdr.blocknumber == 0x10203
    assert poi_brand.name == "Shell"
    assert "a" in poi_brand.chidx_POIs


def test_poi_brand_repr_formatting():
    """Проверяем корректность сборки отладочной строки __repr__."""
    data = bytearray(12)
    struct.pack_into(">L", data, 0, 0x00010000)   # bladdr != 0
    struct.pack_into(">L", data, 4, 0x00000000)
    struct.pack_into(">H", data, 8, 0x0C)         # pstr
    struct.pack_into(">H", data, 10, 0x0000)      # align
    data.extend(b" Gazprom \x00")

    poi_brand = _make_poi_brand(data)

    assert "GAZPROM" in repr(poi_brand)
    assert "GAZPROM" in str(poi_brand)


def test_poi_brand_zero_flags():
    """Проверяем инициализацию при int_fl_bl == 0: все поля пустые."""
    data = bytearray(16)
    struct.pack_into(">L", data, 0, 0x00000000)
    struct.pack_into(">L", data, 4, 0x00000000)
    struct.pack_into(">H", data, 8, 0x0010)
    struct.pack_into(">H", data, 10, 0x0000)

    poi_brand = _make_poi_brand(data)

    assert poi_brand.fl_0x11_chidx_POIs is None
    assert poi_brand.name == ""
    assert poi_brand.chidx_POIs == {}


def test_poi_brand_raises_on_nonzero_align():
    """Проверяем, что ненулевой align вызывает ValueError."""
    data = bytearray(16)
    struct.pack_into(">L", data, 0, 0x1020300)
    struct.pack_into(">L", data, 4, 0x00000000)
    struct.pack_into(">H", data, 8, 0x0020)
    struct.pack_into(">H", data, 10, 0x0001)       # align != 0

    with pytest.raises(ValueError, match="align 1 in POI_BRAND"):
        _make_poi_brand(data)


def test_poi_brand_slots_optimization():
    """Гарантируем, что у класса POI_BRAND отсутствуют динамические словари."""
    data = bytearray(16)
    struct.pack_into(">L", data, 0, 0x00000000)
    struct.pack_into(">L", data, 4, 0x00000000)

    poi_brand = _make_poi_brand(data)

    assert not hasattr(poi_brand, '__dict__')

    with pytest.raises(AttributeError):
        poi_brand.injected_runtime_attribute = "denied"  # type: ignore


def test_poi_brand_slots_contract():
    """Проверяем точное совпадение контракта слотов класса."""
    assert set(POI_BRAND.__slots__) == \
        {'fl_0x11_chidx_POIs', 'name', 'chidx_POIs'}
