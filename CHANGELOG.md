# Changes

## 1.1 (in progress)

- Raycast 1.50, the official and unmodified app, opens: the launcher, its search with fuzzy matching, its commands and their views,
  finding and starting apps, Search Files with previews, the calculator, Clipboard History with what was copied, its settings, its panel of
  actions (Command+K), its hot key (Option+Space), Return, Escape, the arrow keys, and Command+A, C, X and V.
- Handlers of programs that were started (`terminationHandler`, `readabilityHandler`) and timers of other queues run on threads of their
  own, as on a Mac. The main thread may wait for them.
- Text transforms in ICU's language (`Any-Latin; Latin-ASCII; Lower`), with Cyrillic, Greek, Kana, Hangul, Hebrew and Arabic letters.
- Windows without a title bar (transparent, without a title and buttons) have none; a window's level puts it above other programs.
- A closed window that nothing refers to any more is gone: weak references to it become nil.
- Rows, cells and tables that draw their own selection and border are asked first.
- Labels show text with fonts, colours and pictures of its own; attachment cells of a program's own place and draw themselves.
- A view controller's `preferredContentSize` decides the size of a view that nothing else does, and the controller above is told.
- `NSVisualEffectView` has its material's colour, in the shape of its mask. What lies behind it is not blurred.
- Quick Look: `QLPreviewView` and `QLPreviewPanel` show pictures, PDF files and texts, and the icon, name and size of other files.
- Auto Layout: a view of which nothing says where it is keeps its place in the view around it, not in the window.
- The Mac apps that MacLayer has unpacked are in `/Applications` for every program: Launch Services finds them by identifier and name, they
  have their icons, and opening one starts it in MacLayer. A launcher such as Raycast finds and starts them.
- Spotlight's queries (`MDQuery`, `NSMetadataQuery`, `MDItem`) look through the apps and the user's folder. There is no index, so the
  contents of files are not searched.
- `openURL:` for a file whose name has spaces opens that file.
- Programs made with `maclayer wrap` have what `hdiutil`, `cpio` and `pkgutil` need; without it these stopped there.
- The dark look: programs can choose it (`NSAppearance`) for themselves, a window or a view, and `MACLAYER_APPEARANCE=dark` (or `system`: as
  Windows is) gives it to all. System colours, colours and pictures of asset catalogs, the controls that MacLayer draws, title bars and
  rich text that names system colours go with it.
- Views that have only `updateLayer` are asked for it, and get a layer if they need one; a table tells its heading (`setTableView:`).
- `NSNumberFormatter` is new: exact decimals (`NSDecimalNumber`), rounding modes, significant digits, patterns (`#,##0.00`), currencies,
  and the separators of the locale.
- A window that is shown as the key window is told by `makeKeyWindow`, so programs that answer it themselves notice. One that only
  comes to the front leaves the keyboard to the window that has it.
  A window that is told to become the key window does not count as it before, and is seen only then: Raycast moves to the middle of the
  screen there.
- Settings that MacLayer has no method for (a window's `identifier`, say) keep what they are given: Swift objects among them were gone when the
  program asked for them again, which now and then ended cmux as it started; blocks are copied.
- Grids whose cells are as large as the width allows get that width before they are asked; Raycast's emoji search no longer stands still.
- Escape and Command-. go to the view with the keyboard and those above it, and a panel closes with it. `performClose:` leaves windows without
  a close button alone, and a window may answer `windowShouldClose:` itself.
- `viewDidAppear` of a view that comes into a window on the screen comes when it has its constraints and its size, not before. A view that is
  not in a window does not get its keyboard. Raycast's forms have the keyboard in their first field now, and Escape leaves them.
- Memory: the search for objects that nobody has any more could overlook what a window or view was given, when Python tidied up its own
  memory at that very moment. cmux ended because of it now and then, on Windows most of the time; any program could.
- What a program's own collection contains (Swift's arrays are such) is kept as long as a copy of it exists. The arguments of a program
  that is started could be gone before.
