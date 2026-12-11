"""
Тесты для block_0x0B — CH_country (страны и их индексы символов).

Покрытие:
- Инициализация и чтение li_toc
- get_chidxs() — словарь str -> CH_IDX
- get_chidxs_iter() — итератор по CH_IDX
- find_chidx() — поиск по символу страны
- Кэширование li_toc
- __slots__ и оптимизация памяти
"""
import pytest

from QGIS_VDO.vdo.datatypes import VDO_FILE, LIST, FAR_LIST   # , CH_IDX, BLADDR,
from QGIS_VDO.vdo.blocks import block_0x0B      # block_0x12,

from QGIS_VDO.tests.fixtures import FIXTURES_DIR
from tests.conftest import VALID_VDO_BLOCKS_OFFSETS


# ---------------------------------------------------------------------------
# Фикстуры
# ---------------------------------------------------------------------------

VDO_DICT = {
    "carindb30_0h_9000h.bin": {
        "name": "ru30",
        "dbrev": 30,
        "expected_chars": ['a', 'b', 'c', 'd', 'e', 'é', 'f', 'h', 'i',
                           'k', 'l', 'm', 'n', 'o', 'ö', 'p', 'r', 's', 't', 'u'],
    },
    "carindb34_0h_6800h.bin": {
        "name": "ce34",
        "dbrev": 34,
        "expected_chars": ['b', 'c', 'e', 'h', 'l', 'm', 'p', 'r', 's'],
    },
    "DB34_0h_3A01h.bin": {
        "name": "bmw34",
        "dbrev": 34,
        "expected_chars": ['a', 'b', 'c', 'd', 'e', 'f', 'h', 'i', 'l', 'm', 'n', 'ö', 'o', 'p', 'r', 's', 'u'],
    },
}


@pytest.fixture(
    scope="function",
    params=list(VDO_DICT),
    ids=[VDO_DICT[k]["name"] for k in VDO_DICT],
)
def block_0x0b_fixture(request):
    """
    Фикстура возвращает блок 0x0B (CH_country) и metric.

    Блок 0x0B загружается через vdo.get_block(bl_offsets['0x0B']).
    Metric — ожидаемый список символов из VDO_DICT[filename]['expected_chars'].
    """
    filename = request.param
    metric = VDO_DICT[filename]

    vdo = VDO_FILE(FIXTURES_DIR / filename)
    bl_offset = VALID_VDO_BLOCKS_OFFSETS[filename]['bl_offsets']['0x0B']
    block: block_0x0B = vdo.get_block(bl_offset)
    return block, metric['expected_chars']


# ---------------------------------------------------------------------------
# Базовые тесты инициализации
# ---------------------------------------------------------------------------

def test_block_0x0b_init(block_0x0b_fixture):
    """Блок 0x0B инициализируется и привязан к vdo."""
    block, _ = block_0x0b_fixture
    assert block.vdo is not None
    assert block.type == 0x0B


def test_block_0x0b_slots_are_effective(block_0x0b_fixture):
    """Проверяем, что блок 0x0B использует __slots__ и не создаёт __dict__."""
    block, _ = block_0x0b_fixture
    assert not hasattr(block, "__dict__")
    assert hasattr(block, "__slots__")
    assert "vdo" in block.__slots__
    assert "_li_toc_cache" in block.__slots__


# ---------------------------------------------------------------------------
# li_toc — чтение и кэширование
# ---------------------------------------------------------------------------

def test_block_0x0b_li_toc_is_list(block_0x0b_fixture):
    """li_toc возвращает экземпляр LIST."""
    block, _ = block_0x0b_fixture
    li = block.li_toc
    assert isinstance(li, LIST)
    assert isinstance(li.ptr, int)
    assert isinstance(li.cnt, int)


def test_block_0x0b_li_toc_cache(block_0x0b_fixture):
    """li_toc кэшируется — повторный вызов возвращает тот же объект."""
    block, _ = block_0x0b_fixture
    li1 = block.li_toc
    li2 = block.li_toc
    assert li1 is li2
    # Кэш должен быть не None
    assert block._li_toc_cache is li1


def test_block_0x0b_get_ch_idxs_ret_array(block_0x0b_fixture):
    """get_ch_idxs возвращает массив, элементы — CH_IDX."""
    block, expected_chars = block_0x0b_fixture
    all_data = block.get_ch_idxs(block.li_toc)
    print(list(all_data))
    # results[ch.decode('latin-1')] = (int_bladr, ch, is_out, int_list)

    assert list(all_data) == expected_chars


# ---------------------------------------------------------------------------
# get_ch_idxs() — словарь
# ---------------------------------------------------------------------------

def test_block_0x0b_get_chidxs_returns_dict(block_0x0b_fixture):
    """get_ch_idxs возвращает словарь str -> (int_bladr, ch, is_out, int_list)."""
    block, _ = block_0x0b_fixture
    result = block.get_ch_idxs(block.li_toc)
    assert isinstance(result, dict)
    for key, value in result.items():
        assert isinstance(key, str)
        assert isinstance(value, tuple)


def test_block_0x0b_get_same_as_vdo(block_0x0b_fixture):
    """в VDO_FILE get_ch_idxs, вызов оттуда, если запакован idx file"""
    block: block_0x0B
    block, _ = block_0x0b_fixture
    result_0b = block.get_ch_idxs(block.li_toc)
    buffer = bytes(block.head.bladdr._raw) + bytes(block.li_toc._raw)
    fl = FAR_LIST(buffer, block.vdo)
    result_vdo = block.vdo.get_ch_idxs(fl)

    assert result_vdo == result_0b
