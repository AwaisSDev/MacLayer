// Names for two functions of SwiftUI that the compiler does not know, so that Borders.swift gets the library's and not a copy of its own.
#if __arm64__
#define GO b
#else
#define GO jmp
#endif
.text
.p2align 2
.globl _border_with_content, _border_plain
_border_with_content:
  GO _$s7SwiftUI15InsettableShapePAAE12strokeBorder_9lineWidth11antialiasedQrqd___12CoreGraphics7CGFloatVSbtAA0D5StyleRd__lF
_border_plain:
  GO _$s7SwiftUI15InsettableShapePAAE12strokeBorder9lineWidth11antialiasedQr12CoreGraphics7CGFloatV_SbtF
