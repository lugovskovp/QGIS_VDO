"""


"""
from pathlib import Path

import zlib             # распаковка архивов типа 2 и 3

from typing import TYPE_CHECKING, Union, Type, TypeVar, overload

if TYPE_CHECKING:
    # Этот блок видит только Pylance, интерпретатор Python его игнорирует
    from _typeshed import ReadableBuffer  # pragma: no cover
else:
    # Запасной вариант для рантайма, чтобы не было NameError
    ReadableBuffer = bytes


# from QGIS_VDO.vdo.consts import struct_UINT

# from vdo.enums import BlockType
from QGIS_VDO.vdo.datatypes import BYTESTRUCT, BLADDR, BLSTART, LIST, FAR_LIST, CH_IDX, PTR
from QGIS_VDO.vdo.datatypes import MAX_STR_LEN
from QGIS_VDO.vdo.geotypes import COORD
# from QGIS_VDO.vdo.enums import BlockType

ZLIB_BEGIN_OFFSET = 8         # for archive type 2
BLOCK_0x12_SIZE = 0x800
ZERO_DWORD = "\x00" * 4       # Быстрее использовать байтовую строку изначально


# Выносим декомпрессоры на уровень модуля
def _decompress_zlib(buffer: memoryview, head: BLSTART, vdo) -> bytearray:
    max_bufsize = head.segcnt * vdo.segsize
    unarc_raw = bytearray(buffer[:ZLIB_BEGIN_OFFSET])
    unarc_raw += zlib.decompress(buffer[ZLIB_BEGIN_OFFSET:], bufsize=max_bufsize)
    return unarc_raw


# Мапа стратегий: arch_type -> функция обработки
COMPRESSION_REGISTRY = {
    2: _decompress_zlib,
    3: _decompress_zlib,
}

# Множество для молниеносной рантайм-проверки (O(1))
_VALID_STRUCTS = {BLADDR, FAR_LIST, LIST, PTR, COORD, CH_IDX}

# Отдельные TypeVar для структур с контекстом VDO и без него
T_Context = TypeVar('T_Context', BLADDR, FAR_LIST, LIST, PTR)
T_NoContext = TypeVar('T_NoContext', COORD, CH_IDX)


