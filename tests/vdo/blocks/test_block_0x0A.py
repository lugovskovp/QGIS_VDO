"""
Тесты для block_0x0A — Country info (страны и их информация).

Покрытие:
- Инициализация и чтение lis3_poicat
- iter_brifs() — итератор по BRIF_0x0A
- read_item() — COUNTRY_INFO из BRIF
- get_chidx_nexlev() — FAR_LIST chidx городов
- Кэширование lis3_poicat
- __slots__ и оптимизация памяти
"""
import pytest

from QGIS_VDO.vdo.datatypes import VDO_FILE, LIST, FAR_LIST   # , BLADDR,
from QGIS_VDO.vdo.blocks import block_0x0A      # block_0x0B, block_0x12,
from QGIS_VDO.vdo.geotypes import POI_CATEGORY

from QGIS_VDO.tests.fixtures import FIXTURES_DIR
from tests.conftest import VALID_VDO_BLOCKS_OFFSETS


# ---------------------------------------------------------------------------
# Фикстуры
# ---------------------------------------------------------------------------

VDO_DICT = {
    "carindb30_0h_9000h.bin": {
        "name": "ru30",
        "dbrev": 30,
        "brif_count": 43,
        "lis3_poicat": {"ptr": 0x08C0, "cnt": 42},
        "first_brif_name": "andorra [Catalan]",
        "first_en_region": "ANDORRA",
        "first_is_left_hand": False,
        "first_is_has_Deutch_Border": False,
        "first_li_poicat": {"ptr": 0x08C0, "cnt": 1},
        "first_poi_categories": 1,
        "first_nxt_lev_chidx": {
            "bladdr_raw": b"\x00\x00\x06\x0c",
            "list_ptr": 0x000C,
            "list_cnt": 7,
        },
    },
    "carindb34_0h_6800h.bin": {
        "name": "ce34",
        "dbrev": 34,
        "brif_count": 11,
        "lis3_poicat": {"ptr": 0x02F0, "cnt": 64},
        "first_brif_name": "balgaria [UNKN_FF]",
        "first_en_region": "BULGARIA",
        "first_is_left_hand": False,
        "first_is_has_Deutch_Border": False,
        "first_li_poicat": {"ptr": 0x02F0, "cnt": 5},
        "first_poi_categories": 5,
        "first_nxt_lev_chidx": {
            "bladdr_raw": b"\x00\x00\x05\x08",
            "list_ptr": 0x000C,
            "list_cnt": 24,
        },
    },
    "DB34_0h_3A01h.bin": {
        "name": "bmw34",
        "dbrev": 34,
        "brif_count": 32,
        "lis3_poicat": {"ptr": 0x0830, "cnt": 35},
        "first_brif_name": "andorra [Catalan]",
        "first_en_region": "ANDORRA",
        "first_is_left_hand": False,
        "first_is_has_Deutch_Border": False,
        "first_li_poicat": {"ptr": 0x0830, "cnt": 1},
        "first_poi_categories": 1,
        "first_nxt_lev_chidx": {
            "bladdr_raw": b"\x00\x00\x0b\x12",
            "list_ptr": 0x2E08,
            "list_cnt": 9,
        },
    },
}


@pytest.fixture(
    scope="function",
    params=list(VDO_DICT),
    ids=[VDO_DICT[k]["name"] for k in VDO_DICT],
)
def block_0x0A_fixture(request):
    """
    Фикстура возвращает блок 0x0A (Country info) и metric.

    Блок 0x0A загружается через vdo.get_block(bl_offsets['0x0A']).
    Metric — словарь с ожидаемыми значениями из VDO_DICT[filename].
    """
    filename = request.param
    metric = VDO_DICT[filename]

    vdo = VDO_FILE(FIXTURES_DIR / filename)
    bl_offset = VALID_VDO_BLOCKS_OFFSETS[filename]['bl_offsets']['0x0A']
    block: block_0x0A = vdo.get_block(bl_offset)
    return block, metric


# ---------------------------------------------------------------------------
# Базовые тесты инициализации
# ---------------------------------------------------------------------------

def test_block_0x0a_init(block_0x0A_fixture):
    """Блок 0x0A инициализируется и привязан к vdo."""
    block, metric = block_0x0A_fixture
    assert block.vdo is not None
    assert block.type == 0x0A
    assert block.vdo.dbrev == metric["dbrev"]


def test_block_0x0a_no_dict(block_0x0A_fixture):
    """Проверяем, что блок 0x0A не создаёт __dict__ (использует __slots__)."""
    block, _ = block_0x0A_fixture
    assert not hasattr(block, "__dict__")


# ---------------------------------------------------------------------------
# lis3_poicat — чтение и кэширование
# ---------------------------------------------------------------------------

