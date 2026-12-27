/* A Digilent device for the tests, without hardware. Channel 1 has 3.3 V, channel 2 a square wave of 1 kHz.
   Only SPI and I2C drive pins. They are noted in "calls" when they begin, and "free" when all pins are released.
   FAKE_DWF is a folder: the file "calls" logs openings and closings; the files "absent", "used", and "broken" change
   what the device does. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static double rate = 1e6, range = 5, level = 0;
static int samples = 8192, trigger = 0, trigger_channel = 0;

static char *path(const char *name) {
    static char text[4096];
    snprintf(text, sizeof text, "%s/%s", getenv("FAKE_DWF"), name);
    return text;
}
static int is(const char *name) { return access(path(name), F_OK) == 0; }
static void note(const char *text) {
    FILE *file = fopen(path("calls"), "a");
    fprintf(file, "%s\n", text);
    fclose(file);
}
static double limit(double value) { return fmax(-range / 2, fmin(range / 2, value)); }

int FDwfGetLastErrorMsg(char *text) { strcpy(text, "device lost\n"); return 1; }
int FDwfEnum(int filter, int *count) { *count = is("absent") ? 0 : is("two") ? 2 : 1; return 1; }
int FDwfEnumSN(int index, char *text) { sprintf(text, "SN:TEST%d", index); return 1; }
int FDwfEnumDeviceIsOpened(int index, int *used) { *used = is("used"); return 1; }
int FDwfDeviceOpen(int index, int *handle) { *handle = 7 + index; note(index ? "open 1" : "open 0"); return 1; }
int FDwfDeviceClose(int handle) { note("close"); return 1; }
int FDwfAnalogInChannelCount(int handle, int *count) { *count = 2; return 1; }
int FDwfAnalogInBufferSizeInfo(int handle, int *low, int *high) { *low = 16; *high = 8192; return 1; }
int FDwfAnalogInFrequencyInfo(int handle, double *low, double *high) { *low = 0.02; *high = 1e8; return 1; }
int FDwfAnalogInChannelEnableSet(int handle, int channel, int on) { return 1; }
int FDwfAnalogInChannelOffsetSet(int handle, int channel, double volt) { return volt == 0; }
int FDwfAnalogInChannelRangeSet(int handle, int channel, double volt) { range = volt; return 1; }
int FDwfAnalogInAcquisitionModeSet(int handle, int mode) { return mode == 0; }
int FDwfAnalogInFrequencySet(int handle, double value) { rate = value; return 1; }
int FDwfAnalogInFrequencyGet(int handle, double *value) { *value = rate; return 1; }
int FDwfAnalogInBufferSizeSet(int handle, int count) { samples = count; return 1; }
int FDwfAnalogInTriggerSourceSet(int handle, unsigned char source) { trigger = source; return 1; }
int FDwfAnalogInTriggerAutoTimeoutSet(int handle, double seconds) { return seconds == 0; }
int FDwfAnalogInTriggerTypeSet(int handle, int type) { return type == 0; }
int FDwfAnalogInTriggerChannelSet(int handle, int channel) { trigger_channel = channel; return 1; }
int FDwfAnalogInTriggerLevelSet(int handle, double volt) { level = volt; return 1; }
int FDwfAnalogInTriggerConditionSet(int handle, int slope) { return slope == 0 || slope == 1; }
int FDwfAnalogInTriggerPositionSet(int handle, double seconds) { return 1; }
int FDwfAnalogInConfigure(int handle, int configure, int start) { return !is("broken"); }
int FDwfAnalogInStatus(int handle, int read, unsigned char *state) {
    int edge = trigger_channel == 1 && level > 0 && level < 3;
    *state = trigger == 0 || edge ? 2 : 1;
    return 1;
}
int FDwfAnalogInStatusData(int handle, int channel, double *values, int count) {
    if (count != samples) return 0;
    for (int i = 0; i < count; i++)
        values[i] = limit(channel == 0 ? 3.3 : fmod(i / rate, 1e-3) < 0.5e-3 ? 3 : 0);
    return 1;
}

/* Logic: DIO0 has a square wave of 1 kHz, DIO3 is always high, all others are low. */
static unsigned divider = 1;
static int words = 4096;
int FDwfDigitalInReset(int handle) { return 1; }
int FDwfDigitalInInternalClockInfo(int handle, double *hertz) { *hertz = 1e8; return 1; }
int FDwfDigitalInSampleFormatSet(int handle, int bits) { return bits == 16; }
int FDwfDigitalInBufferSizeInfo(int handle, int *high) { *high = 4096; return 1; }
int FDwfDigitalInDividerSet(int handle, unsigned value) { divider = value; return 1; }
int FDwfDigitalInBufferSizeSet(int handle, int count) { words = count; return count <= 4096; }
int FDwfDigitalInTriggerPositionSet(int handle, unsigned count) { return 1; }
int FDwfDigitalInConfigure(int handle, int configure, int start) { return !is("broken"); }
int FDwfDigitalInStatus(int handle, int read, unsigned char *state) { *state = 2; return 1; }
int FDwfDigitalInStatusData(int handle, unsigned short *data, int bytes) {
    if (bytes != 2 * words) return 0;
    for (int i = 0; i < words; i++)
        data[i] = 8 | (fmod(i * divider / 1e8, 1e-3) >= 0.5e-3);
    return 1;
}

