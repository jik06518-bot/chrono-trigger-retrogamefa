; Native six-byte name storage, Persian keyboard and contextual dialogue.
!first_name_code = $70
!last_name_code = $9E
!keyboard_rom = $415000
!keyboard_vram = $1B00
!keyboard_size = $0600
!name_table = $415600
!space_glyph = $4157F0
!first_tile = $01B0
!grid_tile = $0300
!grid_rom = $C000
!grid_size = $1800
!name_buf = $0240
!digit0 = $95
!name_editor = $0F00
!name_preview = $9890
!ui_tiles = $5C0000
!ui_names = $2000
!ui_transfers = $5C2100
!ui_slots = $5C2200
!ui_overrides = $5D0000
!equipment_slots = $5C4E00

pushpc
assert read4($C29837) == $10A220E2
org $C29837
    jml FaLoadKeyboard
    nop

assert read4($C2E419) == $64E54520
org $C2E419
    jml FaKeyboardGrid

assert read4($C2E330) == $FFC9ACBF
org $C2E330
    jml FaKeyboardKey

assert read4($C2F04A) == $AB7E7EF4
org $C2F04A
    jml FaMenuName
    nop

assert read1($C2E2A7) == $07
org $C2E2A7
    db $04                      ; wrap to the fifth row

assert read1($C2E2AF) == $08
org $C2E2AF
    db $05

assert read4($C2E356) == $690A0A0A
org $C2E356
    jml FaNameCursor
    nop

assert read4($C2E5A5) == $CE9AA27B
org $C2E5A5
    jml FaBattleTileQueue

assert read4($C2EF7E) == $00B920E2
org $C2EF7E
    jml FaSmallText
    nop

assert read4($C2A405) == $E6ECAC20
assert read1($C2A409) == $02
org $C2A405
    jml FaHighlightEquipment
    nop

pullpc

; Menu graphics initialize under forced blank. Upload 48 tiles into the
; gap between the battle-mode $1B00 tile end and $1E00 window graphics.
FaLoadKeyboard:
    lda.w #$1801
    sta.l $004300
    lda.w #(!keyboard_rom&$FFFF)
    sta.l $004302
    lda.w #!keyboard_size
    sta.l $004305
    sep #$20
    lda.b #(!keyboard_rom>>16)
    sta.l $004304
    lda #$80
    sta.l $002115
    rep #$20
    lda.w #!keyboard_vram
    sta.l $002116
    sep #$20
    lda #$01
    sta.l $00420B
    lda $67
    cmp #$0E                     ; load screen after resetting with SRAM
    beq +
    cmp #$0D
    bcs .ready
+
    lda.b #(!ui_tiles>>16)
    sta.l $004304
    rep #$20
    ldx #$0000
.range:
    lda.l !ui_transfers+2,x
    beq .complete
    sta.l $004305
    lda.l !ui_transfers,x
    sta.l $004302
    lda.l !ui_transfers+4,x
    sta.l $002116
    sep #$20
    lda #$01
    sta.l $00420B
    rep #$20
    txa
    clc
    adc #$0006
    tax
    bra .range
.complete:
    sep #$20
.ready:
    ldx #$0010
    jml $C2983C

; Lookup overrides by the native menu string pointer. Keep the original
; interpreter and its number, cursor, icon and layout control bytes.
FaSmallText:
    sep #$20
    lda $67
    cmp #$0E                     ; load screen after resetting with SRAM
    beq +
    cmp #$0D
    bcs .native
+
    phb
    pla
    cmp #$FF
    beq .lookup
    cmp #$C2
    bne .item
    cpy #$A3BA
    bcc .native
    cpy #$A3E2
    bcc .lookup
    bra .native
.item:
    cmp #$CC
    bne .native
    cpy #$0B5E
    bcc .native
    cpy #$1ACB
    bcs .native
