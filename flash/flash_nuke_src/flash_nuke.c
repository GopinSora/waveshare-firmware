// flash_nuke.c — erases the entire 16 MB QSPI flash, then returns to BOOTSEL.
// Runs from RAM (copy_to_ram) so it can erase the region it booted from.
// After running, the board is blank and waiting for the next UF2.
#include "pico/stdlib.h"
#include "hardware/flash.h"
#include "hardware/sync.h"
#include "pico/bootrom.h"

int main(void) {
    const uint32_t flash_size = 16 * 1024 * 1024;  // PY25Q128 = 16 MB
    uint32_t ints = save_and_disable_interrupts();
    flash_range_erase(0, flash_size);
    restore_interrupts(ints);
    reset_usb_boot(0, 0);
    while (1) {
        tight_loop_contents();
    }
    return 0;
}
