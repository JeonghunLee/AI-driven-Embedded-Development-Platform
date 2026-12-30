"""Send bytes on SPI or I2C with a Digilent device, and return the answer. It drives pins with 3.3 V.

It is apart from digilent.py, which only measures. The caller checks allow_outputs and input_only_pins before.
"""

import sys
from ctypes import byref, c_double, c_int, c_ubyte

from mcp.server.mcpserver.exceptions import ToolError

from sub_mcp.equipment.digilent import Digilent

IDLE_HIGH_IMPEDANCE = 3  # DwfDigitalOutIdleZet


def _release(scope: Digilent, measuring_failed: bool) -> None:
    """Let go of all pins, whatever happened before."""
    failed = []
    for function, *values in (("FDwfDigitalSpiReset",), ("FDwfDigitalI2cReset",), ("FDwfDigitalOutReset",), ("FDwfDigitalOutConfigure", c_int(0))):
        try:
            scope._call(function, scope._handle, *values)
        except ToolError as error:
            failed.append(error)
    if failed and not measuring_failed:
        raise failed[0]


def spi(scope: Digilent, clock: int, mosi: int, miso: int, select: int, data: bytes, hertz: float) -> bytes:
    """Return what the device has sent at the same time: as many bytes as data has. Mode 0, highest bit first, 8 bits."""
    call, handle = scope._call, scope._handle
    try:
        call("FDwfDigitalSpiReset", handle)
        call("FDwfDigitalSpiFrequencySet", handle, c_double(hertz))
        call("FDwfDigitalSpiClockSet", handle, c_int(clock))
        for line, pin in ((0, mosi), (1, miso)):
            call("FDwfDigitalSpiDataSet", handle, c_int(line), c_int(pin))
            call("FDwfDigitalSpiIdleSet", handle, c_int(line), c_int(IDLE_HIGH_IMPEDANCE))
        call("FDwfDigitalSpiModeSet", handle, c_int(0))
        call("FDwfDigitalSpiOrderSet", handle, c_int(1))
        call("FDwfDigitalSpiSelectSet", handle, c_int(select), c_int(1))
        received = (c_ubyte * len(data))()
        sent = (c_ubyte * len(data)).from_buffer_copy(data)
        call("FDwfDigitalSpiWriteRead", handle, c_int(1), c_int(8), sent, c_int(len(data)), received, c_int(len(data)))
        return bytes(received)
    finally:
        _release(scope, sys.exc_info()[0] is not None)


def i2c(scope: Digilent, scl: int, sda: int, address: int, data: bytes, read: int, hertz: float) -> bytes:
    """Write data to a 7-bit address, then read. The bus needs pull-up resistors."""
    call, handle = scope._call, scope._handle
    free, refused = c_int(), c_int()
    try:
        call("FDwfDigitalI2cReset", handle)
        call("FDwfDigitalI2cRateSet", handle, c_double(hertz))
        call("FDwfDigitalI2cSclSet", handle, c_int(scl))
        call("FDwfDigitalI2cSdaSet", handle, c_int(sda))
        call("FDwfDigitalI2cClear", handle, byref(free))
        if not free.value:
            raise ToolError("The I2C bus is not idle. Check the pull-up resistors on SCL and SDA, and the power of the board.")
        received, sent = (c_ubyte * max(read, 1))(), (c_ubyte * max(len(data), 1))(*data)
        if data and read:
            call("FDwfDigitalI2cWriteRead", handle, c_ubyte(address << 1), sent, c_int(len(data)), received, c_int(read), byref(refused))
        elif read:
            call("FDwfDigitalI2cRead", handle, c_ubyte(address << 1), received, c_int(read), byref(refused))
        else:
            call("FDwfDigitalI2cWrite", handle, c_ubyte(address << 1), sent, c_int(len(data)), byref(refused))
        if refused.value:
            raise ToolError(f"The device at {address:#04x} has not acknowledged byte {refused.value}. Check the address and the wires.")
        return bytes(received[:read])
    finally:
        _release(scope, sys.exc_info()[0] is not None)