.lookup:
    phx
    tyx
    lda.l !ui_overrides,x
    plx
    cmp #$00
    beq .native
    cmp #$FF
    beq .blank
    jsr FaWriteUiTile
    iny
    dec $87
    bne FaSmallText
    jml $C2EF96
.native:
    lda.w $0000,y
    jml $C2EF83
.blank:
    ; Enter the native glyph writer with Z clear.
    ora #$FF
    jml $C2EF83

FaWriteUiTile:
    phx
    rep #$20
    and #$00FF
    asl
    ; The equipment picker scrolls independently on 2bpp BG3.
    cpx #$4E00
    bcc .regular
    cpx #$5600
    bcs .regular
    tax
    lda.l !equipment_slots,x
    bra .put
.regular:
    tax
    lda.l !ui_slots,x
.put:
    sep #$20
    plx
    sta.l $7E0000,x
    xba
    pha
    lda $7E
    and #$FC
    ora $01,s
    sta.l $7E0001,x
    pla
    inx
    inx
    rts

; Equipment highlighting changes the palette on both rows. Keep the
; high two bits of each tile index so Persian cells stay in their bank.
FaHighlightEquipment:
    php
    sep #$30
    tay
    rep #$10
    xba
    and #$FC
    pha
    ldx $61
.column:
    lda.l $7E0001,x
    and #$03
    ora $01,s
    sta.l $7E0001,x
    lda.l $7E0041,x
    and #$03
    ora $01,s
    sta.l $7E0041,x
    inx
    inx
    dey
    bne .column
    pla
    plp
    inc $02
    jml $C2A40A

FaKeyboardGrid:
    stz $7E
    rep #$30
    lda #$0000
    jsr FaQueueTiles
    lda #$0010
    jsr FaQueueTiles
    ldx #$0000
    ldy #$30CC
    lda #$0005
    sta $00
.row:
    lda #$000A
    sta $02
.key:
    lda.l $FFC9AC,x
    and #$00FF
    cmp #$00EF
    beq .space
    cmp #$00FE
    beq .no_key
    sec
    sbc.w #!first_name_code
    asl
    asl
    clc
    adc.w #!grid_tile
    bra .put
.space:
    lda.w #!grid_tile+(47*4)
    bra .put
.no_key:
    lda #$00FF
    sta.w $0000,y
    sta.w $0002,y
    sta.w $0040,y
    sta.w $0042,y
    bra .advance
.put:
    sta.w $0000,y
    inc
    sta.w $0002,y
    inc
    sta.w $0040,y
    inc
    sta.w $0042,y
.advance:
    iny
    iny
    iny
    iny
    inx
    dec $02
    bne .key
    tya
    clc
    adc #$0058
    tay
    dec $00
    bne .row
    iny
    iny
    iny
    iny
    ldx #$0160
    lda #$0004
    sta $00
.guide_row:
    lda #$0010
    sta $02
.guide_tile:
    txa
    sta.w $0000,y
    inx
    iny
    iny
    dec $02
    bne .guide_tile
    tya
    clc
    adc #$0020
    tay
    dec $00
    bne .guide_row
    jml $C2E433

FaBattleTileQueue:
    rep #$30
    lda #$0008
    jsr FaQueueTiles
    ; One clear row separates the heading from the full-width subtitle.
    ldx #$0016
    lda #$00FF
.clear:
    sta.w $2F54,x
    dex
    dex
    bpl .clear
    ldx #$2F94
    ldy #$000C
    lda #$0198
    jsr .option
    ldx #$30DA
    ldy #$0006
    lda #$01B0
    jsr .option
    ldx #$315A
    ldy #$0005
    lda #$01BC
    jsr .option
    sep #$20
    tdc
    ldx #$CE9A
    jml $C2E5A9
.option:
    sty $00
.tile:
    sta.w $0000,x
    pha
    clc
    adc $00
    sta.w $0040,x
    pla
    inc
    inx
    inx
    dey
    bne .tile
    rts

