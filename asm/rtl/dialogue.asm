; Native dialogue hook for verified CT USA 1.0, ExHiROM.
exhirom

!text = $31
!bank = $33
!pen = $34
!glyph = $35
!glyph_hi = $36
!font = $76
!font_bank = $78
!right = $79
!right_bank = $7B
!first_text_bank = $42
!menu_bank = $5F
!end_text_bank = $60
!glyph_data = $412000
!width_table = $413800
!right_data = $414000
!compact_offset = $7000
!compact_widths = !width_table+!compact_offset
!names = $413A00
!name_table_bytes = 12*9
!subptr = $37
!subbank = $39
!subleft = $3A
!name_end = $3B

assert read4($C25B06) == $31A7EB98
assert read4($C25DC4) == $35A520C2
assert read4($C25DFC) == $7885FFA9
assert read4($C25E1E) == $38EB00A9
assert read4($C25E89) == $76B760A4
assert read4($C25F5A) == $76B760A4

org $C25B06
    jml FaControl

org $C25DC4
    jml FaGlyph

org $C25DFC
    jsl FaFontBank
    nop
    nop

org $C25E1E
    jml FaAdvance

org $C25E89
    jml FaRow2bpp

org $C25F5A
    jml FaRow4bpp

macro hook_name(address)
    assert read4(<address>) == $4CEB00A9
    org <address>
        jml FaName
        nop
        nop
endmacro

%hook_name($C25B35)
%hook_name($C25B50)
%hook_name($C25B6A)
%hook_name($C25B95)
%hook_name($C25BEF)

assert read4($C2E5E4) == $8E5248A2
org $C2E5E4
    jsl FaClearMenu
    nop
    nop

org $410000
; $02 xx sets the pen, $02 $01 restores the name pen, $02 $FF xx draws a narrow glyph.
; $01 xx follows the game's existing wide-character dispatch.
FaControl:
    cpy #$0002
    bne .original
    lda !bank
    cmp #!first_text_bank
    bcc .original
    cmp #!end_text_bank
    bcs .original
    lda [!text]
    cmp #$FF
    beq .compact
    cmp #$01
    bne .set_pen
    lda !name_end
    beq .next
.set_pen:
    sta !pen
.next:
    rep #$20
    inc !text
    lda #$0000
    sep #$20
    jml $C258B2
.compact:
    rep #$20
    inc !text
    sep #$20
.original:
    tya
    xba
    lda [!text]
    jml $C25B0A

; Carry is set only for our wide glyphs. Accumulator is 8 bit.
IsFaGlyph:
    lda !glyph_hi
    beq .no
    cmp #$03
    bcs .no
    jsr IsNameBuffer
    bcs .yes
    lda !bank
    cmp #!first_text_bank
    bcc .no
    cmp #!end_text_bank
    bcs .no
.yes:
    sec
    rts
.no:
    clc
    rts

FaGlyph:
    jsr IsFaGlyph
    bcc .original
    rep #$20
    lda !glyph
    and #$00FF
    tax
    sep #$20
    jsr IsCustomForward
    bcs .positioned
    lda !glyph_hi
    cmp #$02
    beq .compact_width
    lda !pen
    sec
    sbc.l !width_table,x
    bra .set_pen
.compact_width:
    lda !pen
    sec
    sbc.l !compact_widths,x
.set_pen:
    sta !pen
.positioned:
    rep #$20
    txa
    asl
    asl
    asl
    sta $6C
    asl
    clc
    adc $6C
    adc.w #(!glyph_data&$FFFF)
    sta !font
    txa
    lsr
    asl
    asl
    asl
    sta $6C
    asl
    clc
    adc $6C
    adc.w #(!right_data&$FFFF)
    sta !right
    lda !glyph
    and #$FF00
    cmp #$0200
    bne .ready
    lda !font
    clc
    adc.w #!compact_offset
    sta !font
    lda !right
    clc
    adc.w #!compact_offset
    sta !right
.ready:
    jml $C25DE7
.original:
    rep #$20
    lda !glyph
    jml $C25DC8

FaFontBank:
    jsr IsFaGlyph
    bcc .original
    lda.b #(!glyph_data>>16)
    bra .set
.original:
    lda #$FF
.set:
    sta !font_bank
    sta !right_bank
    rtl