- Structures by their property's name (`valueForKey:`, key paths, observing): `CMTime`, `CGRect`, ranges, transforms and any other, as
  `NSValue`. Reading an `AVPlayerItem`'s `duration` that way wrote into memory that belonged to others.
- Network: web sockets (`NWProtocolWebSocket`), as a client and as a server, with subprotocols, headers, pings and close codes.
- Raycast 1.104, the last version 1, works as well: its film, its welcome tour, and the launcher with search, calculator, Clipboard History,
  actions and hot key.
- Films play, with sound: `AVPlayer`, `AVQueuePlayer`, `AVPlayerLooper`, `AVPlayerLayer`, `AVPlayerView`, `AVAssetImageGenerator` for MP4 and
  QuickTime files on the computer. What decodes them is Windows' Media Foundation, or `ffmpeg` if there is one; without either, time runs and
  there is no picture. Films from the network are not played yet.
- Every bundle has the pictures and colours of its own asset catalog (`imageForResource:`, `colorNamed:bundle:`).
- The glass of macOS 26: `NSGlassEffectView`, `NSGlassEffectContainerView`, `NSBackgroundExtensionView`. What lies behind it is not blurred.
- `dispatch_set_context` and `dispatch_get_context`: Swift's `Task.sleep` with a tolerance jumped to nowhere without them.
- Addresses with characters that they cannot have: programs made for macOS 14 or later get them encoded (`URL(string:)`), all when they ask for
  it. `NSDecimalRound` to 28 places or more no longer ends the program.
- Expressions count: `NSExpression(format: "(1 + n) * 2 ** 3")`, functions (`sum`, `max`, `sqrt`...) and parts of lists (`friends[0]`,
  `friends[SIZE]`), in predicates too.
- NaturalLanguage: `NLTokenizer` (words, sentences, paragraphs) and `NLLanguageRecognizer`, which tells about forty languages by their script,
  letters and small words. `CFStringTokenizer` cuts texts the same way.
- For Swift programs: diffable data sources of collection views and tables, AppKit's attributes in `AttributedString`, measurements as texts
  (`formatted(.measurement(...))`), `Locale.measurementSystem`, `NSExpression(format:)`.
- Emoji are in color, each as wide as on a Mac, with skin tones, families and flags where the system can put them together.
- `layoutSubtreeIfNeeded` works for views that are in no window yet, and a collection view's item has its place when the program gets it
  (programs choose text sizes by that).
- A picture behind other views stretches with them: image views no longer insist on their own height.
- Regular expressions are read as ICU reads them: `\p{...}` with categories, scripts and other properties, sets of sets (`[a-z&&[^aeiou]]`),
  `(?i)` in the middle, look-behind over several lengths, `\R`, `\X`, `\h`, all ends of lines, and a range of a text that stands for itself.
- A popover leaves the keyboard to the window below it if nothing in it wants it, so that one can go on typing beside suggestions.
- A flow layout that is asked before its collection view has a width reckons again when there is one.
- A window is there for the program only after its view controllers heard `viewWillAppear`: one that shows itself there no longer does so forever.
- Swift classes with a generic superclass that were looked at before they were complete find the class methods they inherit.
- Core Image: every filter by a class method of its own (`+gaussianBlurFilter`, `+QRCodeGenerator`).
- Partly transparent text mixes with what is below it, in pictures and off-screen windows too: hints and second lines are grey there, not black.
- Dictionary Services say that there is no dictionary.
- Windows: work for the main thread that never ends while input waits no longer begins within itself, ever deeper, until the program fails.
- `makeFirstResponder:` with the field that is being edited edits it anew, with everything selected: what one types into a search field one
  comes back to takes the old text's place.
- SwiftUI: gradients in shapes with even-odd filling (edges, frames) fill no more than the shape. Views that clip do so at round corners too.
- On Intel, ten methods of AVFoundation and others that have an `error:` in the end no longer end the program.
- SwiftUI has `EllipticalGradient`.
- Core Animation: filters and layers are found by their names in key paths (`filters.blur.inputRadius`). Raycast's Store opens.
- The view of a controller counts as loaded once there is one, not while `loadView` is making it. Raycast's Create Snippet opens.
- Fields, buttons, sliders and segmented controls have their coordinates from the top, the text of a field without a frame begins there,
  and a control draws with the cell its class names (`cellClass`).