; Append the menu's native eight-byte VRAM DMA record.
FaQueueTiles:
    tax
    lda.w $0D11
    and #$00FF
    tay
    lda.l FaTileRecords,x
    sta.w $0C00,y
    lda.l FaTileRecords+2,x
    sta.w $0C02,y
    lda.l FaTileRecords+4,x
    sta.w $0C04,y
    lda.l FaTileRecords+6,x
    sta.w $0C06,y
    tya
    clc
    adc #$0008
    sep #$20
    sta.w $0D11
    rep #$20
    rts

FaTileRecords:
    ; Portraits occupy $201-$2FC. Window graphics start at $3DC.
    dw !grid_tile*16, !grid_rom
    db $41
    dw !grid_size
    db $00
    dw !keyboard_vram, $6800
    db $41
    dw $02C0
    db $00
    dw $1600, $4600
    db $5C
    dw $0800
    db $00
    dw $1A00, $9890
    db $7E
    dw $0140
    db $00
    dw $7200, $2E00
    db $5C
    dw $0100
    db $00

FaNameCursor:
    asl
    asl
    asl
    eor #$FF
    sec
    adc #$BC
    jml $C2E35B

FaKeyboardKey:
    lda.l $FFC9AC,x
    cmp #$FE
    beq .ignore
    ldy.w $0F06
    bne .enter
    cmp #$EF
    beq .ignore
    stz.w $0F01
    stz.w $0F02
    stz.w $0F03
    stz.w $0F04
    stz.w $0F05
.enter:
    jml $C2E334
.ignore:
    jml $C2E348

; The stock name drawer has already allocated five tiles and saved
; caller registers. The editor uses a two-row preview, other menus use
; the single-row contextual atlas.
FaMenuName:
    pea $7E7E
    plb
    plb
    sep #$20
    lda.w $0000,y
    cmp #!first_name_code
    bcc .default
    cmp #!last_name_code+1
    bcc .persian
.default:
    cpy #!name_editor
    beq .editor_default
    jmp FaDefaultMenuName
.editor_default:
    jsr FaEditorDefault
    bcs .persian
    ; The stock one-row drawer also handles the cleared name field.
    ; Remove the upper row of our two-row preview when falling back to it.
    rep #$20
    phx
    phy
    ldy #$0005
    lda #$00FF
.clear_top:
    sta.l $7DFFC0,x
    inx
    inx
    dey
    bne .clear_top
    ply
    plx
    sep #$20
.stock:
    jml $C2F04F
.persian:
    cpy #!name_preview
    beq .preview
    cpy #!name_editor
    beq .preview
    jmp FaConnectedMenuName
.preview:
    rep #$20
    pei ($00)
    pei ($02)
    pei ($04)
    sty $00
    stz $02
    phy
    sep #$20
.count:
    lda.w $0000,y
    beq .right
    cmp #$FF
    beq .right
    iny
    inc $02
    lda $02
    cmp #$05
    bcc .count
.right:
    ply
    rep #$20
    jsr FaDrawNamePreview
.finish:
    rep #$20
    pla
    sta $04
    pla
    sta $02
    pla
    sta $00
    sep #$20
    jml $C2F05F

; Display the stock name in Persian until the player enters a custom one.
; The native name field retains its bytes for the separate battle renderer.
FaEditorDefault:
    phx
    rep #$20
    jsr FaFindDefault
    bcc .done
    lda.l !names+2,x
    tax
    lda.l $410000,x
    sta.w !name_preview
    lda.l $410002,x
    sta.w !name_preview+2
    lda.l $410004,x
    sta.w !name_preview+4
    ldy #!name_preview
.done:
    sep #$20
    plx
    rts

FaFindDefault:
    ldx #$0000
.find:
    lda.w $0000,y
    cmp.l !names+6,x
    bne .next
    lda.w $0002,y
    cmp.l !names+8,x
    bne .next
    lda.w $0004,y
    cmp.l !names+10,x
    beq .matched
.next:
    txa
    clc
    adc #$000C
    tax
    cpx.w #!name_table_bytes
    bcc .find
    clc
    rts