FaAdvance:
    jsr IsFaGlyph
    bcc .original
    jsr IsCustomForward
    bcc .done
    rep #$20
    lda !glyph
    and #$00FF
    tax
    sep #$20
    lda !glyph_hi
    cmp #$02
    beq .compact
    lda !pen
    clc
    adc.l !width_table,x
    bra .set_pen
.compact:
    lda !pen
    clc
    adc.l !compact_widths,x
.set_pen:
    sta !pen
.done:
    jml $C25E30
.original:
    lda #$00
    xba
    sec
    jml $C25E22

; Native left-to-right rows overwrite pixels to the right of their pen.
; For strings in the expansion, blend all three destination bytes instead.
FaRow2bpp:
    jsr IsRtlBank
    bcs FaBlendRow
    ldy $60
    lda [!font],y
    jml $C25E8D

FaRow4bpp:
    jsr IsRtlBank
    bcs FaBlendRow
    ldy $60
    lda [!font],y
    jml $C25F5E

IsRtlBank:
    lda !bank
    cmp #!menu_bank
    beq .no
    jmp IsFaBank
.no:
    clc
    rts

IsFaBank:
    lda !bank
    cmp #!first_text_bank
    bcc .done
    cmp #!end_text_bank
    bcs .no
    sec
.done:
    rts
.no:
    clc
    rts

FaBlendRow:
    ldy $60
    lda [!font],y
    sta $65
    lda [!right],y
    lsr $62
    bcc .even
    rol $62
    asl
    asl
    asl
    asl
    bra .shift_setup
.even:
    rol $62
    and #$F0
.shift_setup:
    sta $64
    stz $63
    ldx $6A
    beq .tile
.shift:
    lsr $65
    ror $64
    ror $63
    dex
    bne .shift
.tile:
    ldx $6E
    lda $14
    and #$0F
    beq .blend
    rep #$20
    txa
    clc
    adc #$0080
    tax
    sep #$20
.blend:
    ldy.w $5FE6,x
    lda $65
    ora [$73],y
    sta [$73],y
    ldy.w $5FE8,x
    lda $64
    ora [$73],y
    sta [$73],y
    ldy.w $5FEA,x
    lda $63
    ora [$73],y
    sta [$73],y
    jml $C25F06

incsrc "names.asm"

; Called at the start of the existing name substring. An explicit following
; pen command distinguishes an RTL name slot from an untouched fallback.
FaName:
    lda !subbank
    cmp #$7E
    bne .stock
    lda [!subptr]
    cmp #!first_name_code
    bcc .stock
    cmp #!last_name_code+1
    bcs .stock
    jmp FaMakeName
.stock:
    jsr IsFaBank
    bcs .custom_bank
    jmp .original
.custom_bank:
    lda [!text]
    cmp #$02
    beq .check_operand
    jmp .original
.check_operand:
    ldy #$0001
    lda [!text],y
    cmp #$01
    bne .original
    stz !name_end
    ldx #$0000
.find:
    rep #$20
    lda !subptr
    cmp.l !names,x
    sep #$20
    beq .candidate
    rep #$20
    txa
    clc
    adc #$000C
    tax
    sep #$20
    cpx.w #!name_table_bytes
    bcc .find
    bra .latin
.candidate:
    lda !subleft
    cmp.l !names+5,x
    bne .latin
    stx $6C
    ldy #$0000
.check:
    lda [!subptr],y
    cmp.l !names+6,x
    bne .latin
    inx
    iny
    tya
    cmp !subleft
    bcc .check
    ldx $6C
    rep #$20
    lda.l !names+2,x
    sta !subptr
    sep #$20
    lda #$41
    sta !subbank
    lda.l !names+4,x
    sta !subleft
    jmp FaMakeName
.latin:
    ldy #$0000
.measure:
    rep #$20
    lda [!subptr],y
    and #$00FF
    sec
    sbc #$00A0
    tax
    sep #$20
    lda !pen
    sec
    sbc.l $C260E6,x
    sta !pen
    iny
    tya
    cmp !subleft
    bcc .measure
    lda !pen
    sta !name_end
.original:
    lda #$00
    xba
    jml $C25BF5

; The mode-description thread otherwise keeps old font bitmap pixels
; when changing between ACTIVE and WAIT. Preserve its destination setup.
FaClearMenu:
    rep #$20
    lda #$0000
    ldx #$03FE
.clear:
    sta.l $7E5E00,x
    dex
    dex
    bpl .clear
    sep #$20
    ldx #$5248
    stx.w $0DC5
    rtl

assert pc() <= $412000