class block_base(BYTESTRUCT):
    """Родительский класс для любого блока данных карты."""

    __slots__ = ('vdo', 'is_unpacked', '_head_cached', 'type', 'type_name')

    def __init__(self, addr: BLADDR) -> None:
        # Валидация на входе (теперь строго ожидаем BLADDR, так как get_block его гарантирует)
        if not isinstance(addr, BLADDR):
            raise TypeError(f"addr must be BLADDR, got {type(addr)}")
            
        if addr.isZero or addr.vdo.is_empty:
            raise ValueError(
                f"Cannot initialize block from zero address: {addr.isZero}, "
                f"or empty VDO: {addr.vdo.is_empty} context"
            )

        self.vdo = addr.vdo
        self.is_unpacked = True
        self._head_cached = None

        # Вычисление смещения и размера буфера (напрямую через слот is_single)
        if self.vdo.is_single:   # одиночный файл
            self.vdo.file_size = addr.sizeofblock
            offset = 0
            size = self.vdo.file_size  # Слот file_size содержит точный размер этого БЛОКА в байтах
        else:
            offset = addr.offset
            size = BLOCK_0x12_SIZE if addr.blocknumber == 0 else addr.sizeofblock
            
        # Чтение буфера
        buffer = self.vdo.read(offset, size)
        
        if not buffer:
            super().__init__(b"")
            self.is_unpacked = False
            return

        if self.vdo.is_single:  # одиночный файл
            # Если одиночный файл (fixture) физически обрезан, добить нулями до segsize * blocksize
            # self.vdo : VDO_FILE
            buffer = buffer + b'\x00' * (addr.sizeofblock - len(buffer))

        # Парсинг заголовка
        temp_view = memoryview(buffer)
        head_obj = BLSTART(temp_view[:BLSTART.size], self.vdo)
        self._head_cached = head_obj

        self.type = head_obj.bltype.value
        self.type_name = head_obj.bltype.value

        # Диспетчеризация распаковки (Паттерн Стратегия)
        arch_type = head_obj.arch_type
        
        if arch_type == 0:
            super().__init__(buffer)
            return

        decoder = COMPRESSION_REGISTRY.get(arch_type)
        if decoder is None:
            super().__init__(buffer)
            self.is_unpacked = False
            return

        try:
            unpacked_data = decoder(temp_view, head_obj, self.vdo)
            super().__init__(unpacked_data)
        except (zlib.error, ValueError):
            super().__init__(buffer)
            self.is_unpacked = False

    @property
    def head(self) -> BLSTART:
        return self._head_cached

    @property
    def dbrev(self) -> int:
        return self.vdo.dbrev

    @property
    def segsize(self) -> int:
        return self.vdo.segsize

    @property
    def size(self) -> int:
        return self.vdo.segsize * self.head.bladdr.segcnt

    def __repr__(self) -> str:
        if not self.head:
            return "NO_HEAD"
        packed = '@ ' if self.head.arch_type else ''
        return f"{packed}{repr(self.head)}"

    def ptr_bits_needed(self) -> int:
        """
        tnx fdemusso: numero di bit per rappresentare 0..n-1, aritmetica a 16 bit.
        Максимальная длинна указателя в битах (по размеру распакованного блока, если на 1 меньше - word wrap align)
        self._const_segsize * self.unarc_segcn Максимально возможное значение адреса; 2 -> 0x800*2-1=0xfff
        """
        n = self.head.sizeofblock
        v = n & 0xFFFF
        if v == 1:          # no cov: Если РАЗМЕР БЛОКА в байтах равен единице )))))
            return 1
        v = (v - 1) & 0xFFFF
        out = 0
        while v:
            v >>= 1
            out += 1
        return out

    def offset_next(self) -> Union[int, None]:
        if self.vdo.is_single:
            # Для одиночного файла следующего блока в рамках структуры просто не существует
            return None
            
        res = self.head.bladdr.offset + self.size
        if res < self.vdo.file_size:
            return res
        return None      # это был последний блок, следущего нет

    # --- Универсальный интерфейс чтения вместо 6 дубликатов ---

    # --- Точная типизация фабрики через сигнатуры перегрузки ---
    @overload
    def read_struct(self, offset: int, struct_cls: Type[T_Context]) -> T_Context: ...    # noqa # pragma: no cover
    
    @overload
    def read_struct(self, offset: int, struct_cls: Type[T_NoContext]) -> T_NoContext: ...    # noqa # pragma: no cover

    def read_struct(self, offset: int, struct_cls: type) -> any:
        """Быстрое чтение строго ограниченного списка структур по смещению."""
        # if not isinstance(offset, int):
        #     raise TypeError(f"Смещение должно быть int, получено {type(offset).__name__}")

        if struct_cls not in _VALID_STRUCTS:
            raise TypeError(f"Класс {struct_cls.__name__} не разрешен для чтения через read_struct")
        
        raw_bytes = self.read(offset, struct_cls.size)
        try:
            # Для классов, требующих контекст VDO (BLADDR, LIST и т.д.)
            return struct_cls(raw_bytes, self.vdo)
        except TypeError:
            # Для простых структур геометрии (COORD, CH_IDX)
            return struct_cls(raw_bytes)

    # --- Сахар для обратной совместимости (теперь со 100% точной типизацией) ---
    def read_bladdr(self, offset: int) -> BLADDR: return self.read_struct(offset, BLADDR)   # noqa
    def read_farlist(self, offset: int) -> FAR_LIST: return self.read_struct(offset, FAR_LIST)   # noqa
    def read_list(self, offset: int) -> LIST: return self.read_struct(offset, LIST)   # noqa
    def read_ptr(self, offset: int) -> PTR: return self.read_struct(offset, PTR)   # noqa
    def read_coord(self, offset: int) -> COORD: return self.read_struct(offset, COORD)   # noqa
    def read_ch_idx(self, offset: int) -> CH_IDX: return self.read_struct(offset, CH_IDX)   # noqa

    def read_li_str(self, ptr_list_str: int) -> str:
        li = self.read_list(ptr_list_str)
        return bytes(self.read(li.ptr, li.cnt - 1)).decode('latin-1')

    def read_str(self, offset: int) -> str:
        # Быстрая отсечка для корректного нуля или None
        if not offset:
            return ''
            
        try:
            # Пробуем прочитать строку через родительский метод
            return super().read_str(offset, MAX_STR_LEN)
        except TypeError:
            # Если пришла строка "0" или другой невалидный тип —
            # бизнес-логика гасит ошибку и безопасно отдает пустую строку
            raise TypeError("TypeError read_str")

    def toc_li(self, n: int) -> LIST:
        """
        Return TOC list number n
        """
        return self.read_list(0x8 + n * 4)

    def write_raw(self, name: str = "_base_block.bin") -> None:    # no cov
        if not Path(name).parent.exists():
            return

        try:
            with open(name, "wb") as f:
                f.write(self._raw)
        except PermissionError:         # pragma: no cover
            print(f"Ошибка прав доступа записи _base_block.bin {str(self)}")


# --------------------------------------------------------
if __name__ == "__main__":
    from QGIS_VDO.vdo import VDO_FILE

    fpath = 'c:\\DIY\\VDO\\db_src\\NAV_DB\\carindb'
    vdo = VDO_FILE(fpath)

    bla12 = BLADDR(b'\x00\x00\x00\x01', vdo)
    bla13 = BLADDR(b'\x00\x00\x01\x01', vdo)

    bb12 = block_base(bla12)
    bb13 = block_base(bla13)

    pass
