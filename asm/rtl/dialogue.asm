; Native dialogue hook for verified CT USA 1.0, ExHiROM.
exhirom

!text = $31
!text_tiles = $10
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
!glyph_data = $5E0000
!right_data = $5E2000
!width_table = $5E4000
!compact_offset = $5000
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
assert read4($C25E3B) == $688504A9
assert read4($C25E89) == $76B760A4
assert read4($C25F0C) == $688504A9
assert read4($C25F5A) == $76B760A4
assert read4($FDC281) == $8610DCA2
assert read4($FDC2AB) == $861394A2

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

org $C25E3B
    jml FaStart2bpp

org $C25E89
    jml FaRow2bpp

org $C25F0C
    jml FaStart4bpp

org $C25F5A
    jml FaRow4bpp

org $FDC281
    jsl FaTextMaskA
    nop

org $FDC2AB
    jsl FaTextMaskB
    nop

macro hook_name(address)
    assert read4(<address>) == $4CEB00A9
    org <address>
        jml FaName
        nop
        nop
endmacro

%hook_name($C25A46)
%hook_name($C25B35)
%hook_name($C25B50)
%hook_name($C25B6A)
%hook_name($C25B95)
%hook_name($C25BEF)

org $410000
; $02 xx sets the pen, $02 $01 restores the name pen, $02 $FF xx draws a narrow glyph.
; $02 $FE xx sets the pen after clearing a menu's reused text tiles.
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
    cmp #$FE
    beq .clear_menu_tiles
    cmp #$FD
    beq .next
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
.clear_menu_tiles:
    phy
    rep #$20
    lda #$0000
    ldy #$03FE
.clear:
    sta [!text_tiles],y
    dey
    dey
    bpl .clear
    inc !text
    sep #$20
    ply
    lda [!text]
    bra .set_pen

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
    asl
    asl
    sta !font
    clc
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
    ; Stock glyphs begin four scanlines into the first tile. Our bitmap
    ; starts at the top and uses all eight scanlines of both tiles.
    rep #$20
    lda $73
    sec
    sbc #$0008
    sta $73
    sep #$20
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

FaStart2bpp:
    jsr FaFirstTileRows
    jml $C25E3F

FaStart4bpp:
    jsr FaFirstTileRows
    jml $C25F10

FaFirstTileRows:
    jsr IsFaGlyph
    lda #$04
    bcc .set
    lda #$08
.set:
    sta $68
    rts

; Field HDMA uses two alternating tables. Once a textbox is fully open,
; start showing the text layer four lines earlier and keep its bottom edge.
FaTextMaskA:
    php
    pha
    ldx #$10E2
    jsr FaExtendTextMask
    pla
    plp
    ldx #$10DC
    stx $42
    rtl

FaTextMaskB:
    php
    pha
    ldx #$139A
    jsr FaExtendTextMask
    pla
    plp
    ldx #$1394
    stx $42
    rtl

FaExtendTextMask:
    lda.l $000127
    cmp #$28
    bne .done
    lda.l $000126
    cmp #$01
    beq .check
    cmp #$02
    bne .done
    ; A bottom-positioned box has one extra HDMA entry before the border.
    inx
    inx
    inx
.check:
    lda.l $7F0000,x
    cmp #$0A
    bne .done
    lda.l $7F0003,x
    cmp #$3C
    bne .done
    lda #$06
    sta.l $7F0000,x
    lda #$40
    sta.l $7F0003,x
.done:
    rts

; A 16-pixel glyph shifted within a tile can reach three destination bytes.
; Blend them for all custom glyphs and retain the stock path for native ones.
FaRow2bpp:
    jsr IsFaGlyph
    bcs FaBlendRow
    ldy $60
    lda [!font],y
    jml $C25E8D

FaRow4bpp:
    jsr IsFaGlyph
    bcs FaBlendRow
    ldy $60
    lda [!font],y
    jml $C25F5E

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
incsrc "variables.asm"
incsrc "battle.asm"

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
    beq .lookup_default
    cmp #$FD
    beq .lookup_default
    jmp .original
.lookup_default:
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
    ldy #$0001
    lda [!text],y
    cmp #$FD
    beq .original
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

assert pc() <= $412000