- SwiftUI: `strokeBorder` with a line width gives what programs for macOS 13 and older were compiled for. Pearcleaner stopped there now and then.
- The programs of Windows' Start menu are in `/Applications` for the programs that run here: launchers find them, show their icons and start
  them (`MACLAYER_WINDOWS_APPS=0`: they are not).
- Programs know which program of Windows is in front (`frontmostApplication`: its name, file and icon), also under a panel that leaves it
  active. Keys a program presses while another one is in front go there, Command as Ctrl: "Paste to Notepad" of Raycast's clipboard history
  pastes into Notepad. A launcher that hides gives the keyboard back.
- On Windows, a window without a frame has no menu bar any more (its keys still work).
- The insets of scroll views (`contentInsets`): documents scroll out from under what covers the edges, bars keep clear of it, and tables,
  collections and texts fit between them. Columns of a stack that are to be equally wide are so as far as there is room.
- A preview that gets its item before its size, and a table's cells whose names do not last, no longer go wrong (the latter ended Raycast
  on Windows at its first start).
- `performValidatedReplacementInRange:withAttributedString:` of text views; `%.f` means no decimals in `NSString` formats too.
- `fittingSize` of a label that is to be so wide is as high as its text is then.
- `URLForDirectory:inDomain:…` knows every folder and domain. Before, it said that the Trash was the user's own folder, so programs that leave
  the Trash out found nothing there.
- When a program has ended, its process ends at once. On Windows an app could crash after it was quit, though rarely.
- `NSURLCache` keeps what programs put there, `NSBackgroundActivityScheduler` keeps to its interval, numbers round as
  `NSDecimalNumberHandler` says.
- What IOKit says about the computer itself, databases that use a write-ahead log, pictures with cap insets, pictures in layers of
  flipped views.

## 1.0 (December 2026)

The first version that is meant for others to use. In short: many Mac apps open and work on Windows without their source code. They are
slow, and not every one works.

**Running compiled Mac programs** (`maclayer run`, `maclayer wrap`)

- Programs for Apple silicon and for Intel: command-line tools (C, C++, Rust, Go, Python) and apps (AppKit, Swift, SwiftUI).
- Windows, controls, menus, dialogs, documents, printing, drag and drop, hot keys, the notification area.
- Nibs, storyboards, Auto Layout, asset catalogs, SF Symbols (drawn anew), Core Graphics, Core Text, Core Animation.
- Metal on Vulkan, with the app's own compiled shaders. Audio playback.
- SwiftUI on a build of OpenSwiftUI, Combine, CryptoKit, parts of Network.
- Core Data, the keychain (protected by Windows), preferences, notifications, simple web pages, PDF.
- Apps by name from Homebrew's catalogue: `maclayer run cask:iterm2`; tools: `maclayer run brew:jq`.
- 27 well-known apps are opened on real Windows for every change.
- System monitors see the PC's real processors and memory. What an app draws itself in the menu bar becomes its icon in the notification area.
- "Start at login" works; files have owners, permissions and times as Unix programs expect; pointers and tool tips are Windows' own.
- When an app with windows asks for something that is missing, it goes on without it, and a message says what it was. Command-line tools stop.

**A download for Windows** that needs nothing installed: unpack it, and drop a Mac app on `maclayer.exe`. It is not signed, so
Windows may warn at the first start ("More info", then "Run anyway"). `.dmg` files need [7-Zip](https://www.7-zip.org).
(`maclayer-converter.exe` only converts, with a small window.)

**Converting apps built on cross-platform runtimes** (`maclayer convert`): Electron, NW.js, Godot, LÖVE, Ren'Py, Java, Python.

**Porting SwiftUI source code** (`maclayer port`): a native Windows app from the source of a Mac app.

What does not work yet is in the [README](https://github.com/AwaisSDev/MacLayer#what-does-not-work-yet).
