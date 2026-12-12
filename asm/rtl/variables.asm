; Keep the native argument stream and decimal conversion. The field pen
; moves left, so read the significant decimal digits from right to left.
pushpc
assert read4($C25C3E) == $691837A7
org $C25C3E
    jml FaDecimal
assert read4($C25B9B) == $00AF20C2
org $C25B9B
    jml FaItem
pullpc

FaDecimal:
    jsr IsFaBank
    bcc .original
    rep #$20
    lda !subleft
    and #$00FF
    dec
    tay
    lda [!subptr],y
    and #$00FF
    tax
    sep #$20
    lda #$01
    xba
    lda.l $5EC000,x
    rep #$20
    sta !glyph
    jml $C25C49
.original:
    lda #$00
    xba
    lda [!subptr]
    clc
    adc #$D4
    jml $C25C43

FaItem:
    jsr IsFaBank
    bcc .original
    rep #$20
    lda.l $7F0200
    and #$00FF
    asl
    asl
    asl
    asl
    asl
    ora #$A000
    sta !subptr
    sep #$20
    lda #$5E
.stream:
    sta !subbank
    lda [!subptr]
    sta !subleft
    rep #$20
    inc !subptr
    lda #$0001
    sep #$20
    sta $30
    jml $C25BF5
.original:
    rep #$20
    jml $C25B9D

pushpc
assert read4($C25A4C) == $20C231A7
org $C25A4C
    jml FaEntity
pullpc

FaEntity:
    lda !bank
    cmp #$5A
    beq .battle
    lda [!text]
    rep #$20
    jml $C25A50
.battle:
    lda [!text]
    rep #$20
    inc !text
    and #$00FF
    beq .tech
    ldx #$8000
    bra .lookup
.tech:
    ldx #$6000
.lookup:
    stx !subptr
    lda [$3D]
    inc $3D
    and #$00FF
    asl
    asl
    asl
    asl
    asl
    ora !subptr
    sta !subptr
    sep #$20
    lda #$5A
    jmp FaItem_stream
