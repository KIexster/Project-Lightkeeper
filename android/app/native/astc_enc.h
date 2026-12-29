// A fast ASTC 4x4 encoder for textures that the phone's GPU cannot read (vk_bc.c)
#pragma once
#include <stdint.h>
void astc_enc_init(void);
void astc_encode_4x4(const uint8_t px[64], uint8_t out[16]);              // 16 RGBA8 pixels, row by row
bool astc_from_bc7_mode6(const uint8_t bc7[16], uint8_t out[16]);         // the blocks that can be taken over as they are