.matched:
    sec
    rts

FaDefaultMenuName:
    lda $67
    cmp #$0E                     ; load screen after resetting with SRAM
    beq +
    cmp #$0D
    bcs .stock
+
    phx
    rep #$20
    jsr FaFindDefault
    bcc .untouched
    txa
    clc
    adc.w #!ui_names
    tay
    plx
    pea $5C5C
    plb
    plb
    sep #$20
.draw:
    lda.w $0000,y
    beq .complete
    cmp #$FF
    beq .blank
    jsr FaWriteUiTile
    bra .next
.blank:
    sta.l $7E0000,x
    lda $7E
    sta.l $7E0001,x
    inx
    inx
.next:
    iny
    bra .draw
.complete:
    jml $C2F05F
.untouched:
    plx
    sep #$20
.stock:
    jml $C2F04F

; Menu tasks have small, adjacent stacks. Use eight bytes of saved DP
; scratch for the source, index, destination and contextual table index.
; $5C41xx has the two joining flags. In $5C42xx..$5C45xx the page selects
; the available neighbours, the low byte is the original name code.
FaConnectedMenuName:
    rep #$20
    pei ($00)
    pei ($02)
    pei ($04)
    pei ($06)
    sty $00
    ldy #$0004
    sep #$20
.next:
    lda ($00),y
    cmp #!digit0
    bcc .letter
    cmp #!last_name_code+1
    bcc .digits
.letter:
    sty $02
    stx $04
    sta $06
    stz $07
    cpy #$0000
    beq .following
    dey
    jsr .flags
    and #$02
    lsr
    sta $07
    iny
.following:
    cpy #$0004
    beq .draw
    iny
    jsr .flags
    and #$01
    asl
    ora $07
    sta $07
.draw:
    ldx $06
    lda.l $5C4200,x
    ldx $04
    ldy $02
    jsr .put
    bra .advance
.digits:
    sty $02
.find:
    cpy #$0000
    beq .start
    dey
    lda ($00),y
    cmp #!digit0
    bcc .past
    cmp #!last_name_code+1
    bcc .find
.past:
    iny
.start:
    sty $04
    stz $07
.number:
    lda ($00),y
    sta $06
    phx
    ldx $06
    lda.l $5C4200,x
    plx
    jsr .put
    cpy $02
    beq .end
    iny
    bra .number
.end:
    ldy $04
.advance:
    dey
    bpl .next
    rep #$20
    pla
    sta $06
    pla
    sta $04
    pla
    sta $02
    pla
    sta $00
    sep #$20
    jml $C2F05F
.flags:
    lda ($00),y
    rep #$20
    and #$00FF
    tax
    sep #$20
    lda.l $5C4100,x
    rts
.put:
    cmp #$FF
    beq .blank
    jmp FaWriteUiTile
.blank:
    sta.l $7E0000,x
    lda $7E
    sta.l $7E0001,x
    inx
    inx
    rts

; Only the naming screen uses this connected preview. Its original
; keyboard text scratch holds five 4bpp tiles for each of two rows.
FaDrawNamePreview:
    phx
    phd
    lda $00
    pha
    lda #$0200
    tcd
    pla
    sta !subptr
    sep #$20
    lda #$7E
    sta !subbank
    lda.l $7E0002
    sta !subleft
    lda #$FF
    sta !name_end
    jsr FaBuildNameGlyphs
    rep #$20
    pld
    ldx #$013E
.clear:
    stz.w $9890,x
    dex
    dex
    bpl .clear
    lda #$0005
    sec
    sbc $02
    asl
    asl
    asl
    asl
    asl
    clc
    adc #$9890
    sta $04
    stz $00
