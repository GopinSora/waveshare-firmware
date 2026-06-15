/*
 * Waveshare MP3 Native C Extension for MicroPython
 *
 * Wraps the minimp3 decoder (https://github.com/lieff/minimp3, CC0) so
 * Python can stream MP3 files: feed compressed bytes in, get 16-bit PCM out.
 *
 * Note: mp3dec_decode_frame uses ~6.5KB of stack — the firmware is built
 * with PICO_STACK_SIZE 0x4000 to accommodate it.
 */
#include "py/runtime.h"
#include "py/obj.h"

#define MINIMP3_IMPLEMENTATION
#define MINIMP3_NO_STDIO
#define MINIMP3_NO_SIMD
#include "minimp3.h"

static mp3dec_t mp3d;

static mp_obj_t waveshare_mp3_init(void) {
    mp3dec_init(&mp3d);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(waveshare_mp3_init_obj, waveshare_mp3_init);

// decode(input_buf, offset, pcm_out) -> (frame_bytes, samples, hz, channels)
//   frame_bytes: compressed bytes consumed (0 = need more data)
//   samples: PCM samples decoded per channel (0 = junk skipped, no audio yet)
//   pcm_out must hold at least MAX_PCM_BYTES (4608) bytes
static mp_obj_t waveshare_mp3_decode(mp_obj_t in_obj, mp_obj_t off_obj, mp_obj_t pcm_obj) {
    mp_buffer_info_t inb, pcmb;
    mp_get_buffer_raise(in_obj, &inb, MP_BUFFER_READ);
    mp_get_buffer_raise(pcm_obj, &pcmb, MP_BUFFER_WRITE);
    mp_int_t off = mp_obj_get_int(off_obj);
    if (off < 0 || (size_t)off > inb.len) {
        mp_raise_ValueError(MP_ERROR_TEXT("offset out of range"));
    }
    if (pcmb.len < MINIMP3_MAX_SAMPLES_PER_FRAME * sizeof(mp3d_sample_t)) {
        mp_raise_ValueError(MP_ERROR_TEXT("pcm buffer too small"));
    }
    mp3dec_frame_info_t info;
    int samples = mp3dec_decode_frame(&mp3d, (const uint8_t *)inb.buf + off,
                                      inb.len - off, (mp3d_sample_t *)pcmb.buf, &info);
    mp_obj_t t[4] = {
        mp_obj_new_int(info.frame_bytes),
        mp_obj_new_int(samples),
        mp_obj_new_int(info.hz),
        mp_obj_new_int(info.channels),
    };
    return mp_obj_new_tuple(4, t);
}
static MP_DEFINE_CONST_FUN_OBJ_3(waveshare_mp3_decode_obj, waveshare_mp3_decode);

static const mp_rom_map_elem_t waveshare_mp3_module_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_waveshare_mp3) },
    { MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&waveshare_mp3_init_obj) },
    { MP_ROM_QSTR(MP_QSTR_decode), MP_ROM_PTR(&waveshare_mp3_decode_obj) },
    { MP_ROM_QSTR(MP_QSTR_MAX_PCM_BYTES), MP_ROM_INT(MINIMP3_MAX_SAMPLES_PER_FRAME * 2) },
};
static MP_DEFINE_CONST_DICT(waveshare_mp3_module_globals, waveshare_mp3_module_globals_table);

const mp_obj_module_t waveshare_mp3_user_cmodule = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&waveshare_mp3_module_globals,
};

MP_REGISTER_MODULE(MP_QSTR_waveshare_mp3, waveshare_mp3_user_cmodule);
