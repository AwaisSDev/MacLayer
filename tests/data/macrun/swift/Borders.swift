// The borders of shapes that can be made smaller. Programs for older systems know what these functions give back and lay it out themselves,
// so the library has to give just that. (Called through Borders.S: the compiler would copy them into this program.)
import SwiftUI

extension InsettableShape {
  @_silgen_name("border_with_content")
  func border<S: ShapeStyle>(_ content: S, lineWidth: CGFloat, antialiased: Bool) -> _ShapeView<_StrokedShape<InsetShape>, S>
  @_silgen_name("border_plain")
  func border(lineWidth: CGFloat, antialiased: Bool) -> _ShapeView<_StrokedShape<InsetShape>, ForegroundStyle>
}

func say<S: Shape, C: ShapeStyle>(_ name: String, _ view: _ShapeView<_StrokedShape<S>, C>) {
  let style = view.shape.style
  print(name, view.shape.shape, view.style, style.lineWidth, style.miterLimit, style.dash, view.fillStyle.isAntialiased)
}

@main
struct Borders {
  static func main() {
    say("content", Circle().border(Color.red, lineWidth: 3, antialiased: true))
    say("plain", Circle().border(lineWidth: 5, antialiased: false))
    say("rounded", RoundedRectangle(cornerRadius: 9).border(Color.blue, lineWidth: 8, antialiased: false))
  }
}
