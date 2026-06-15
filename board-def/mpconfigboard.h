// Board and hardware specific configuration
#define MICROPY_HW_BOARD_NAME "Waveshare RP2350-Touch-LCD-3.49"
#define PICO_FLASH_SIZE_BYTES (16 * 1024 * 1024)
#define MICROPY_HW_FLASH_STORAGE_BYTES (PICO_FLASH_SIZE_BYTES - (2 * 1024 * 1024))

// Keep machine.UART(0) defaults off GPIO 0/1 — those are the speaker amp
// enable and I2S data lines on this board. GPIO 12/13 are on the expansion pads.
#define MICROPY_HW_UART0_TX (12)
#define MICROPY_HW_UART0_RX (13)
#define MICROPY_HW_UART0_CTS (-1)
#define MICROPY_HW_UART0_RTS (-1)

// The vendor board header defines no default SPI; machine.SPI needs these.
// SPI0 defaults on the expansion pads, SPI1 defaults on the SD card slot.
#define MICROPY_HW_SPI0_SCK (18)
#define MICROPY_HW_SPI0_MOSI (19)
#define MICROPY_HW_SPI0_MISO (16)
#define MICROPY_HW_SPI1_SCK (26)
#define MICROPY_HW_SPI1_MOSI (27)
#define MICROPY_HW_SPI1_MISO (28)