/* SPI: a flash that answers 9f with its ID, ef 40 18. I2C: a sensor at 0x68 whose register 0x75 has the value 0x68. */
static int driven = 0;
static void drive(void) { if (!driven) note("drive"); driven = 1; }
int FDwfDigitalSpiReset(int handle) { return 1; }
int FDwfDigitalSpiFrequencySet(int handle, double hertz) { return hertz > 0; }
int FDwfDigitalSpiClockSet(int handle, int pin) { return pin == 0; }
int FDwfDigitalSpiDataSet(int handle, int line, int pin) { return pin == line + 1; }
int FDwfDigitalSpiIdleSet(int handle, int line, int idle) { return idle == 3; }
int FDwfDigitalSpiModeSet(int handle, int mode) { return mode == 0; }
int FDwfDigitalSpiOrderSet(int handle, int order) { return order == 1; }
int FDwfDigitalSpiSelectSet(int handle, int pin, int level) { return pin == 3 && level == 1; }
int FDwfDigitalSpiWriteRead(int handle, int type, int bits, unsigned char *sent, int count, unsigned char *got, int size) {
    static const unsigned char id[] = {0, 0xef, 0x40, 0x18};
    drive();
    for (int i = 0; i < size; i++) got[i] = sent[0] == 0x9f && i < 4 ? id[i] : 0xff;
    return type == 1 && bits == 8 && !is("broken");
}
static int reg = 0;
int FDwfDigitalI2cReset(int handle) { return 1; }
int FDwfDigitalI2cRateSet(int handle, double hertz) { return hertz > 0; }
int FDwfDigitalI2cSclSet(int handle, int pin) { return pin == 4; }
int FDwfDigitalI2cSdaSet(int handle, int pin) { return pin == 5; }
int FDwfDigitalI2cClear(int handle, int *free) { *free = !is("no-pull-up"); return 1; }
int FDwfDigitalI2cWrite(int handle, unsigned char address, unsigned char *data, int count, int *refused) {
    drive();
    *refused = address >> 1 != 0x68;
    if (count) reg = data[0];
    return 1;
}
int FDwfDigitalI2cRead(int handle, unsigned char address, unsigned char *data, int count, int *refused) {
    drive();
    *refused = address >> 1 != 0x68;
    for (int i = 0; i < count; i++) data[i] = reg == 0x75 ? 0x68 : 0;
    return 1;
}
int FDwfDigitalI2cWriteRead(int handle, unsigned char address, unsigned char *out, int sent, unsigned char *in, int count, int *refused) {
    return FDwfDigitalI2cWrite(handle, address, out, sent, refused) && FDwfDigitalI2cRead(handle, address, in, count, refused);
}
int FDwfDigitalOutReset(int handle) { return 1; }
int FDwfDigitalOutConfigure(int handle, int start) { if (driven && !start) note("free"); driven = 0; return 1; }