.copy:
    ldx $00
    lda.w $0241,x
    and #$00FF
    asl
    asl
    asl
    asl
    asl
    clc
    adc #$7000
    tax
    phx
    ldy $04
    lda #$001F
    mvn $7E,$41
    sty $04
    tya
    clc
    adc #$0080
    tay
    plx
    txa
    clc
    adc #$7000
    tax
    lda #$001F
    mvn $7E,$41
    inc $00
    inc $00
    dec $02
    bne .copy
    lda #$0018
    jsr FaQueueTiles
    plx
    lda $7E
    and #$00FE
    xba
    ora #$01A0
    ldy #$0005
.show:
    sta.l $7DFFC0,x
    clc
    adc #$0005
    sta.l $7E0000,x
    sec
    sbc #$0004
    inx
    inx
    dey
    bne .show
    rts

; The name substring's five wide glyphs occupy the numeric scratch
; buffer. States 2 and 3 cannot consume it while state 1 draws a name.
IsNameBuffer:
    lda $30
    cmp #$01
    bne .no
    lda !subbank
    bne .no
    lda !subptr+1
    cmp #$02
    bne .no
    lda !subptr
    cmp #$42
    bcc .no
    cmp #$4B
    bcs .no
    sec
    rts
.no:
    clc
    rts

IsCustomForward:
    jsr IsNameBuffer
    bcc .menu
    lda !name_end
    cmp #$FF
    rts
.menu:
    lda !bank
    cmp #!menu_bank
    beq .yes
    clc
    rts
.yes:
    sec
    rts

FaMakeName:
    lda #$FF
    sta !name_end
    jsr IsFaBank
    bcc .convert
    lda [!text]
    cmp #$02
    bne .convert
    ldy #$0001
    lda [!text],y
    cmp #$01
    bne .convert
    stz !name_end
.convert:
    jsr FaBuildNameGlyphs
    rep #$20
    lda.w #!name_buf
    sta !subptr
    sep #$20
    stz !subbank
    lda #$00
    xba
    jml $C25BF5

FaBuildNameGlyphs:
    ldy #$0000
    stz $66                         ; previous letter's joining flags
.letter:
    jsr FaNameInputChar
    jsr FaNameRecord
    bcc .space
    stx $6E
    lda.l !name_table+4,x
    sta $67
    and #$01
    beq .next_join
    lda $66
    and #$02
    lsr
.next_join:
    sta $68
    lda $67
    and #$02
    beq .lookup
    iny
    tya
    cmp !subleft
    bcs .back
    lda [!subptr],y
    jsr FaNameRecord
    bcc .back
    lda.l !name_table+4,x
    and #$01
    asl
    ora $68
    sta $68
.back:
    dey
.lookup:
    rep #$20
    lda $68
    and #$00FF
    clc
    adc $6E
    tax
    sep #$20
    lda.l !name_table,x
    bra .write
.space:
    stz $67
    lda.l !space_glyph
.write:
    sta $64
    lda $67
    sta $66
    tya
    ldx.w #$0000
    lda !name_end
    beq .logical
    tya
    sta $65
    lda !subleft
    dec
    sec
    sbc $65
    bra .offset
.logical:
    tya
.offset:
    asl
    rep #$20
    and #$00FF
    tax
    sep #$20
    lda #$01
    sta $40,x
    lda $64
    sta $41,x
    iny
    tya
    cmp !subleft
    bcs .ready
    jmp .letter
.ready:
    ldx #$0000
    ldy #$0000
    stz $66
.measure:
    phx
    lda $41,x
    rep #$20
    and #$00FF
    tax
    sep #$20
    lda.l !width_table,x
    clc
    adc $66
    sta $66
    plx
    inx
    inx
    iny
    tya
    cmp !subleft
    bcc .measure
    lda $66
    cmp #$38                       ; standard five-character name budget + 1
    bcc .fits
    lda #$02
.compact:
    dex
    dex
    sta $40,x
    bne .compact
.fits:
    rts

; Reverse numeric runs before the surrounding RTL glyph pass.
FaNameInputChar:
    lda [!subptr],y
    cmp #!digit0
    bcc .done
    cmp #!last_name_code+1
    bcs .done
    phy
    sty $69