def test_block_0x0a_lis3_poicat_is_list(block_0x0A_fixture):
    """lis3_poicat возвращает экземпляр LIST."""
    block, metric = block_0x0A_fixture
    li = block.lis3_poicat
    assert isinstance(li, LIST)
    assert isinstance(li.ptr, int)
    assert isinstance(li.cnt, int)
    assert li.ptr == metric["lis3_poicat"]["ptr"]
    assert li.cnt == metric["lis3_poicat"]["cnt"]


def test_block_0x0a_lis3_poicat_cache(block_0x0A_fixture):
    """lis3_poicat кэшируется — повторный вызов возвращает тот же объект."""
    block, _ = block_0x0A_fixture
    li1 = block.lis3_poicat
    li2 = block.lis3_poicat
    assert li1 is li2


# ---------------------------------------------------------------------------
# iter_brifs() — итератор по BRIF_0x0A
# ---------------------------------------------------------------------------

def test_block_0x0a_iter_brifs_count(block_0x0A_fixture):
    """iter_brifs возвращает корректное количество BRIF."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    assert len(brifs) == metric["brif_count"]


def test_block_0x0a_iter_brif_name(block_0x0A_fixture):
    """Первый BRIF имеет корректное имя с языком."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    assert brifs[0].name == metric["first_brif_name"]


# ---------------------------------------------------------------------------
# read_item() — COUNTRY_INFO из BRIF
# ---------------------------------------------------------------------------

def test_block_0x0a_read_item_type(block_0x0A_fixture):
    """read_item возвращает объект с полями COUNTRY_INFO."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    item = block.read_item(brifs[0])
    assert hasattr(item, "en_region")
    assert hasattr(item, "is_left_hand")
    assert hasattr(item, "is_has_Deutch_Border")
    assert hasattr(item, "li_poicat")
    assert hasattr(item, "poi_categories")
    assert hasattr(item, "nxt_lev_chidx")


def test_block_0x0a_read_item_en_region(block_0x0A_fixture):
    """read_item возвращает корректный en_region."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    item = block.read_item(brifs[0])
    assert item.en_region.name == metric["first_en_region"]


def test_block_0x0a_read_item_flags(block_0x0A_fixture):
    """read_item возвращает корректные флаги is_left_hand и is_has_Deutch_Border."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    item = block.read_item(brifs[0])
    assert item.is_left_hand == metric["first_is_left_hand"]
    assert item.is_has_Deutch_Border == metric["first_is_has_Deutch_Border"]


def test_block_0x0a_read_item_li_poicat(block_0x0A_fixture):
    """read_item возвращает корректный li_poicat."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    item = block.read_item(brifs[0])
    assert item.li_poicat.ptr == metric["first_li_poicat"]["ptr"]
    assert item.li_poicat.cnt == metric["first_li_poicat"]["cnt"]


def test_block_0x0a_read_item_poi_categories(block_0x0A_fixture):
    """read_item создаёт корректное количество POI_CATEGORY."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    item = block.read_item(brifs[0])
    assert len(item.poi_categories) == metric["first_poi_categories"]
    for pcat in item.poi_categories:
        assert isinstance(pcat, POI_CATEGORY)


# ---------------------------------------------------------------------------
# get_chidx_nexlev() — FAR_LIST chidx городов
# ---------------------------------------------------------------------------

def test_block_0x0a_get_chidx_nexlev(block_0x0A_fixture):
    """block.get_chidx_nexlev(brif) возвращает FAR_LIST с ожидаемыми значениями."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    nxt = block.get_chidx_nexlev(brifs[0])
    expected = metric["first_nxt_lev_chidx"]
    assert isinstance(nxt, FAR_LIST)
    assert nxt.bladdr._raw == expected["bladdr_raw"]
    assert nxt.list.ptr == expected["list_ptr"]
    assert nxt.list.cnt == expected["list_cnt"]


def test_block_0x0a_get_chidx_nexlev_same_as_item(block_0x0A_fixture):
    """block.get_chidx_nexlev(brif) == item.nxt_lev_chidx с ожидаемыми значениями."""
    block, metric = block_0x0A_fixture
    brifs = list(block.iter_brifs(block.lis0_brif))
    expected = metric["first_nxt_lev_chidx"]
    item = block.read_item(brifs[0])
    nxt_from_method = block.get_chidx_nexlev(brifs[0])
    nxt_from_item = item.nxt_lev_chidx
    assert nxt_from_method.bladdr._raw == expected["bladdr_raw"]
    assert nxt_from_method.list.ptr == expected["list_ptr"]
    assert nxt_from_method.list.cnt == expected["list_cnt"]
    assert nxt_from_item.bladdr._raw == expected["bladdr_raw"]
    assert nxt_from_item.list.ptr == expected["list_ptr"]
    assert nxt_from_item.list.cnt == expected["list_cnt"]
