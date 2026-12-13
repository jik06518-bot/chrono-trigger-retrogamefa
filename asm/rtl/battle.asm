; Reuse the original DMA length and addresses for the localized font.
pushpc
assert read1($CCE025) == $FF
org $CCE025
    db $5B
assert read3($C109D9) == $CC7E54
org $C109DB
    db $5B
assert read3($C10B73) == $CC7E54
org $C10B75
    db $5B
!offset = 0
while !offset < 6
    assert read4($CCED20+(!offset*7)) == $CC6500BF+(!offset*512)
    org $CCED23+(!offset*7)
        db $5B
    !offset #= !offset+1
endwhile

assert read4($CCE689) == $BFAA80A5
org $CCE689
    jml FaBattleName
pullpc

; After the stock name decoder, supply the five display cells. Work in a
; stack frame so setup never borrows the live dialog or battle state.
FaBattleName:
    ldx $80
    lda.w $2980,x
    cmp #$07
    bcc +
    jmp .done
+
    rep #$20
    and #$00FF
    pha
    asl
    asl
    clc
    adc $01,s
    tay
    clc
    adc $01,s
    tax
    pla
    sep #$20
    lda.w $2C23,x
    cmp #!first_name_code
    bcc .preset
    cmp #!last_name_code+1
    bcs .preset
    phd
    rep #$20
    txa
    clc
    adc #$2C23
    tax
    tsc
    sec
    sbc #$0080
    tcs
    tcd
    stx !subptr
    sep #$20
    lda #$7E
    sta !subbank
    lda #$05
    sta !subleft
    sta !name_end
    jsr FaBuildNameGlyphs
    ldy #$0000
.convert:
    tya
    asl
    tax
    lda $41,x
    rep #$20
    and #$00FF
    tax
    sep #$20
    lda.l $5BA100,x
    sta.w $94A0,y
    iny
    cpy #$0005
    bne .convert
    rep #$20
    tsc
    clc
    adc #$0080
    tcs
    pld
    sep #$20
    bra .clear
.preset:
    tyx
    ldy #$0000
.copy:
    lda.l $5BA000,x
    sta.w $94A0,y
    inx
    iny
    cpy #$0005
    bne .copy
.clear:
    lda #$FF
    ldx #$0004
.upper:
    sta.w $94B0,x
    dex
    bpl .upper
.done:
    tdc
    lda $80
    tax
    lda.l $CCF837,x
    jml $CCE690

; Update the native help panel when the item cursor moves. The selected
; record uses the same scroll + row and five-byte stride as item confirm.
pushpc
assert read4($C11972) == $CFFD6A22
org $C11972
    jsl FaItemHelp
pullpc

FaItemHelp:
    lda.w $A0DB
    bpl .upload
    lda.w $9609
    bne .upload
    rep #$20
    lda.w $95E6
    clc
    adc.w $95E5
    and #$00FF
    pha
    asl
    asl
    clc
    adc $01,s
    tax
    pla
    sep #$20
    lda.w $1580,x
    cmp #$BD
    bcc .upload
    cmp #$D0
    bcs .upload
    jsl $CD0027
.upload:
    jml $CFFD6A