.left:
    cpy #$0000
    beq .start
    dey
    lda [!subptr],y
    cmp #!digit0
    bcc .past_left
    cmp #!last_name_code+1
    bcc .left
.past_left:
    iny
.start:
    sty $6B
    ldy $69
.right:
    iny
    tya
    cmp !subleft
    bcs .end
    lda [!subptr],y
    cmp #!digit0
    bcc .end
    cmp #!last_name_code+1
    bcc .right
.end:
    dey
    rep #$20
    tya
    clc
    adc $6B
    sec
    sbc $69
    tay
    sep #$20
    lda [!subptr],y
    ply
.done:
    rts

FaNameRecord:
    cmp #!first_name_code
    bcc .invalid
    cmp #!last_name_code+1
    bcs .invalid
    sec
    sbc #!first_name_code
    rep #$20
    and #$00FF
    asl
    asl
    asl
    tax
    sep #$20
    sec
    rts
.invalid:
    clc
    rts

; Save-slot backgrounds originally indexed the full 160-tile window
; collection at $300, now used for the text atlas. Use the same current
; 20-tile window as the other panels, including its palette.
pushpc
assert read4($C2ECE4) == $0A0D8CAD
org $C2ECE4
    lda #$DC
    sta.w $0D47
    bra +
    skip 7
+
assert pc() == $C2ECF2
assert read4($C2D331) == $8D0D79BD
org $C2D331
    lda.w $0D8C
pullpc

; The load menu title uses BG3, unlike the 4bpp party details on BG1.
; Keep the native new-game selection and its SRAM unlock flag intact.
pushpc
assert read4($C2E805) == $A90D15EE
org $C2E805
    jml FaLoadTitle
    nop
pullpc

FaLoadTitle:
    rep #$30
    lda #$0020
    jsr FaQueueTiles
    ldx #$007E
    lda #$2100
.clear:
    sta.w $4E00,x
    dex
    dex
    bpl .clear
    lda.l $307FE2
    and #$00FF
    bne .plus
    ldx #$001A
    jsr .normal
    bra .done
.plus:
    ldx #$000C
    jsr .normal
    ldx #$0028
    lda #$3040
    jsr .draw
.done:
    sep #$20
    inc.w $0D15
    lda #$1B
    jml $C2E80A
.normal:
    lda #$3041
.draw:
    sta.w $4E00,x
    clc
    adc #$0008
    sta.w $4E40,x
    sec
    sbc #$0007
    inx
    inx
    cmp #$3048
    bcc .draw
    rts

; One 16px label replaces the upper arrow. Keep the lower pointer and
; action order. The native menu clears these sprites when a tab opens.
pushpc
assert read4($C29C1B) == $A09E0AA2
org $C29C1B
    jml FaTabCaption
    nop
    nop
pullpc

FaTabCaption:
    lda #$1483
    sta.w $9592
    lda #$4F7F
    sta.w $959C
    lda #$67FF
    sta.w $959E
    lda.w $0411
    and #$00FF
    asl
    asl
    pha
    asl
    clc
    adc $01,s
    clc
    adc #$3E00
    tax
    pla
    ldy #$071C
    lda #$000B
    mvn $7E,$5C
    ldx #$9E0A
    ldy #$967A
    jml $C29C21

; The shop packs three Latin digits into two cells. Each party member
; has four cells, so keep the icon and use the three full-size menu
; digits. Retain the game's colour for higher, lower and equal values.
pushpc
assert read4($C2DE70) == $99340799
assert read1($C2DE97) == $60
org $C2DE70
    and #$FC                       ; use tile page zero for all digits
    sta.w $3407,y
    sta.w $3409,y
    sta.w $340B,y
    lda.l $5C5600,x
    sta.w $3406,y
    lda.l $5C5700,x
    sta.w $3408,y
    lda.l $5C5800,x
    sta.w $340A,y
    rts
assert pc() <= $C2DE98
pullpc
