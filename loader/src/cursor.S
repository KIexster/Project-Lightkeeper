// The cursor of the game window, for window.c, as Windows keeps one in a program: the hot spot (the tip, the corner of
// the picture), and then the picture itself, which begins after the 22 bytes of the header of the file.
.section .rdata,"dr"
.globl cursor_data, cursor_data_end
.p2align 4
cursor_data:
    .short 0, 0
    .incbin "cursor.cur", 22
cursor_data_end:
