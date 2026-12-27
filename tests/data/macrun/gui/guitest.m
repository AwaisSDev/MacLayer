// GUI tests: guitest <name> puts up a window; the GUI script of the test drives it and the output says
// what the program saw.
#include "guitest.h"
extern Class objc_getClass(const char *);

static NSWindow *win;
static NSView *root;

static NSTextField *field(CGFloat y, NSString *text, id delegate) {
    NSTextField *f = [[NSTextField alloc] initWithFrame:NSMakeRect(20, y, 200, 22)];
    f.stringValue = text;
    f.delegate = delegate;
    [root addSubview:f];
    return f;
}

@interface NSImageView : NSControl
@property (strong) NSImage *image;
@property NSUInteger imageScaling;
@end
// ---------------------------------------------------------------- fields: editing, focus, keys, bindings
@interface Model : NSObject
@property (copy) NSString *name;
@property (strong) NSNumber *on;
@end
@implementation Model @end

@interface Fields : NSObject <NSApplicationDelegate>
@property (strong) NSTextField *one, *two, *three;
@property (strong) Model *model;
@end
@implementation Fields
- (void)start {
    self.one = field(200, @"first", self);
    self.two = field(170, @"second", self);
    self.three = field(140, @"", nil);
    self.two.target = self;
    self.two.action = @selector(entered:);
    self.model = [Model new];
    self.model.name = @"bound";
    self.model.on = [NSNumber numberWithBool:YES];
    [self.three bind:@"value" toObject:self.model withKeyPath:@"name" options:nil];
    NSButton *check = [NSButton checkboxWithTitle:@"On" target:nil action:0];
    check.frame = NSMakeRect(20, 110, 100, 18);
    [root addSubview:check];
    [check bind:@"value" toObject:self.model withKeyPath:@"on" options:nil];
    NSButton *ok = [NSButton buttonWithTitle:@"OK" target:self action:@selector(ok:)];
    ok.frame = NSMakeRect(20, 60, 100, 32);
    ok.keyEquivalent = @"\r";
    [root addSubview:ok];
    say(@"bound %@ state %ld", self.three.stringValue, check.state);
    [win makeFirstResponder:self.one];
    NSText *editor = (NSText *)[win firstResponder];
    say(@"editor %d is text %d delegate chain %d selected %lu+%lu", editor == [self.one currentEditor],
        [editor isKindOfClass:[NSText class]], [editor nextResponder] == self.one, editor.selectedRange.location,
        editor.selectedRange.length);
    /* asked for its editor nothing happens; asked for itself it is edited anew, everything selected */
    editor.selectedRange = NSMakeRange(5, 0);
    [win makeFirstResponder:editor];
    say(@"still at %lu+%lu", editor.selectedRange.location, editor.selectedRange.length);
    BOOL taken = [win makeFirstResponder:self.one];
    editor = (NSText *)[win firstResponder];
    say(@"again %d %d selected %lu+%lu", taken, editor == [self.one currentEditor], editor.selectedRange.location, editor.selectedRange.length);
}
- (void)controlTextDidBeginEditing:(NSNotification *)n { say(@"begin %@", [[n object] stringValue]); }
- (void)controlTextDidChange:(NSNotification *)n { say(@"change %@", [[n object] stringValue]); }
- (void)controlTextDidEndEditing:(NSNotification *)n {
    say(@"end %@ movement %ld", [[n object] stringValue],
        [[[n userInfo] objectForKey:@"NSTextMovement"] integerValue]);
}
- (BOOL)control:(NSControl *)c textView:(NSText *)t doCommandBySelector:(SEL)s {
    if (s == @selector(moveUp:)) {
        say(@"up in %@ at %lu", t.string, t.selectedRange.location);
        t.string = @"history";
        return YES;
    }
    return NO;
}
- (void)moveUp:(id)s {}
- (void)entered:(NSControl *)s { say(@"entered %@", s.stringValue); }
- (void)ok:(id)s { say(@"ok, model %@ %@", self.model.name, self.model.on); }
- (void)about:(id)s { say(@"about"); }
@end

// ---------------------------------------------------------------- mouse: events in a program's own view
@interface Pad : NSView @end
@implementation Pad
- (BOOL)acceptsFirstResponder { return YES; }
- (BOOL)isFlipped { return YES; }
- (void)drawRect:(NSRect)r { [[NSColor whiteColor] set]; NSRectFill(self.bounds); }
- (NSPoint)at:(NSEvent *)e { return [self convertPoint:e.locationInWindow fromView:nil]; }
- (void)mouseDown:(NSEvent *)e {
    NSPoint p = [self at:e];
    say(@"down %g,%g clicks %ld", p.x, p.y, e.clickCount);
}
- (void)mouseDragged:(NSEvent *)e { NSPoint p = [self at:e]; say(@"drag %g,%g", p.x, p.y); }
- (void)mouseUp:(NSEvent *)e { NSPoint p = [self at:e]; say(@"up %g,%g", p.x, p.y); }
- (void)scrollWheel:(NSEvent *)e { say(@"wheel"); }
- (void)keyDown:(NSEvent *)e {
    say(@"key %@ code %d shift %d", e.characters, e.keyCode, (e.modifierFlags & NSShiftKeyMask) != 0);
}
@end
@interface Mouse : NSObject <NSApplicationDelegate> @end
@implementation Mouse
- (void)start { [root addSubview:[[Pad alloc] initWithFrame:NSMakeRect(50, 50, 200, 100)]]; }
- (void)about:(id)s { say(@"about"); }
@end

// ---------------------------------------------------------------- scroll: a document larger than its scroll view
@interface Big : NSView @end
@implementation Big
- (BOOL)isFlipped { return YES; }
- (void)drawRect:(NSRect)r {
    for (int i = 0; i < 20; i++) {
        [[NSColor colorWithCalibratedRed:i / 20.0 green:0.6 blue:1 - i / 20.0 alpha:1] set];
        NSRectFill(NSMakeRect(0, i * 50, 600, 48));
    }
}
- (void)mouseDown:(NSEvent *)e {
    NSPoint p = [self convertPoint:e.locationInWindow fromView:nil];
    say(@"hit %g,%g", p.x, p.y);
}
@end
@interface Scroll : NSObject <NSApplicationDelegate>
@property (strong) NSScrollView *scroll;
@end
@implementation Scroll
- (void)start {
    NSScrollView *s = self.scroll = [[NSScrollView alloc] initWithFrame:NSMakeRect(20, 20, 300, 200)];
    s.hasVerticalScroller = s.hasHorizontalScroller = YES;
    s.borderType = 2;
    s.documentView = [[Big alloc] initWithFrame:NSMakeRect(0, 0, 600, 1000)];
    s.autoresizingMask = 18;
    [root addSubview:s];
    NSSize c = s.contentSize;
    say(@"content %gx%g knob %.3f", c.width, c.height, s.verticalScroller.knobProportion);
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(moved:)
                                                 name:@"NSViewBoundsDidChangeNotification" object:s.contentView];
    [s.documentView scrollRectToVisible:NSMakeRect(0, 500, 10, 50)];
    [s.documentView scrollPoint:NSMakePoint(40, 5000)];
    [s.documentView scrollPoint:NSMakePoint(0, 0)];
}
- (void)moved:(NSNotification *)n {
    NSRect r = self.scroll.documentVisibleRect;
    say(@"at %g,%g %gx%g bar %.2f", r.origin.x, r.origin.y, r.size.width, r.size.height,
        self.scroll.verticalScroller.doubleValue);
}
@end

// ---------------------------------------------------------------- insets: what bars over a scroll view's edges leave free
@interface NSScrollView (Insets)
@property NSEdgeInsets contentInsets;
@property BOOL automaticallyAdjustsContentInsets;
@end
@interface Insets : NSObject @end
@implementation Insets
static NSScrollView *inset(NSView *document) {
    NSScrollView *s = [[NSScrollView alloc] initWithFrame:NSMakeRect(20, 20, 300, 200)];
    s.hasVerticalScroller = s.autohidesScrollers = YES;
    s.automaticallyAdjustsContentInsets = NO;
    s.contentInsets = (NSEdgeInsets){30, 0, 40, 0};
    s.documentView = document;
    [root addSubview:s];
    return s;
}
static void seen(NSString *what, NSScrollView *s) {
    say(@"%@ from %g, bar %g..%g %d", what, s.contentView.bounds.origin.y, s.verticalScroller.frame.origin.y,
        s.verticalScroller.frame.origin.y + s.verticalScroller.frame.size.height, !s.verticalScroller.isHidden);
}
- (void)start {
    NSScrollView *s = inset([[Big alloc] initWithFrame:NSMakeRect(0, 0, 200, 1000)]);
    seen(@"starts", s);
    [s.documentView scrollRectToVisible:NSMakeRect(0, 300, 10, 50)];
    seen(@"down", s);
    [s.documentView scrollRectToVisible:NSMakeRect(0, 200, 10, 50)];
    seen(@"up", s);
    [s.documentView scrollPoint:NSMakePoint(0, 5000)];
    seen(@"end", s);
    say(@"bar at %g, knob %g", s.verticalScroller.doubleValue, s.verticalScroller.knobProportion);
    [s.documentView scrollPoint:NSMakePoint(0, -5000)];
    s.contentInsets = (NSEdgeInsets){10, 0, 40, 0};
    seen(@"beginning", s);
    seen(@"short", inset([[Big alloc] initWithFrame:NSMakeRect(0, 0, 200, 130)]));
    seen(@"longer", inset([[Big alloc] initWithFrame:NSMakeRect(0, 0, 200, 131)]));
    NSTableView *t = [[NSTableView alloc] initWithFrame:NSMakeRect(0, 0, 100, 100)];
    s = inset(t);
    say(@"table %gx%g", t.frame.size.width, t.frame.size.height);
    NSTextView *text = [[NSTextView alloc] initWithFrame:NSMakeRect(0, 0, 300, 50)];
    text.autoresizingMask = 2;
    text.verticallyResizable = YES;
    text.string = @"text";
    s = inset(text);
    s.contentInsets = (NSEdgeInsets){12, 12, 12, 12};
    [self performSelector:@selector(look:) withObject:s afterDelay:0.05];
}
- (void)look:(NSScrollView *)s {
    NSView *text = s.documentView;
    say(@"text %g wide from %g,%g", text.frame.size.width, s.contentView.bounds.origin.x, s.contentView.bounds.origin.y);
}
@end

// ---------------------------------------------------------------- table: view-based, sorting, selection, reuse
static NSTableColumn *column(NSString *name, CGFloat width) {
    NSTableColumn *c = [[NSTableColumn alloc] initWithIdentifier:name];
    c.title = name;
    c.width = width;
    return c;
}
static NSScrollView *scrolled(NSView *document) {
    NSScrollView *s = [[NSScrollView alloc] initWithFrame:NSMakeRect(20, 20, 360, 240)];
    s.hasVerticalScroller = YES;
    s.borderType = 2;
    s.documentView = document;
    [root addSubview:s];
    return s;
}
@interface Person : NSObject
@property (copy) NSString *name;
@property NSInteger age;
@end
@implementation Person @end

@interface NSMutableString (Whole)
- (void)setString:(NSString *)s;
@end
@interface Named : NSTableCellView @end                    // what it answers for its name does not last longer than it is in the table
@implementation Named { NSMutableString *name; }
- (NSString *)identifier { return name; }
- (void)setIdentifier:(NSString *)s { name = [s mutableCopy]; }
- (void)removeFromSuperview {
    [super removeFromSuperview];
    NSMutableString *was = name;
    name = [was mutableCopy];
    [was setString:@"gone"];
}
@end
@interface Table : NSObject <NSApplicationDelegate>
@property (strong) NSTableView *table;
@property (strong) NSMutableArray *people;
@property int made;
@end
@implementation Table
- (void)start {
    self.people = [NSMutableArray arrayWithArray:@[]];
    for (int i = 0; i < 100; i++) {
        Person *p = [Person new];
        p.name = [NSString stringWithFormat:@"Person %02d", i];
        p.age = (i * 37) % 100;
        [self.people addObject:p];
    }
    NSTableView *t = self.table = [[NSTableView alloc] initWithFrame:NSMakeRect(0, 0, 340, 200)];
    [t addTableColumn:column(@"name", 200)];
    [t addTableColumn:column(@"age", 80)];
    for (int i = 0; i < 2; i++) {
        NSTableColumn *c = [t valueForKey:@"tableColumns"][i];
        c.sortDescriptorPrototype = [NSSortDescriptor sortDescriptorWithKey:c.identifier ascending:YES];
    }
    t.rowHeight = 20;
    t.allowsMultipleSelection = YES;
    t.usesAlternatingRowBackgroundColors = YES;
    t.dataSource = self;
    t.delegate = self;
    t.target = self;
    t.doubleAction = @selector(opened:);
    scrolled(t);
    [win makeFirstResponder:t];
}
- (NSInteger)numberOfRowsInTableView:(NSTableView *)t { return [self.people count]; }
- (NSView *)tableView:(NSTableView *)t viewForTableColumn:(NSTableColumn *)c row:(NSInteger)row {
    NSTableCellView *cell = (NSTableCellView *)[t makeViewWithIdentifier:c.identifier owner:self];
    if (!cell) {
        self.made++;
        cell = [[Named alloc] initWithFrame:NSMakeRect(0, 0, 100, 20)];
        cell.identifier = c.identifier;
        NSTextField *f = [NSTextField labelWithString:@""];
        f.frame = NSMakeRect(2, 2, 96, 16);
        f.autoresizingMask = 2;
        cell.textField = f;
        [cell addSubview:f];
    }
    cell.textField.stringValue = [NSString stringWithFormat:@"%@", [self.people[row] valueForKey:c.identifier]];
    return cell;
}
- (BOOL)tableView:(NSTableView *)t shouldSelectRow:(NSInteger)row { return row != 3; }
- (void)tableViewSelectionDidChange:(NSNotification *)n {
    NSIndexSet *s = self.table.selectedRowIndexes;
    if ([s count]) say(@"selected %lu: %lu-%lu", [s count], [s firstIndex], [s lastIndex]);
    else say(@"selected none");
}
- (void)tableView:(NSTableView *)t sortDescriptorsDidChange:(NSArray *)old {
    NSSortDescriptor *d = t.sortDescriptors[0];
    [self.people sortUsingDescriptors:t.sortDescriptors];
    [t reloadData];
    [t reloadData];
    [t layoutSubtreeIfNeeded];
    say(@"sort %@ %d first %@ of %lu, made %d", d.key, d.ascending, [self.people[0] name], [t.sortDescriptors count], self.made);
}
- (void)opened:(NSTableView *)t { say(@"open %@ column %ld", [self.people[t.clickedRow] name], t.clickedColumn); }
- (void)about:(id)s {
    NSRange r = [self.table rowsInRect:self.table.visibleRect];
    say(@"rows %lu+%lu, few cells made: %d", r.location, r.length, self.made < 60);
}
@end

// ---------------------------------------------------------------- cells: cell-based, checkboxes, editing
@interface Bar : NSTextFieldCell @end
@implementation Bar
- (void)drawInteriorWithFrame:(NSRect)f inView:(NSView *)v {
    [[NSColor colorWithCalibratedRed:0.4 green:0.8 blue:0.4 alpha:1] set];
    NSRectFill(NSMakeRect(f.origin.x, f.origin.y + 2, f.size.width * [self.objectValue integerValue] / 10,
                          f.size.height - 4));
    [super drawInteriorWithFrame:f inView:v];
}
@end
@interface Cells : NSObject <NSApplicationDelegate>
@property (strong) NSTableView *table;
@property (strong) NSMutableArray *names, *flags;
@end
@implementation Cells
- (void)start {
    self.names = [NSMutableArray arrayWithArray:@[@"alpha", @"beta", @"a name far too long for its column"]];
    self.flags = [NSMutableArray arrayWithArray:@[@1, @0, @0]];
    NSTableView *t = self.table = [[NSTableView alloc] initWithFrame:NSMakeRect(0, 0, 340, 200)];
    NSTableColumn *on = column(@"on", 30), *name = column(@"name", 150), *bar = column(@"bar", 100);
    NSButtonCell *check = [NSButtonCell new];
    [check setButtonType:3];
    check.title = @"";
    on.dataCell = check;
    bar.dataCell = [Bar new];
    [t addTableColumn:on];
    [t addTableColumn:name];
    [t addTableColumn:bar];
    t.dataSource = self;
    t.delegate = self;
    scrolled(t);
}
- (NSInteger)numberOfRowsInTableView:(NSTableView *)t { return [self.names count]; }
- (id)tableView:(NSTableView *)t objectValueForTableColumn:(NSTableColumn *)c row:(NSInteger)row {
    if ([c.identifier isEqual:@"on"]) return self.flags[row];
    if ([c.identifier isEqual:@"bar"]) return [NSNumber numberWithInteger:3 + row * 3];
    return self.names[row];
}
- (void)tableView:(NSTableView *)t setObjectValue:(id)v forTableColumn:(NSTableColumn *)c row:(NSInteger)row {
    say(@"set %@ %ld to %@", c.identifier, row, v);
    if ([c.identifier isEqual:@"on"]) self.flags[row] = v;
    else self.names[row] = v;
}
- (void)tableViewSelectionDidChange:(NSNotification *)n { say(@"selected %ld", self.table.selectedRow); }
@end

// ---------------------------------------------------------------- outline: items that expand
@interface Node : NSObject
@property (copy) NSString *name;
@property (strong) NSArray *children;
@end
@implementation Node @end
static Node *node(NSString *name, NSArray *children) {
    Node *n = [Node new];
    n.name = name;
    n.children = children;
    return n;
}
@interface Outline : NSObject <NSApplicationDelegate>
@property (strong) NSOutlineView *outline;
@property (strong) Node *top;
@end
@implementation Outline
- (void)start {
    self.top = node(@"top", @[node(@"fruit", @[node(@"apple", nil), node(@"berry", @[node(@"blue", nil),
        node(@"straw", nil)])]), node(@"stone", nil), node(@"tree", @[node(@"oak", nil)])]);
    NSOutlineView *o = self.outline = [[NSOutlineView alloc] initWithFrame:NSMakeRect(0, 0, 340, 200)];
    NSTableColumn *c = column(@"name", 300);
    [o addTableColumn:c];
    o.outlineTableColumn = c;
    o.headerView = nil;
    o.dataSource = self;
    o.delegate = self;
    scrolled(o);
    [o expandItem:self.top.children[0]];
    [win makeFirstResponder:o];
    say(@"rows %ld level %ld", o.numberOfRows, [o levelForRow:1]);
}
- (NSArray *)under:(Node *)n { return n ? n.children : self.top.children; }
- (NSInteger)outlineView:(NSOutlineView *)o numberOfChildrenOfItem:(id)i { return [[self under:i] count]; }
- (id)outlineView:(NSOutlineView *)o child:(NSInteger)n ofItem:(id)i { return [self under:i][n]; }
- (BOOL)outlineView:(NSOutlineView *)o isItemExpandable:(id)i { return [[i children] count] > 0; }
- (NSView *)outlineView:(NSOutlineView *)o viewForTableColumn:(NSTableColumn *)c item:(id)i {
    return [NSTextField labelWithString:[i name]];
}
- (void)outlineViewSelectionDidChange:(NSNotification *)n {
    NSInteger r = self.outline.selectedRow;
    say(@"selected %ld %@", r, r < 0 ? @"-" : [[self.outline itemAtRow:r] name]);
}
- (void)outlineViewItemDidExpand:(NSNotification *)n {
    say(@"expanded %@ rows %ld", [[[n userInfo] objectForKey:@"NSObject"] name], self.outline.numberOfRows);
}
- (void)outlineViewItemDidCollapse:(NSNotification *)n {
    say(@"collapsed %@ rows %ld", [[[n userInfo] objectForKey:@"NSObject"] name], self.outline.numberOfRows);
}
@end

// ---------------------------------------------------------------- fonts: names, styles, families that are not there
@interface Fonts : NSObject <NSApplicationDelegate> @end
@implementation Fonts
- (void)start {
    NSFontManager *m = [NSFontManager sharedFontManager];
    NSFont *f[] = {[NSFont fontWithName:@"Menlo" size:13], [NSFont fontWithName:@"Menlo-BoldItalic" size:13],
                   [NSFont fontWithName:@"Times New Roman" size:18], [NSFont fontWithName:@"Helvetica-Oblique" size:15],
                   [NSFont systemFontOfSize:13], [m convertFont:[NSFont systemFontOfSize:13] toHaveTrait:1],
                   [m convertFont:[NSFont fontWithName:@"Monaco" size:10] toSize:16], [NSFont fontWithName:@"No Such" size:9]};
    for (int i = 0; i < 8; i++) {
        say(@"%@ / %@ / %@ %g fixed %d traits %lu", f[i].fontName, f[i].familyName, f[i].displayName, f[i].pointSize,
            f[i].fixedPitch, [m traitsOfFont:f[i]]);
        if (!f[i]) continue;
        NSTextField *l = [NSTextField labelWithString:[NSString stringWithFormat:@"%@ iiiWWW", f[i].displayName]];
        l.font = f[i];
        l.frame = NSMakeRect(20, 250 - i * 30, 360, 26);
        [root addSubview:l];
    }
    say(@"families %d", [[m availableFontFamilies] count] > 15);
}
- (void)about:(id)sender {
    [[NSFontManager sharedFontManager] setSelectedFont:[NSFont fontWithName:@"Menlo" size:13] isMultiple:NO];
    [[NSFontManager sharedFontManager] orderFrontFontPanel:nil];
}
- (void)changeFont:(NSFontManager *)m {
    NSFont *f = [m convertFont:[NSFont systemFontOfSize:10]];
    say(@"chosen %@ %g, selected %@", f.fontName, f.pointSize, [m selectedFont].fontName);
}
@end

// ---------------------------------------------------------------- a text view: typing, selecting, undo, its delegate
@interface NSAttributedString (Plain)
- (instancetype)initWithString:(NSString *)s;
@end
@interface NSTextView (Validated)
- (BOOL)performValidatedReplacementInRange:(NSRange)r withAttributedString:(NSAttributedString *)s;
@end
@interface Editor : NSObject <NSApplicationDelegate> @property (strong) NSTextView *text; @property int changes; @end
@implementation Editor
- (void)start {
    NSScrollView *scroll = [[NSScrollView alloc] initWithFrame:NSMakeRect(20, 20, 360, 260)];
    scroll.hasVerticalScroller = YES;
    NSTextView *t = self.text = [[NSTextView alloc] initWithFrame:NSMakeRect(0, 0, 345, 260)];
    t.allowsUndo = YES;
    t.delegate = self;
    t.font = [NSFont fontWithName:@"Menlo" size:13];
    t.string = @"The quick brown fox jumps over the lazy dog, and then it does so again.\nSecond line\nThird";
    scroll.documentView = t;
    [root addSubview:scroll];
    [win makeFirstResponder:t];
    t.selectedRange = NSMakeRange(0, 0);
    say(@"font %@, length %lu, container %g", [t.textStorage attribute:NSFontAttributeName atIndex:3 effectiveRange:0] ?
        @"kept" : @"lost", [t.textStorage length], t.textContainer.containerSize.width);
    __block int lines = 0;
    [t.layoutManager enumerateLineFragmentsForGlyphRange:NSMakeRange(0, [t.textStorage length])
        usingBlock:^(NSRect r, NSRect used, NSTextContainer *c, NSRange range, BOOL *stop) {
            say(@"line %d at %lu+%lu", lines++, range.location, range.length);
        }];
}
- (BOOL)textView:(NSTextView *)t shouldChangeTextInRange:(NSRange)r replacementString:(NSString *)s {
    return !s || strcmp([s UTF8String], "#");               /* no # allowed */
}
- (BOOL)textView:(NSTextView *)t doCommandBySelector:(SEL)s {
    if (s != @selector(cancelOperation:)) return NO;
    NSAttributedString *no = [[NSAttributedString alloc] initWithString:@"#"], *yes = [[NSAttributedString alloc] initWithString:@"Thy"];
    BOOL refused = ![t performValidatedReplacementInRange:NSMakeRange(0, 3) withAttributedString:no];
    say(@"escape %d %d", refused, [t performValidatedReplacementInRange:NSMakeRange(0, 3) withAttributedString:yes]);
    t.selectedRange = NSMakeRange(0, 0);
    return YES;
}
- (void)textDidBeginEditing:(NSNotification *)n { say(@"begin"); }
- (void)textDidChange:(NSNotification *)n { self.changes++; }
- (void)textViewDidChangeSelection:(NSNotification *)n { }
- (void)about:(id)s {                                       /* Command-I: how things stand */
    NSRange r = self.text.selectedRange;
    NSString *all = self.text.string;
    say(@"%lu+%lu changes %d \"%@\"", r.location, r.length, self.changes, all);
}
- (void)undo:(id)s { [[self.text undoManager] undo]; }
- (void)redo:(id)s { [[self.text undoManager] redo]; }
@end

// ---------------------------------------------------------------- styled text: layout, RTF, HTML, drawing
@interface Styled : NSView @property (strong) NSAttributedString *text; @end
@implementation Styled
- (void)drawRect:(NSRect)r { [self.text drawInRect:NSMakeRect(0, 0, self.bounds.size.width, self.bounds.size.height)]; }
@end
static NSData *bytes(const char *s) { return [[NSString stringWithUTF8String:s] dataUsingEncoding:4]; }
@interface Rich : NSObject <NSApplicationDelegate> @property (strong) NSTextView *text; @end
@implementation Rich
- (void)textStorage:(NSTextStorage *)s didProcessEditing:(NSUInteger)mask range:(NSRange)r changeInLength:(NSInteger)d {
    say(@"edited %lu %lu+%lu by %ld", mask, r.location, r.length, d);
}
- (BOOL)textView:(NSTextView *)t clickedOnLink:(id)link atIndex:(NSUInteger)i {
    say(@"link %@ at %lu", link, i);
    return YES;
}
- (void)start {
    NSTextView *t = self.text = [[NSTextView alloc] initWithFrame:NSMakeRect(20, 130, 360, 160)];
    t.delegate = self;
    [root addSubview:t];
    NSTextStorage *s = t.textStorage;
    s.delegate = self;
    NSAttributedString *html = [[NSAttributedString alloc] initWithHTML:bytes(
        "<h2>Title</h2><p>Some <b>bold</b>, <i>italic</i> and <span style='color:#c00000'>red</span> text with a "
        "<a href='https://example.org/'>link</a>.</p><ul><li>First thing</li><li>Second <code>thing()</code></li></ul>")
        documentAttributes:0];
    [s appendAttributedString:html];
    [s beginEditing];
    [s addAttribute:NSBackgroundColorAttributeName value:[NSColor colorWithCalibratedRed:1 green:1 blue:0.4 alpha:1]
              range:NSMakeRange(11, 4)];
    [s replaceCharactersInRange:NSMakeRange(0, 5) withString:@"A title"];
    [s endEditing];
    say(@"%@", s.string);
    NSData *rtf = [s RTFFromRange:NSMakeRange(0, [s length]) documentAttributes:0];
    NSAttributedString *back = [[NSAttributedString alloc] initWithRTF:rtf documentAttributes:0];
    say(@"rtf same text %d", [back.string isEqualToString:s.string]);

    NSMutableParagraphStyle *right = [NSMutableParagraphStyle new];
    right.alignment = 2;
    Styled *v = [[Styled alloc] initWithFrame:NSMakeRect(20, 10, 360, 110)];
    NSMutableAttributedString *a = [[NSMutableAttributedString alloc] initWithString:@"Drawn in a view, wrapped over "
        "several lines because it is long\nat the right\n" attributes:@{NSFontAttributeName: [NSFont systemFontOfSize:20]}];
    [a addAttribute:NSParagraphStyleAttributeName value:right range:NSMakeRange(63, 12)];
    [a addAttribute:NSUnderlineStyleAttributeName value:[NSNumber numberWithInt:1] range:NSMakeRange(0, 5)];
    v.text = a;
    [root addSubview:v];
    NSRect r = [a boundingRectWithSize:(NSSize){360, 1000} options:1];
    say(@"one line %d, wrapped %d", a.size.height > 40 && a.size.height < 55, r.size.height > 65 && r.size.width <= 360);
}
- (void)about:(id)sender { }
@end

// ---------------------------------------------------------------- an exception nobody catches in an action
@interface Raise : NSObject
@property int clicks;
@end
@implementation Raise
- (void)start {
    NSButton *b = [NSButton buttonWithTitle:@"Raise" target:self action:@selector(go:)];
    b.frame = NSMakeRect(20, 20, 100, 30);
    [root addSubview:b];
}
- (void)go:(id)sender {
    self.clicks++;
    say(@"click %d", self.clicks);
    @try { if (self.clicks != 2) [@[@"a"] objectAtIndex:3]; }
    @finally { say(@"finally"); }
    say(@"no exception");
}
- (void)about:(id)sender { }
@end

// ---------------------------------------------------------------- open and save panels
extern SEL NSSelectorFromString(NSString *);
extern Class NSClassFromString(NSString *);
@interface NSURLRequest : NSObject
@property (readonly) NSURL *URL;
@end
@interface NSError : NSObject
@property (readonly) NSString *domain;
@property (readonly) NSInteger code;
@end
@interface NSString (Panels)
- (NSString *)stringByAppendingFormat:(NSString *)f, ...;
- (NSString *)substringToIndex:(NSUInteger)i;
@end
@interface NSSavePanel : NSWindow
+ (NSSavePanel *)savePanel;
@property (copy) NSArray *allowedFileTypes;
@property (copy) NSString *nameFieldStringValue;
@property (readonly) NSURL *URL;
- (NSInteger)runModal;
- (void)beginSheetModalForWindow:(NSWindow *)w completionHandler:(void (^)(NSInteger code))h;
@end
@interface NSOpenPanel : NSSavePanel
+ (NSOpenPanel *)openPanel;
@property BOOL allowsMultipleSelection, canChooseDirectories;
@property (readonly) NSArray *URLs;
@end

static NSString *joined(NSArray *list) {
    NSString *s = @"";
    for (NSString *x in list) s = [s stringByAppendingFormat:@"%@ ", x];
    return s;
}

@interface Panels : NSObject @end
@implementation Panels
- (void)start {
    NSArray *titles = @[@"Open", @"Save", @"Sheet"];
    for (int i = 0; i < 3; i++) {
        NSButton *b = [NSButton buttonWithTitle:titles[i] target:self action:NSSelectorFromString([titles[i] stringByAppendingString:@":"])];
        b.frame = NSMakeRect(20 + 110 * i, 20, 100, 30);
        [root addSubview:b];
    }
}
- (void)Open:(id)sender {
    NSOpenPanel *p = [NSOpenPanel openPanel];
    say(@"defaults %d %d", p.allowsMultipleSelection, p.canChooseDirectories);
    p.allowsMultipleSelection = YES;
    p.allowedFileTypes = @[@"txt", @"public.png"];
    NSInteger code = [p runModal];
    say(@"open %d: %@", (int)code, joined([p.URLs valueForKey:@"path"]));
}
- (void)Save:(id)sender {
    NSSavePanel *p = [NSSavePanel savePanel];
    p.nameFieldStringValue = @"notes";
    p.allowedFileTypes = @[@"md"];
    NSInteger code = [p runModal];
    say(@"save %d: %@ %@", (int)code, p.URL.path, p.nameFieldStringValue);
}
- (void)Sheet:(id)sender {
    NSOpenPanel *p = [NSOpenPanel openPanel];
    p.canChooseDirectories = YES;
    [p beginSheetModalForWindow:win completionHandler:^(NSInteger code) { say(@"sheet %d: %@", (int)code, p.URL.path); }];
    say(@"sheet begun");
}
@end

// ---------------------------------------------------------------- web views
@interface WKNavigationAction : NSObject
@property (readonly) NSURLRequest *request;
@property (readonly) NSInteger navigationType;
@end
@interface WKWebView : NSView
- (instancetype)initWithFrame:(NSRect)r configuration:(id)c;
- (id)loadHTMLString:(NSString *)html baseURL:(NSURL *)url;
- (void)evaluateJavaScript:(NSString *)s completionHandler:(void (^)(id result, NSError *error))h;
@property (weak) id navigationDelegate;
@property (readonly) NSString *title;
@property (readonly) NSURL *URL;
@property (readonly) BOOL canGoBack;
- (id)goBack;
@end

@interface Web : NSObject @property (strong) WKWebView *web; @end
@implementation Web
- (void)start {
    self.web = [[NSClassFromString(@"WKWebView") alloc] initWithFrame:root.bounds configuration:nil];
    self.web.navigationDelegate = self;
    [root addSubview:self.web];
    [self.web loadHTMLString:@"<title>One</title><h1>First page</h1><p>Some <b>bold</b> text.</p>"
                              "<p><a href='data:text/html,%3Ctitle%3ETwo%3C/title%3E%3Cp%3ESecond%3C/p%3E'>next</a>"
                     baseURL:[NSURL URLWithString:@"https://example.com/a/index.html"]];
    NSButton *b = [NSButton buttonWithTitle:@"Back" target:self action:@selector(back:)];
    b.frame = NSMakeRect(290, 10, 100, 30);
    [root addSubview:b];
}
- (void)webView:(WKWebView *)w decidePolicyForNavigationAction:(WKNavigationAction *)a
    decisionHandler:(void (^)(NSInteger))decide {
    say(@"decide %@ type %d", [a.request.URL.absoluteString substringToIndex:12], (int)a.navigationType);
    decide(1);
}
- (void)webView:(WKWebView *)w didFinishNavigation:(id)n {
    say(@"finished %@ back %d", w.title, w.canGoBack);
    if (!w.canGoBack) [w evaluateJavaScript:@"1+1" completionHandler:^(id result, NSError *e) {
        say(@"script %@ %@ %d", result, e.domain, (int)e.code);
    }];
}
- (void)back:(id)sender { [self.web goBack]; }
@end

// ---------------------------------------------------------------- a web view's observers, history, own scheme, answers, files, cookies
@interface WKWebView (Site)
- (id)loadRequest:(NSURLRequest *)r;
- (id)goToBackForwardListItem:(id)item;
@property (readonly) id backForwardList;
@end
@interface NSObject (Site)
+ (id)defaultDataStore; + (id)requestWithURL:(NSURL *)u; - (NSString *)stringByAppendingPathComponent:(NSString *)s;
- (id)httpCookieStore;
- (void)setURLSchemeHandler:(id)h forURLScheme:(NSString *)s;
- (id)currentItem; - (id)backItem; - (id)forwardItem; - (NSArray *)backList; - (NSArray *)forwardList;
- (NSString *)title; - (NSURL *)URL; - (NSString *)host; - (NSString *)protocol; - (NSInteger)port;
- (id)securityOrigin; - (id)targetFrame; - (NSURLRequest *)request; - (id)response; - (BOOL)canShowMIMEType;
- (void)didReceiveResponse:(id)r; - (void)didReceiveData:(NSData *)d; - (void)didFinish;
- (void)setDelegate:(id)d;
- (void)getAllCookies:(void (^)(NSArray *))h;
- (NSString *)name; - (NSString *)value;
- (id)initWithURL:(NSURL *)u MIMEType:(NSString *)m expectedContentLength:(NSInteger)n textEncodingName:(NSString *)e;
- (NSString *)MIMEType; - (NSString *)suggestedFilename;
@end

@interface Site : NSObject @property (strong) WKWebView *web; @property int pages; @end
@implementation Site
- (void)start {
    id c = [NSClassFromString(@"WKWebViewConfiguration") new];
    [c setURLSchemeHandler:self forURLScheme:@"mine"];
    self.web = [[NSClassFromString(@"WKWebView") alloc] initWithFrame:root.bounds configuration:c];
    self.web.navigationDelegate = self;
    for (NSString *key in @[@"title", @"loading", @"canGoBack"]) [self.web addObserver:self forKeyPath:key options:1 context:0];
    [root addSubview:self.web];
    [self load:@"mine://home/start"];
}
- (void)load:(NSString *)u { [self.web loadRequest:[(id)NSClassFromString(@"NSURLRequest") requestWithURL:[NSURL URLWithString:u]]]; }
- (void)observeValueForKeyPath:(NSString *)key ofObject:(id)o change:(NSDictionary *)c context:(void *)x {
    say(@"%@ is %@", key, c[@"new"]);
}
- (void)webView:(id)w startURLSchemeTask:(id)task {
    NSURL *u = [task request].URL;
    say(@"asked for %@", u.absoluteString);
    [task didReceiveResponse:[[NSClassFromString(@"NSURLResponse") alloc] initWithURL:u MIMEType:@"text/html" expectedContentLength:-1 textEncodingName:@"utf-8"]];
    [task didReceiveData:[@"<title>Mine</title><p>" dataUsingEncoding:4]];
    [task didReceiveData:[@"made here</p>" dataUsingEncoding:4]];
    [task didFinish];
}
- (void)webView:(WKWebView *)w decidePolicyForNavigationAction:(id)a decisionHandler:(void (^)(NSInteger))decide { decide(3); }
- (void)webView:(WKWebView *)w decidePolicyForNavigationResponse:(id)r decisionHandler:(void (^)(NSInteger))decide {
    say(@"answer %@ can show %d", [[r response] MIMEType], [r canShowMIMEType]);
    decide([r canShowMIMEType] ? 1 : 2);
}
- (void)webView:(WKWebView *)w didFinishNavigation:(id)n {
    NSArray *arguments = [NSProcessInfo processInfo].arguments;
    id list = w.backForwardList;
    say(@"at %@ back %d %@ forward %d %@", [[list currentItem] title], (int)[list backList].count, [[list backItem] title],
        (int)[list forwardList].count, [[list forwardItem] title]);
    self.pages++;
    if (self.pages == 1) [self load:arguments[2]];
    if (self.pages == 2) [w goToBackForwardListItem:[list backItem]];
    if (self.pages == 3) [self load:[arguments[2] stringByAppendingString:@"file.bin"]];
}
- (void)webView:(WKWebView *)w didFailProvisionalNavigation:(id)n withError:(NSError *)e { say(@"failed %@ %d", e.domain, (int)e.code); }
- (void)webView:(WKWebView *)w navigationResponse:(id)r didBecomeDownload:(id)d { [d setDelegate:self]; }
- (void)download:(id)d decideDestinationUsingResponse:(id)r suggestedFilename:(NSString *)name completionHandler:(void (^)(NSURL *))to {
    say(@"file %@", name);
    to([NSURL fileURLWithPath:[[NSProcessInfo processInfo].arguments[3] stringByAppendingPathComponent:name]]);
}
- (void)downloadDidFinish:(id)d {
    [[[NSClassFromString(@"WKWebsiteDataStore") defaultDataStore] httpCookieStore] getAllCookies:^(NSArray *all) {
        for (id c in all) say(@"cookie %@ is %@", [c name], [c value]);
    }];
}
@end

// ---------------------------------------------------------------- drawing: paths, clips, gradients, text, images
static NSColor *rgb(CGFloat r, CGFloat g, CGFloat b) { return [NSColor colorWithCalibratedRed:r green:g blue:b alpha:1]; }
static NSAttributedString *text(NSString *s, CGFloat size) {
    return [[NSAttributedString alloc] initWithString:s attributes:@{NSFontAttributeName: [NSFont systemFontOfSize:size]}];
}
static void rainbow(void *info, const CGFloat *in, CGFloat *out) {
    out[0] = in[0]; out[1] = 1 - in[0]; out[2] = *(CGFloat *)info; out[3] = 1;
}
/* the pixel (x, y from the bottom) of a bitmap */
static NSString *pixel(const unsigned char *data, int width, int height, int x, int y) {
    const unsigned char *p = data + ((height - 1 - y) * width + x) * 4;
    return [NSString stringWithFormat:@"%d,%d,%d,%d", p[0] / 16, p[1] / 16, p[2] / 16, p[3] / 16];
}

@interface Canvas : NSView @end
@implementation Canvas
- (void)drawRect:(NSRect)dirty {
    [[NSColor whiteColor] set];
    NSRectFill(self.bounds);
    CGContextRef c = [NSGraphicsContext currentContext].CGContext;
    NSRect box = CGContextGetClipBoundingBox(c);
    say(@"flipped %d ctm %g clip %g,%g", [NSGraphicsContext currentContext].isFlipped, CGContextGetCTM(c).d,
        box.size.width, box.size.height);

    /* curves: a heart, filled and outlined with round joins */
    NSBezierPath *p = [NSBezierPath bezierPath];
    [p moveToPoint:NSMakePoint(60, 200)];
    [p curveToPoint:NSMakePoint(60, 260) controlPoint1:NSMakePoint(0, 240) controlPoint2:NSMakePoint(30, 290)];
    [p curveToPoint:NSMakePoint(60, 200) controlPoint1:NSMakePoint(90, 290) controlPoint2:NSMakePoint(120, 240)];
    [p closePath];
    [rgb(0.9, 0.2, 0.3) setFill];
    [rgb(0.4, 0, 0.1) setStroke];
    p.lineWidth = 4;
    p.lineJoinStyle = 1;
    [p fill];
    [p stroke];

    /* a ring with the even-odd rule, a dashed line with round caps */
    NSBezierPath *ring = [NSBezierPath bezierPathWithOvalInRect:NSMakeRect(120, 200, 70, 70)];
    [ring appendBezierPathWithRect:NSMakeRect(140, 220, 30, 30)];
    ring.windingRule = 1;
    [rgb(0.1, 0.5, 0.9) set];
    [ring fill];
    NSBezierPath *dash = [NSBezierPath bezierPath];
    [dash moveToPoint:NSMakePoint(20, 180)];
    [dash lineToPoint:NSMakePoint(190, 180)];
    dash.lineWidth = 5;
    dash.lineCapStyle = 1;
    [dash setLineDash:(CGFloat[]){1, 10} count:2 phase:0];
    [dash stroke];

    /* a gradient inside a clip, which ends with the saved state */
    [NSGraphicsContext saveGraphicsState];
    [[NSBezierPath bezierPathWithRoundedRect:NSMakeRect(210, 200, 80, 70) xRadius:20 yRadius:20] addClip];
    [[[NSGradient alloc] initWithColorsAndLocations:rgb(1, 1, 0), 0.0, rgb(1, 0.4, 0), 0.5, rgb(0.6, 0, 0.6), 1.0, nil]
        drawInRect:NSMakeRect(210, 200, 80, 70) angle:90];
    [NSGraphicsContext restoreGraphicsState];
    [[[NSGradient alloc] initWithStartingColor:rgb(1, 1, 1) endingColor:rgb(0, 0.3, 0.6)]
        drawInBezierPath:[NSBezierPath bezierPathWithOvalInRect:NSMakeRect(310, 200, 70, 70)]
        relativeCenterPosition:NSMakePoint(-0.3, 0.3)];

    /* a shadow, and a turned square */
    [NSGraphicsContext saveGraphicsState];
    NSShadow *shadow = [NSShadow new];
    shadow.shadowOffset = NSMakeSize(4, -4);
    shadow.shadowBlurRadius = 6;
    [shadow set];
    [rgb(0.3, 0.7, 0.3) set];
    [NSBezierPath fillRect:NSMakeRect(20, 110, 60, 50)];
    [NSGraphicsContext restoreGraphicsState];
    [NSGraphicsContext saveGraphicsState];
    NSAffineTransform *turn = [NSAffineTransform transform];
    [turn translateXBy:140 yBy:135];
    [turn rotateByDegrees:30];
    [turn concat];
    [rgb(0.9, 0.6, 0.1) set];
    NSRectFill(NSMakeRect(-20, -20, 40, 40));
    [rgb(0, 0, 0) set];
    NSFrameRectWithWidth(NSMakeRect(-20, -20, 40, 40), 2);
    [NSGraphicsContext restoreGraphicsState];

    /* images: drawn with the focus locked, by a block, a part of one, through a mask */
    NSImage *locked = [[NSImage alloc] initWithSize:NSMakeSize(40, 40)];
    [locked lockFocus];
    [rgb(0.2, 0.2, 0.8) set];
    NSRectFill(NSMakeRect(0, 0, 40, 20));
    [rgb(0.8, 0.8, 0.2) set];
    [[NSBezierPath bezierPathWithOvalInRect:NSMakeRect(10, 20, 20, 20)] fill];
    [locked unlockFocus];
    [locked drawInRect:NSMakeRect(200, 120, 40, 40)];
    [locked drawInRect:NSMakeRect(250, 120, 40, 40) fromRect:NSMakeRect(0, 0, 20, 20) operation:2 fraction:0.5];
    __block int drawn = 0;
    NSImage *block = [NSImage imageWithSize:NSMakeSize(40, 40) flipped:NO drawingHandler:^BOOL(NSRect r) {
        drawn++;
        [rgb(0.8, 0.1, 0.5) set];
        [[NSBezierPath bezierPathWithRoundedRect:r xRadius:12 yRadius:12] fill];
        return YES;
    }];
    [block drawInRect:NSMakeRect(300, 120, 40, 40)];
    [block drawInRect:NSMakeRect(350, 120, 40, 40)];
    say(@"drawn %d", drawn);

    /* CoreText and Quartz's own gradients */
    CGContextSetTextPosition(c, 20, 80);
    CTLineDraw(CTLineCreateWithAttributedString(text(@"A line of CoreText", 18)), c);
    CGContextSaveGState(c);
    CGContextTranslateCTM(c, 210, 80);
    CGContextScaleCTM(c, 1.5, 1.5);
    [@"One and a half" drawAtPoint:NSMakePoint(0, 0) withAttributes:@{NSFontAttributeName: [NSFont systemFontOfSize:12]}];
    CGContextRestoreGState(c);
    CTFramesetterRef setter = CTFramesetterCreateWithAttributedString(
        text(@"A frame of text set in lines as wide as the path it was given, cut off below.", 12));
    CTFrameRef frame = CTFramesetterCreateFrame(setter, (CFRange){0, 0}, CGPathCreateWithRect(NSMakeRect(20, 10, 150, 48), 0), 0);
    CTFrameDraw(frame, c);
    say(@"frame lines %d all %d", (int)CTFrameGetLines(frame).count, CTFrameGetVisibleStringRange(frame).length > 70);
    CGColorSpaceRef space = CGColorSpaceCreateDeviceRGB();
    CGGradientRef g = CGGradientCreateWithColorComponents(space, (CGFloat[]){1, 0, 0, 1, 0, 0, 1, 1}, 0, 2);
    CGContextSaveGState(c);
    CGContextClipToRect(c, NSMakeRect(200, 15, 50, 50));
    CGContextDrawLinearGradient(c, g, NSMakePoint(200, 15), NSMakePoint(250, 65), 0);
    CGContextRestoreGState(c);
    CGContextDrawRadialGradient(c, g, NSMakePoint(290, 40), 5, NSMakePoint(290, 40), 25, 0);
    CGFloat blue = 0.5;
    CGShadingRef s = CGShadingCreateAxial(space, NSMakePoint(330, 0), NSMakePoint(380, 0),
        CGFunctionCreate(&blue, 1, (CGFloat[]){0, 1}, 4, 0, &(CGFunctionCallbacks){0, rainbow, 0}), NO, NO);
    CGContextSaveGState(c);
    CGContextClipToRect(c, NSMakeRect(320, 15, 70, 50));
    CGContextDrawShading(c, s);
    CGContextRestoreGState(c);
}
@end

@interface Drawing : NSObject @end
@implementation Drawing
- (void)start {
    [root addSubview:[[Canvas alloc] initWithFrame:root.bounds]];
    /* paths */
    NSBezierPath *p = [NSBezierPath bezierPath];
    [p moveToPoint:NSMakePoint(10, 10)];
    [p relativeLineToPoint:NSMakePoint(20, 0)];
    [p relativeCurveToPoint:NSMakePoint(0, 40) controlPoint1:NSMakePoint(40, 0) controlPoint2:NSMakePoint(40, 40)];
    NSRect b = p.bounds, k = p.controlPointBounds;
    NSPoint at[3];
    NSUInteger kind = [p elementAtIndex:2 associatedPoints:at];
    say(@"path %d of %d at %g,%g control %g,%g", (int)kind, (int)p.elementCount, p.currentPoint.x, p.currentPoint.y, at[1].x, at[1].y);
    say(@"bounds %g %g control %g %g", b.size.width, b.size.height, k.size.width, k.size.height);
    [p closePath];
    say(@"inside %d %d", [p containsPoint:NSMakePoint(40, 30)], [p containsPoint:NSMakePoint(65, 30)]);
    [p.bezierPathByReversingPath elementAtIndex:0 associatedPoints:at];
    say(@"reversed from %g,%g", at[0].x, at[0].y);
    /* pixels */
    static unsigned char data[40 * 30 * 4];
    CGContextRef c = CGBitmapContextCreate(data, 40, 30, 8, 160, CGColorSpaceCreateDeviceRGB(), 1);
    CGContextSetRGBFillColor(c, 1, 0, 0, 1);
    CGContextSaveGState(c);
    CGContextAddRect(c, NSMakeRect(0, 0, 40, 30));
    CGContextAddEllipseInRect(c, NSMakeRect(10, 5, 20, 20));
    CGContextEOFillPath(c);
    CGContextAddEllipseInRect(c, NSMakeRect(10, 5, 20, 20));
    CGContextClip(c);
    CGContextSetRGBFillColor(c, 0, 0, 1, 1);
    CGContextFillRect(c, NSMakeRect(0, 0, 40, 15));
    CGContextRestoreGState(c);
    say(@"corner %@ clipped %@ empty %@", pixel(data, 40, 30, 1, 1), pixel(data, 40, 30, 20, 8), pixel(data, 40, 30, 20, 20));
    CGContextFillRect(c, NSMakeRect(18, 18, 4, 4));
    say(@"color back %@", pixel(data, 40, 30, 20, 20));
    [NSGraphicsContext saveGraphicsState];
    [NSGraphicsContext setCurrentContext:[NSGraphicsContext graphicsContextWithCGContext:c flipped:NO]];
    [rgb(0, 1, 0) set];
    NSRectFill(NSMakeRect(0, 25, 5, 5));
    [NSGraphicsContext restoreGraphicsState];
    say(@"appkit %@ context %d", pixel(data, 40, 30, 2, 27), [NSGraphicsContext currentContext] != nil);
    CGImageRef image = CGBitmapContextCreateImage(c);
    static unsigned char other[20 * 20 * 4];
    c = CGBitmapContextCreate(other, 20, 20, 8, 80, CGColorSpaceCreateDeviceRGB(), 1);
    CGContextTranslateCTM(c, 0, 20);
    CGContextScaleCTM(c, 1, -1);
    CGContextDrawImage(c, NSMakeRect(0, 0, 40, 30), image);
    say(@"turned over %@ %@", pixel(other, 20, 20, 1, 1), pixel(other, 20, 20, 1, 18));
    /* text */
    NSMutableAttributedString *a = [[NSMutableAttributedString alloc] initWithString:@"Hello wide world" attributes:@{NSFontAttributeName: [NSFont systemFontOfSize:14]}];
    [a addAttribute:NSFontAttributeName value:[NSFont boldSystemFontOfSize:14] range:NSMakeRange(6, 4)];
    CTLineRef line = CTLineCreateWithAttributedString(a);
    CGFloat up, down, x6 = CTLineGetOffsetForStringIndex(line, 6, 0);
    double width = CTLineGetTypographicBounds(line, &up, &down, 0);
    NSArray *runs = CTLineGetGlyphRuns(line);
    CTRunRef run = (__bridge CTRunRef)[runs objectAtIndex:1];
    long indices[4];
    CTRunGetStringIndices(run, (CFRange){0, 0}, indices);
    say(@"runs %d glyphs %d at %d last %d", (int)runs.count, (int)CTRunGetGlyphCount(run), (int)CTRunGetStringRange(run).location, (int)indices[3]);
    say(@"index %d %d in order %d", (int)CTLineGetStringIndexForPosition(line, NSMakePoint(x6 + 1, 0)),
        (int)CTLineGetStringIndexForPosition(line, NSMakePoint(9999, 0)), x6 > 0 && x6 < width && up > down);
    CTTypesetterRef t = CTTypesetterCreateWithAttributedString(a);
    say(@"break %d", (int)CTTypesetterSuggestLineBreak(t, 0, x6 + 5));
}
@end

// ---------------------------------------------------------------- bound: key-value observing, controllers, bindings
@interface Member : NSObject
@property (copy) NSString *first, *last;
@property BOOL member;
@property (readonly) NSString *full;
@property (strong) Member *boss;
@end
@implementation Member
+ (NSSet *)keyPathsForValuesAffectingFull { return [NSSet setWithObjects:@"first", @"last", nil]; }
- (NSString *)full { return [NSString stringWithFormat:@"%2$@, %1$@", self.first, self.last]; }
@end
static Member *person(NSString *first, NSString *last, BOOL member) {
    Member *p = [Member new];
    p.first = first; p.last = last; p.member = member;
    return p;
}

@interface Bound : NSObject <NSApplicationDelegate> {
    NSMutableArray *_people;
}
@property (strong) NSArrayController *list;
@property (strong) NSTableView *table;
@property (strong) NSTextField *name, *whole, *pref;
@property (strong) NSButton *check;
@end
@implementation Bound
- (void)observeValueForKeyPath:(NSString *)k ofObject:(id)o change:(NSDictionary *)c context:(void *)x {
    id new = c[@"new"], old = c[@"old"];
    if (c[@"indexes"]) say(@"%@ kind %@ at %lu", k, c[@"kind"], [c[@"indexes"] firstIndex]);
    else say(@"%@ kind %@ %@ -> %@", k, c[@"kind"], old, new);
}
- (void)show:(NSString *)what {
    say(@"%@: rows %ld selected %ld name '%@' (%@) whole '%@' check %ld %d", what, self.table.numberOfRows, self.table.selectedRow,
        self.name.stringValue, self.name.placeholderString, self.whole.stringValue, self.check.state, self.check.enabled);
}
- (void)start {
    /* observing: dependent keys, key paths, collections */
    Member *ann = person(@"Ann", @"Zed", YES), *bob = person(@"Bob", @"Young", NO), *cat = person(@"Cat", @"Xi", YES);
    [ann addObserver:self forKeyPath:@"full" options:3 context:0];
    ann.first = @"Anna";
    [ann removeObserver:self forKeyPath:@"full"];
    ann.first = @"Ann";
    [cat addObserver:self forKeyPath:@"boss.last" options:3 context:0];
    cat.boss = ann;
    ann.last = @"Zeta";
    cat.boss = bob;
    ann.last = @"Zed";
    bob.last = @"Yo";
    [cat removeObserver:self forKeyPath:@"boss.last"];
    _people = [NSMutableArray arrayWithArray:@[ann, bob]];
    [self addObserver:self forKeyPath:@"people" options:0 context:0];
    [[self mutableArrayValueForKey:@"people"] addObject:cat];
    [[self mutableArrayValueForKey:@"people"] removeObjectAtIndex:1];
    say(@"people %lu, last %@", _people.count, [_people.lastObject full]);
    [self removeObserver:self forKeyPath:@"people"];
    /* a table, a field, a label and a checkbox that follow an array controller */
    self.list = [NSArrayController new];
    self.list.objectClass = [Member class];
    [self.list bind:@"contentArray" toObject:self withKeyPath:@"people" options:nil];
    self.table = [[NSTableView alloc] initWithFrame:NSMakeRect(0, 0, 360, 100)];
    for (NSString *key in @[@"first", @"full"]) {
        NSTableColumn *c = [[NSTableColumn alloc] initWithIdentifier:key];
        c.width = 150;
        [self.table addTableColumn:c];
        [c bind:@"value" toObject:self.list withKeyPath:[NSString stringWithFormat:@"arrangedObjects.%@", key] options:nil];
    }
    NSScrollView *scroll = [[NSScrollView alloc] initWithFrame:NSMakeRect(20, 180, 360, 100)];
    scroll.documentView = self.table;
    [root addSubview:scroll];
    self.name = field(140, @"", nil);
    [self.name bind:@"value" toObject:self.list withKeyPath:@"selection.first" options:nil];
    self.whole = field(110, @"", nil);
    self.whole.editable = NO;
    [self.whole bind:@"value" toObject:self.list withKeyPath:@"selection.full" options:nil];
    self.check = [NSButton checkboxWithTitle:@"Member" target:nil action:0];
    self.check.frame = NSMakeRect(20, 80, 100, 18);
    [root addSubview:self.check];
    [self.check bind:@"value" toObject:self.list withKeyPath:@"selection.member" options:nil];
    [self show:@"start"];
    self.table.allowsMultipleSelection = YES;
    [self.list setSelectionIndexes:[NSIndexSet indexSetWithIndexesInRange:NSMakeRange(0, 2)]];
    [self show:@"two"];
    [self.list addObject:bob];
    [self show:@"added"];
    self.list.filterPredicate = [NSPredicate predicateWithFormat:@"first BEGINSWITH 'C'"];
    [self show:@"filtered"];
    self.list.filterPredicate = nil;
    [self.list removeObject:cat];
    [self show:@"removed"];
    /* the user defaults */
    [[NSUserDefaults standardUserDefaults] removeObjectForKey:@"pref"];
    self.pref = field(50, @"", nil);
    [self.pref bind:@"value" toObject:[NSUserDefaultsController sharedUserDefaultsController] withKeyPath:@"values.pref"
        options:@{@"NSNullPlaceholder": @"none"}];
    say(@"pref '%@' %@", self.pref.stringValue, self.pref.placeholderString);
    [[NSUserDefaults standardUserDefaults] setObject:@"set" forKey:@"pref"];
    say(@"pref '%@'", self.pref.stringValue);
    /* a stack that shares its room out */
    NSView *a = [NSView new], *b = [NSView new], *c = [NSView new];
    NSStackView *stack = [NSStackView stackViewWithViews:@[a, b, c]];
    stack.frame = NSMakeRect(20, 5, 320, 30);
    stack.spacing = 10;
    stack.distribution = 1;
    [root addSubview:stack];
    [root layoutSubtreeIfNeeded];
    say(@"stack %g %g %g", a.frame.size.width, b.frame.origin.x, c.frame.origin.x);
    b.hidden = YES;
    [root layoutSubtreeIfNeeded];
    say(@"stack %g %g", a.frame.size.width, c.frame.origin.x);
    [c.widthAnchor constraintGreaterThanOrEqualToConstant:200].active = YES;               // (equal as far as there is room)
    [root layoutSubtreeIfNeeded];
    say(@"stack %g %g of %g", a.frame.size.width, c.frame.size.width, stack.frame.size.width);
    /* the same without a window: a view of a given size, and one whose parts say how large it is */
    NSView *loose = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 100, 80)], *in = [NSView new], *deep = [NSView new];
    in.translatesAutoresizingMaskIntoConstraints = deep.translatesAutoresizingMaskIntoConstraints = NO;
    [loose addSubview:in];
    [in addSubview:deep];
    [in.leadingAnchor constraintEqualToAnchor:loose.leadingAnchor constant:10].active = YES;
    [in.trailingAnchor constraintEqualToAnchor:loose.trailingAnchor constant:-10].active = YES;
    [in.topAnchor constraintEqualToAnchor:loose.topAnchor constant:5].active = YES;
    [in.heightAnchor constraintEqualToAnchor:loose.heightAnchor multiplier:0.5].active = YES;
    [deep.widthAnchor constraintEqualToAnchor:in.widthAnchor multiplier:0.5].active = YES;
    [loose layoutSubtreeIfNeeded];
    say(@"no window: %g,%g %gx%g, deep %g", in.frame.origin.x, in.frame.origin.y, in.frame.size.width, in.frame.size.height, deep.frame.size.width);
    NSView *own = [NSView new], *part = [NSView new];
    own.translatesAutoresizingMaskIntoConstraints = part.translatesAutoresizingMaskIntoConstraints = NO;
    [own addSubview:part];
    [part.widthAnchor constraintEqualToConstant:60].active = YES;
    [part.leadingAnchor constraintEqualToAnchor:own.leadingAnchor constant:7].active = YES;
    [own.trailingAnchor constraintEqualToAnchor:part.trailingAnchor constant:7].active = YES;
    [part layoutSubtreeIfNeeded];
    say(@"as large as its part: %g, at %g", own.frame.size.width, part.frame.origin.x);
    /* a picture behind a label: it gets as large as the label, not the other way round */
    NSView *tag = [NSView new];
    NSImageView *back = [NSImageView new];
    NSTextField *front = [NSTextField labelWithString:@"tag"];
    back.image = [[NSImage alloc] initWithSize:NSMakeSize(4, 4)];
    tag.translatesAutoresizingMaskIntoConstraints = back.translatesAutoresizingMaskIntoConstraints = front.translatesAutoresizingMaskIntoConstraints = NO;
    [tag addSubview:back];
    [tag addSubview:front];
    [back.heightAnchor constraintEqualToAnchor:tag.heightAnchor multiplier:1].active = YES;
    [front.heightAnchor constraintEqualToAnchor:tag.heightAnchor multiplier:1].active = YES;
    [tag layoutSubtreeIfNeeded];
    say(@"a picture behind: %d", back.frame.size.height == front.intrinsicContentSize.height && back.frame.size.height > 10);
}
- (void)about:(id)s { [self show:@"now"]; say(@"model %@ %d", [_people[0] full], [_people[0] member]); }
@end

// ---------------------------------------------------------------- panes: split views, tabs, boxes
@interface Panes : NSObject <NSApplicationDelegate>
@property (strong) NSSplitView *split;
@property (strong) NSView *left, *right;
@property (strong) NSTabView *tabs;
@end
@implementation Panes
- (CGFloat)splitView:(NSSplitView *)v constrainMinCoordinate:(CGFloat)x ofSubviewAt:(NSInteger)i { return 80; }
- (BOOL)splitView:(NSSplitView *)v canCollapseSubview:(NSView *)s { return s == self.left; }
- (void)splitViewDidResizeSubviews:(NSNotification *)n { [self show:@"resized"]; }
- (void)show:(NSString *)what {
    NSRect l = self.left.frame, r = self.right.frame;
    say(@"%@: left %g right %g+%g collapsed %d", what, l.size.width, r.origin.x, r.size.width, [self.split isSubviewCollapsed:self.left]);
}
- (BOOL)tabView:(NSTabView *)t shouldSelectTabViewItem:(NSTabViewItem *)i { return ![i.identifier isEqual:@"no"]; }
- (void)tabView:(NSTabView *)t didSelectTabViewItem:(NSTabViewItem *)i {
    say(@"tab %@, view in it %d", i.label, i.view.superview == t);
}
- (void)start {
    self.split = [[NSSplitView alloc] initWithFrame:NSMakeRect(0, 180, 400, 120)];
    self.split.vertical = YES;
    self.split.dividerStyle = 2;
    self.left = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 100, 120)];
    self.right = [[NSView alloc] initWithFrame:NSMakeRect(101, 0, 299, 120)];
    [self.split addSubview:self.left];
    [self.split addSubview:self.right];
    [self.split adjustSubviews];
    [self show:@"start"];
    self.split.delegate = self;
    [root addSubview:self.split];
    [self.split setHoldingPriority:260 forSubviewAtIndex:0];
    self.split.frame = NSMakeRect(0, 180, 300, 120);
    [self.split setPosition:150 ofDividerAtIndex:0];
    self.split.frame = NSMakeRect(0, 180, 400, 120);
    self.tabs = [[NSTabView alloc] initWithFrame:NSMakeRect(0, 0, 240, 170)];
    self.tabs.delegate = self;
    for (NSString *name in @[@"One", @"Two", @"no"]) {
        NSTabViewItem *i = [[NSTabViewItem alloc] initWithIdentifier:name];
        i.label = name;
        i.view = [NSView new];
        [self.tabs addTabViewItem:i];
    }
    [root addSubview:self.tabs];
    NSRect c = self.tabs.contentRect;
    say(@"content %g,%g %gx%g", c.origin.x, c.origin.y, c.size.width, c.size.height);
    NSBox *box = [[NSBox alloc] initWithFrame:NSMakeRect(250, 40, 140, 100)];
    box.title = @"Group";
    [root addSubview:box];
    NSBox *line = [[NSBox alloc] initWithFrame:NSMakeRect(250, 20, 140, 5)];
    line.boxType = 2;
    [root addSubview:line];
    say(@"box holds %d", box.contentView.superview == box);
}
- (void)about:(id)s { [self show:@"now"]; }
@end

// ---------------------------------------------------------------- tools: a toolbar
@interface Tools : NSObject <NSApplicationDelegate>
@property BOOL locked;
@property (strong) NSToolbar *bar;
@end
@implementation Tools
- (NSArray *)toolbarDefaultItemIdentifiers:(NSToolbar *)t {
    return @[@"add", @"trash", @"NSToolbarFlexibleSpaceItem", @"find"];
}
- (NSToolbarItem *)toolbar:(NSToolbar *)t itemForItemIdentifier:(NSString *)i willBeInsertedIntoToolbar:(BOOL)b {
    NSToolbarItem *item = [[NSToolbarItem alloc] initWithItemIdentifier:i];
    item.label = i;
    if ([i isEqualToString:@"find"]) {
        NSTextField *f = [[NSTextField alloc] initWithFrame:NSMakeRect(0, 0, 80, 22)];
        item.view = f;
        item.minSize = NSMakeSize(80, 22);
        item.maxSize = NSMakeSize(120, 22);
        return item;
    }
    item.image = [NSImage imageWithSystemSymbolName:[i isEqualToString:@"add"] ? @"plus" : i accessibilityDescription:nil];
    item.target = self;
    item.action = @selector(press:);
    return item;
}
- (BOOL)validateToolbarItem:(NSToolbarItem *)i { return !self.locked || [i.itemIdentifier isEqualToString:@"add"]; }
- (void)press:(NSToolbarItem *)i { self.locked = YES; say(@"pressed %@", i.itemIdentifier); }
- (void)start {
    self.bar = [[NSToolbar alloc] initWithIdentifier:@"bar"];
    self.bar.delegate = self;
    self.bar.displayMode = 1;
    win.toolbar = self.bar;
    NSButton *b = [NSButton buttonWithTitle:@"Below" target:self action:@selector(below:)];
    b.frame = NSMakeRect(20, 260, 100, 32);
    [root addSubview:b];
}
- (void)below:(id)s {
    NSRect r = [[self.bar.items[3] view] frame];
    say(@"below: content %g items %lu field %g at %g", root.frame.size.height, self.bar.items.count, r.size.width, r.origin.x);
}
- (void)about:(id)s {
    [self.bar removeItemAtIndex:0];
    [self.bar insertItemWithItemIdentifier:@"add" atIndex:1];
    self.bar.visible = !self.bar.visible;
    say(@"visible %d first %@", self.bar.visible, [self.bar.items[0] itemIdentifier]);
}
@end

// ---------------------------------------------------------------- drops: pasteboards, dragging views, files and rows
@interface Card : NSView @end
@implementation Card
- (void)drawRect:(NSRect)r { [[NSColor colorWithCalibratedRed:1 green:0 blue:0 alpha:1] set]; NSRectFill(self.bounds); }
- (void)mouseDown:(NSEvent *)e {}
- (void)mouseDragged:(NSEvent *)e {
    NSPasteboardItem *item = [NSPasteboardItem new];
    [item setString:@"a card" forType:NSPasteboardTypeString];
    NSDraggingItem *d = [[NSDraggingItem alloc] initWithPasteboardWriter:item];
    [d setDraggingFrame:self.bounds contents:nil];
    [self beginDraggingSessionWithItems:@[d] event:e source:self];
}
- (NSUInteger)draggingSession:(id)s sourceOperationMaskForDraggingContext:(NSInteger)c { return 1 | 16; }
- (void)draggingSession:(id)s endedAtPoint:(NSPoint)p operation:(NSUInteger)o { say(@"ended with %lu", o); }
@end
@interface Slot : NSView @end
@implementation Slot
- (void)drawRect:(NSRect)r { [[NSColor colorWithCalibratedRed:0 green:0 blue:1 alpha:1] set]; NSRectFill(self.bounds); }
- (NSUInteger)draggingEntered:(id)i { say(@"entered, mask %lu, mine %d", [i draggingSourceOperationMask], [i draggingSource] != nil); return 1; }
- (void)draggingExited:(id)i { say(@"exited"); }
- (BOOL)performDragOperation:(id)i {
    NSPasteboard *pb = [i draggingPasteboard];
    NSArray *urls = [pb readObjectsForClasses:@[[NSURL class]] options:nil];
    if (urls.count) say(@"dropped %lu files, first %@, old names %lu", urls.count, [urls[0] lastPathComponent],
                        [[pb propertyListForType:NSFilenamesPboardType] count]);
    else say(@"dropped '%@'", [pb stringForType:NSPasteboardTypeString]);
    return YES;
}
@end
@interface Drops : NSObject <NSApplicationDelegate>
@property (strong) NSMutableArray *names;
@property (strong) NSTableView *table;
@end
@implementation Drops
- (void)pasteboard:(NSPasteboard *)pb provideDataForType:(NSString *)t { [pb setString:@"promised" forType:t]; }
- (NSInteger)numberOfRowsInTableView:(NSTableView *)t { return self.names.count; }
- (id)tableView:(NSTableView *)t objectValueForTableColumn:(NSTableColumn *)c row:(NSInteger)r { return self.names[r]; }
- (id)tableView:(NSTableView *)t pasteboardWriterForRow:(NSInteger)r { return self.names[r]; }
- (NSUInteger)tableView:(NSTableView *)t validateDrop:(id)i proposedRow:(NSInteger)r proposedDropOperation:(NSUInteger)o {
    return o == 1 && [i draggingSource] == t ? 16 : 0;
}
- (BOOL)tableView:(NSTableView *)t acceptDrop:(id)i row:(NSInteger)r dropOperation:(NSUInteger)o {
    NSString *name = [[i draggingPasteboard] stringForType:NSPasteboardTypeString];
    NSInteger from = 0;
    while (![self.names[from] isEqualToString:name]) from++;
    [self.names removeObjectAtIndex:from];
    [self.names insertObject:name atIndex:r > from ? r - 1 : r];
    [t reloadData];
    say(@"row %ld to %ld: %@", from, r, [self.names componentsJoinedByString:@" "]);
    return YES;
}
- (void)start {
    NSPasteboard *pb = [NSPasteboard pasteboardWithName:@"mine"];
    [pb clearContents];
    [pb writeObjects:@[@"one", [NSURL fileURLWithPath:@"/tmp/two.txt"]]];
    say(@"items %lu string %@ url %@", [[pb pasteboardItems] count], [pb stringForType:NSStringPboardType],
        [[pb readObjectsForClasses:@[[NSURL class]] options:nil][0] path]);
    say(@"available %d %d", [pb availableTypeFromArray:@[@"nothing", NSFilenamesPboardType]] != nil,
        [pb availableTypeFromArray:@[@"nothing"]] != nil);
    [pb declareTypes:@[NSStringPboardType] owner:self];
    say(@"promise %@", [pb stringForType:NSPasteboardTypeString]);
    Card *card = [[Card alloc] initWithFrame:NSMakeRect(20, 220, 40, 40)];
    Slot *slot = [[Slot alloc] initWithFrame:NSMakeRect(120, 200, 80, 80)];
    [slot registerForDraggedTypes:@[NSPasteboardTypeString, NSPasteboardTypeFileURL]];
    [root addSubview:card];
    [root addSubview:slot];
    self.names = [NSMutableArray arrayWithArray:@[@"red", @"green", @"blue"]];
    self.table = [[NSTableView alloc] initWithFrame:NSMakeRect(0, 0, 160, 100)];
    NSTableColumn *c = [[NSTableColumn alloc] initWithIdentifier:@"name"];
    c.width = 150;
    [self.table addTableColumn:c];
    self.table.headerView = nil;
    self.table.dataSource = self;
    [self.table registerForDraggedTypes:@[NSPasteboardTypeString]];
    NSScrollView *scroll = [[NSScrollView alloc] initWithFrame:NSMakeRect(20, 20, 180, 120)];
    scroll.documentView = self.table;
    [root addSubview:scroll];
}
@end

// ---------------------------------------------------------------- tree: what views and controllers hear
@interface Leaf : NSView @end
@implementation Leaf
- (void)viewWillMoveToWindow:(NSWindow *)w { say(@"will move to %@", w ? w.title : @"no window"); }
- (void)viewDidMoveToWindow { say(@"moved to %@", self.window ? self.window.title : @"no window"); }
- (void)viewWillMoveToSuperview:(NSView *)v { say(@"will move into %@", v ? @"a view" : @"nothing"); }
- (void)viewDidMoveToSuperview { say(@"moved into %@", self.superview ? @"a view" : @"nothing"); }
@end
@interface Page : NSViewController @end
@implementation Page
- (void)loadView { self.view = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 120, 60)]; }
- (void)viewDidLoad { [super viewDidLoad]; say(@"loaded"); }
- (void)viewWillAppear { say(@"will appear"); }
- (void)viewDidAppear { say(@"appeared"); }
- (void)viewWillDisappear { say(@"will disappear"); }
- (void)viewDidDisappear { say(@"disappeared"); }
@end
@interface NSWindow (Hasty)
@property BOOL releasedWhenClosed;
@property (strong) NSViewController *contentViewController;
- (void)orderOut:(id)s;
@end
/* shows its window itself when it is told that it will appear: hidden first, if it is there already */
@interface Hasty : NSViewController @end
@implementation Hasty { int told, seen; }
- (void)loadView { self.view = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 120, 60)]; }
- (void)viewWillAppear {
    NSWindow *w = self.view.window;
    if (told++ < 5) {
        say(@"visible already: %d", w.isVisible);
        if (w.isVisible) [w orderOut:nil];
        [w makeKeyAndOrderFront:nil];
    }
}
- (void)viewDidAppear { seen++; }
- (void)tell { say(@"told %d, seen %d, visible %d", told, seen, self.view.window.isVisible); }
@end
@interface Tree : NSObject <NSApplicationDelegate>
@property (strong) Page *page;
@property (strong) NSPopover *popover;
@property (strong) NSAnimation *animation;
@property (strong) NSView *anchor;
@end
@implementation Tree
- (void)popoverDidShow:(id)n { say(@"popover shown"); }
- (BOOL)popoverShouldClose:(id)p { say(@"popover asked"); return YES; }
- (void)popoverDidClose:(id)n { say(@"popover closed"); }
- (void)animationDidEnd:(NSAnimation *)a {
    say(@"animated to %.0f, hidden %d", self.anchor.frame.origin.x, self.anchor.isHidden);
}
- (void)start {
    NSView *box = [[NSView alloc] initWithFrame:NSMakeRect(10, 10, 100, 100)];
    Leaf *leaf = [[Leaf alloc] initWithFrame:NSMakeRect(0, 0, 10, 10)];
    [box addSubview:leaf];
    [root addSubview:box];
    [box removeFromSuperview];
    [leaf removeFromSuperview];
    self.page = [Page new];
    [root addSubview:self.page.view];
    say(@"-- showing");
}
- (void)applicationDidFinishLaunching:(id)n {
    Hasty *hasty = [Hasty new];
    NSWindow *other = [[NSWindow alloc] initWithContentRect:NSMakeRect(500, 300, 120, 60) styleMask:1 backing:2 defer:NO];
    other.releasedWhenClosed = NO;
    other.contentViewController = hasty;
    [other makeKeyAndOrderFront:nil];
    [hasty performSelector:@selector(tell) withObject:nil afterDelay:0.3];
    [other performSelector:@selector(close) withObject:nil afterDelay:0.4];
    [self.page.view removeFromSuperview];
    say(@"-- popover");
    self.anchor = [[NSView alloc] initWithFrame:NSMakeRect(150, 100, 60, 20)];
    [root addSubview:self.anchor];
    self.popover = [NSPopover new];
    self.popover.contentViewController = self.page;
    self.popover.delegate = self;
    self.popover.behavior = 1;
    [self.popover showRelativeToRect:NSMakeRect(0, 0, 0, 0) ofView:self.anchor preferredEdge:3];
    /* the keyboard goes along only if something in it wants it */
    say(@"keyboard in it: %d", [self.page.view.window isKeyWindow]);
    NSPopover *asks = [NSPopover new];
    NSViewController *form = [NSViewController new];
    form.view = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 100, 40)];
    [form.view addSubview:[[NSTextField alloc] initWithFrame:NSMakeRect(5, 5, 90, 22)]];
    asks.contentViewController = form;
    [asks showRelativeToRect:NSMakeRect(0, 0, 0, 0) ofView:self.anchor preferredEdge:1];
    say(@"keyboard in the one with a field: %d", [form.view.window isKeyWindow]);
    [asks close];
    NSRect f = self.page.view.window.frame;
    say(@"popover at %.0f,%.0f %.0fx%.0f shown %d", f.origin.x, f.origin.y, f.size.width, f.size.height, self.popover.isShown);
    self.animation = [[NSViewAnimation alloc] initWithViewAnimations:@[@{NSViewAnimationTargetKey: self.anchor,
        NSViewAnimationEndFrameKey: [NSValue valueWithRect:NSMakeRect(250, 100, 60, 20)],
        NSViewAnimationEffectKey: NSViewAnimationFadeOutEffect}]];
    self.animation.delegate = self;
    self.animation.animationBlockingMode = 1;
    [self.animation startAnimation];
}
@end

// ---------------------------------------------------------------- predicates: a predicate editor
@interface Predicates : NSObject <NSApplicationDelegate>
@property (strong) NSPredicateEditor *editor;
@end
@implementation Predicates
- (void)changed:(id)s { say(@"now %@", [[self.editor objectValue] predicateFormat]); }
- (void)start {
    self.editor = [[NSPredicateEditor alloc] initWithFrame:NSMakeRect(0, 100, 400, 200)];
    NSArray *texts = @[[NSExpression expressionForKeyPath:@"name"], [NSExpression expressionForKeyPath:@"artist"]];
    NSArray *kinds = @[[NSExpression expressionForConstantValue:@"rock"], [NSExpression expressionForConstantValue:@"jazz"]];
    self.editor.rowTemplates = @[
        [[NSPredicateEditorRowTemplate alloc] initWithCompoundTypes:@[@1, @2, @0]],
        [[NSPredicateEditorRowTemplate alloc] initWithLeftExpressions:texts rightExpressionAttributeType:700 modifier:0
                                                            operators:@[@99, @4] options:1],
        [[NSPredicateEditorRowTemplate alloc] initWithLeftExpressions:@[[NSExpression expressionForKeyPath:@"year"]]
                                         rightExpressionAttributeType:200 modifier:0 operators:@[@4, @2] options:0],
        [[NSPredicateEditorRowTemplate alloc] initWithLeftExpressions:@[[NSExpression expressionForKeyPath:@"genre"]]
                                                     rightExpressions:kinds modifier:0 operators:@[@4, @5] options:0]];
    self.editor.target = self;
    self.editor.action = @selector(changed:);
    [root addSubview:self.editor];
    [self.editor setObjectValue:[NSPredicate predicateWithFormat:
        @"name CONTAINS[c] 'love' AND (year > 1990 OR genre == 'jazz')"]];
    say(@"%ld rows: %@", self.editor.numberOfRows, [[self.editor objectValue] predicateFormat]);
}
@end

// ---------------------------------------------------------------- bitmaps: representations, pixels, PDF
@interface Swatch : NSView @end
@implementation Swatch
- (void)drawRect:(NSRect)r { [[NSColor colorWithCalibratedRed:0 green:1 blue:0 alpha:1] set]; NSRectFill(NSMakeRect(0, 0, 10, 20)); }
@end
@interface Bitmaps : NSObject <NSApplicationDelegate> @end
@implementation Bitmaps
- (NSString *)at:(NSBitmapImageRep *)r x:(NSInteger)x y:(NSInteger)y {
    NSColor *c = [r colorAtX:x y:y];
    return [NSString stringWithFormat:@"%.0f %.0f %.0f %.0f", c.redComponent * 255, c.greenComponent * 255,
            c.blueComponent * 255, c.alphaComponent * 255];
}
- (NSBitmapImageRep *)make {
    return [[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL pixelsWide:20 pixelsHigh:10 bitsPerSample:8
        samplesPerPixel:4 hasAlpha:YES isPlanar:NO colorSpaceName:NSCalibratedRGBColorSpace bytesPerRow:0 bitsPerPixel:0];
}
- (void)start {
    NSBitmapImageRep *rep = [self make];
    say(@"%ld x %ld, row %ld, pixel %ld, samples %ld, alpha %d", rep.pixelsWide, rep.pixelsHigh, rep.bytesPerRow,
        rep.bitsPerPixel, rep.samplesPerPixel, rep.hasAlpha);
    unsigned char *p = rep.bitmapData + 2 * rep.bytesPerRow + 3 * 4;
    p[0] = 200; p[1] = 100; p[2] = 50; p[3] = 255;
    [rep setColor:[NSColor colorWithCalibratedRed:0 green:0 blue:1 alpha:1] atX:4 y:2];
    say(@"by hand %@, set %@, empty %@, blue byte %d", [self at:rep x:3 y:2], [self at:rep x:4 y:2], [self at:rep x:0 y:0], p[6]);
    [NSGraphicsContext saveGraphicsState];
    [NSGraphicsContext setCurrentContext:[NSGraphicsContext graphicsContextWithBitmapImageRep:rep]];
    [[NSColor colorWithCalibratedRed:1 green:0 blue:0 alpha:1] set];
    NSRectFill(NSMakeRect(10, 0, 10, 5));
    [NSGraphicsContext restoreGraphicsState];
    say(@"drawn below %@, above %@, kept %@, in the buffer %d", [self at:rep x:12 y:8], [self at:rep x:12 y:1],
        [self at:rep x:3 y:2], rep.bitmapData[8 * rep.bytesPerRow + 12 * 4]);
    NSData *png = [rep representationUsingType:4 properties:@{}];
    NSBitmapImageRep *again = [NSBitmapImageRep imageRepWithData:png];
    say(@"png %d, again %ld x %ld, %@", png.length > 60, again.pixelsWide, again.pixelsHigh, [self at:again x:12 y:8]);
    NSImage *image = [[NSImage alloc] initWithSize:NSMakeSize(20, 10)];
    [image addRepresentation:rep];
    NSBitmapImageRep *tiff = [NSBitmapImageRep imageRepWithData:[image TIFFRepresentation]];
    say(@"image has %lu, as tiff %@", image.representations.count, [self at:tiff x:12 y:8]);
    Swatch *v = [[Swatch alloc] initWithFrame:NSMakeRect(5, 5, 20, 20)];
    [root addSubview:v];
    NSBitmapImageRep *cache = [v bitmapImageRepForCachingDisplayInRect:v.bounds];
    [v cacheDisplayInRect:v.bounds toBitmapImageRep:cache];
    say(@"view %ld x %ld: %@ and %@", cache.pixelsWide, cache.pixelsHigh, [self at:cache x:5 y:5], [self at:cache x:15 y:5]);
    NSImage *page = [[NSImage alloc] initWithData:[v dataWithPDFInsideRect:v.bounds]];
    NSBitmapImageRep *flat = [NSBitmapImageRep imageRepWithData:[page TIFFRepresentation]];
    say(@"pdf %.0f x %.0f, green on the left %d", page.size.width, page.size.height,
        [flat colorAtX:flat.pixelsWide / 4 y:flat.pixelsHigh / 2].redComponent < 0.2);
}
@end

// ---------------------------------------------------------------- letters: documents, saving, attributes of files
@interface Letter : NSDocument
@property (strong) NSString *text;
@end
@implementation Letter
- (NSData *)dataOfType:(NSString *)t error:(NSError **)e { say(@"data of %@", t); return [self.text dataUsingEncoding:4]; }
- (BOOL)readFromData:(NSData *)d ofType:(NSString *)t error:(NSError **)e {
    self.text = [[NSString alloc] initWithData:d encoding:4];
    return YES;
}
- (BOOL)writeSafelyToURL:(NSURL *)u ofType:(NSString *)t forSaveOperation:(NSUInteger)o error:(NSError **)e {
    BOOL ok = [super writeSafelyToURL:u ofType:t forSaveOperation:o error:e];
    say(@"written %@ %d", u.lastPathComponent, ok);
    return ok;
}
- (NSArray *)writableTypesForSaveOperation:(NSUInteger)o { return @[@"public.plain-text"]; }
- (void)write:(NSString *)t {
    [[self.undoManager prepareWithInvocationTarget:self] write:self.text];
    self.text = t;
}
@end
@interface Letters : NSObject <NSApplicationDelegate>
@property (strong) Letter *letter;
@end
@implementation Letters
- (void)state:(NSString *)when { say(@"%@: '%@' edited %d", when, self.letter.text, self.letter.isDocumentEdited); }
- (void)start {
    [[NSString stringWithFormat:@"one"] writeToFile:@"letter.txt" atomically:YES encoding:4 error:NULL];
    setxattr("letter.txt", "org.example.mark", "kept", 4, 0, 0);
    NSURL *url = [NSURL fileURLWithPath:@"letter.txt"];
    self.letter = [[Letter alloc] initWithContentsOfURL:url ofType:@"public.plain-text" error:NULL];
    NSWindowController *wc = [[NSWindowController alloc] initWithWindow:win];
    [self.letter addWindowController:wc];
    [[NSDocumentController sharedDocumentController] addDocument:self.letter];
    [self state:@"opened"];
}
- (void)applicationDidFinishLaunching:(id)n {
    [self.letter write:@"two"];
    [self performSelector:@selector(next) withObject:nil afterDelay:0.05];
}
- (void)next {
    [self state:@"changed"];
    [self.letter.undoManager undo];
    [self state:@"undone"];
    [self.letter.undoManager redo];
    [self state:@"redone"];
    [self.letter saveDocument:nil];
    [self state:@"saved"];
    char value[8] = {0};
    say(@"file has '%@', attribute %ld '%s', missing %ld",
        [NSString stringWithContentsOfFile:@"letter.txt" encoding:4 error:NULL],
        getxattr("letter.txt", "org.example.mark", value, 7, 0, 0), value, getxattr("letter.txt", "nothing", NULL, 0, 0, 0));
    [self.letter write:@"three"];
    [self performSelector:@selector(last) withObject:nil afterDelay:0.8];
}
- (void)last {
    [self state:@"changed again"];
    [win performClose:nil];
    say(@"visible %d", win.isVisible);
    [win performClose:nil];
    say(@"visible %d, file has '%@'", win.isVisible,
        [NSString stringWithContentsOfFile:@"letter.txt" encoding:4 error:NULL]);
}
@end

// ---------------------------------------------------------------- margin: a scroll view as wide as what is in it wants
@interface MarginView : NSView
@property (nonatomic) CGFloat wide;
@end
@implementation MarginView
- (NSSize)intrinsicContentSize { return NSMakeSize(self.wide, 900); }
- (void)setWide:(CGFloat)w { _wide = w; [self invalidateIntrinsicContentSize]; }
@end

static void tie(NSView *a, NSInteger x, NSView *b, NSInteger y, CGFloat c) {
    [[NSLayoutConstraint constraintWithItem:a attribute:x relatedBy:0 toItem:b attribute:y multiplier:1 constant:c] setActive:YES];
}

@interface Margin : NSObject @end
@implementation Margin {
    NSScrollView *left, *right;
    MarginView *margin;
}
- (void)start {
    left = [[NSScrollView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    right = [[NSScrollView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    margin = [[MarginView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    for (NSView *v in @[left, right, margin]) v.translatesAutoresizingMaskIntoConstraints = NO;
    [root addSubview:left];
    [root addSubview:right];
    left.documentView = margin;
    NSView *clip = [margin superview];
    enum { Left = 1, Right, Top, Bottom, Width = 7 };
    tie(margin, Left, clip, Left, 0), tie(margin, Right, clip, Right, 0), tie(margin, Top, clip, Top, 0);
    tie(left, Width, margin, Width, 0);
    for (NSView *v in @[left, right]) tie(v, Top, root, Top, 0), tie(v, Bottom, root, Bottom, 0);
    tie(left, Left, root, Left, 0), tie(right, Left, left, Right, 1), tie(right, Right, root, Right, 0);
    margin.wide = 42;
    [self performSelector:@selector(more) withObject:nil afterDelay:0.2];
}
- (void)say {
    say(@"margin %g clip %g left %g right %g+%g", margin.frame.size.width, [margin superview].frame.size.width,
        left.frame.size.width, right.frame.origin.x, right.frame.size.width);
}
- (void)more {
    [self say];
    margin.wide = 60;                                      // later: nobody asks for a layout
    [self performSelector:@selector(say) withObject:nil afterDelay:0.2];
}
@end

// ---------------------------------------------------------------- printing: a text over pages, a view with its own pages
@interface PagesView : NSView @end
@implementation PagesView
- (BOOL)isFlipped { return YES; }
- (BOOL)knowsPageRange:(NSRange *)r { r->location = 1, r->length = 3; return YES; }
- (NSRect)rectForPage:(NSInteger)n { return NSMakeRect(0, (n - 1) * 100, 200, 100); }
- (void)drawRect:(NSRect)r {
    NSString *s = [NSString stringWithFormat:@"own %d at %g", (int)[NSPrintOperation currentOperation].currentPage, r.origin.y];
    [s drawAtPoint:NSMakePoint(10, r.origin.y + 10) withAttributes:nil];
    [[NSColor redColor] set];
    NSRectFill(NSMakeRect(0, r.origin.y + 50, 200, 50));
}
- (void)drawPageBorderWithSize:(NSSize)s { [@"border" drawAtPoint:NSMakePoint(20, s.height - 40) withAttributes:nil]; }
@end

@interface Printing : NSObject @end
@implementation Printing
- (void)start { [self performSelector:@selector(print) withObject:nil afterDelay:1.5]; }
- (void)print {
    NSString *folder = [[NSProcessInfo processInfo] arguments][2];
    NSScrollView *scroll = [[NSScrollView alloc] initWithFrame:root.bounds];
    NSTextView *text = [[NSTextView alloc] initWithFrame:NSMakeRect(0, 0, 380, 300)];
    scroll.documentView = text;
    [root addSubview:scroll];
    NSMutableString *all = [NSMutableString new];
    for (int i = 1; i <= 100; i++) [all appendFormat:@"line %d.\n", i];
    text.string = all;
    NSPrintInfo *info = [NSPrintInfo sharedPrintInfo];
    info.paperSize = NSMakeSize(595, 842);
    [[info dictionary] setObject:@YES forKey:NSPrintHeaderAndFooter];
    info.verticallyCentered = NO;
    NSPrintOperation *op = [NSPrintOperation printOperationWithView:text printInfo:info];
    op.jobTitle = @"A text";
    say(@"text %d", [op runOperation]);
    info.orientation = 1;
    say(@"turned %g %g", info.paperSize.width, info.paperSize.height);
    PagesView *pages = [[PagesView alloc] initWithFrame:NSMakeRect(0, 0, 200, 300)];
    say(@"pages %d", [[NSPrintOperation printOperationWithView:pages printInfo:info] runOperation]);
    say(@"cancelled %d", [[NSPrintOperation printOperationWithView:pages printInfo:info] runOperation]);
    NSMutableData *data = [NSMutableData data];
    NSRect box = NSMakeRect(0, 0, 300, 200);
    CGContextRef c = CGPDFContextCreate(CGDataConsumerCreateWithCFData(data), &box, nil);
    for (int i = 0; i < 2; i++) {
        CGPDFContextBeginPage(c, nil);
        CGContextSetRGBFillColor(c, 0, 0, 1, 1);
        CGContextFillRect(c, NSMakeRect(0, 0, 100 + 100 * i, 50));             // at the bottom left
        CGPDFContextEndPage(c);
    }
    CGPDFContextClose(c);
    [data writeToFile:[folder stringByAppendingString:@"/cg.pdf"] atomically:NO];
    [[text dataWithPDFInsideRect:NSMakeRect(0, 0, 200, 60)] writeToFile:[folder stringByAppendingString:@"/part.pdf"] atomically:NO];
}
@end

// ---------------------------------------------------------------- sounds: playing, stopping, their end
@interface Sounds : NSObject @property (strong) NSSound *one; @end
@implementation Sounds
- (void)start {
    NSSound *s = self.one = [NSSound soundNamed:@"Glass"];
    say(@"found %d same %d none %d", s != nil, s == [NSSound soundNamed:@"Glass"], [NSSound soundNamed:@"No such"] == nil);
    s.delegate = self;
    s.volume = 0.5;
    say(@"play %d again %d playing %d volume %g", [s play], [s play], [s isPlaying], s.volume);
    [self performSelector:@selector(middle) withObject:nil afterDelay:0.5];
    [self performSelector:@selector(later) withObject:nil afterDelay:3];
}
- (void)middle { say(@"in the middle %d", self.one.currentTime > 0.4 && self.one.currentTime < 0.7); }
- (void)later {
    self.one.loops = YES;
    [self.one play];
    [self performSelector:@selector(end) withObject:nil afterDelay:10];
}
- (void)end {
    say(@"still %d", [self.one isPlaying]);
    [self.one stop];
    NSBeep();
}
- (void)sound:(NSSound *)s didFinishPlaying:(BOOL)whole { say(@"finished %d playing %d", whole, [s isPlaying]); }
@end

// ----------------------------------------------------------------
// ---------------------------------------------------------------- layers: views with layers, layers of their own
@interface CALayer : NSObject
+ (instancetype)layer;
@property NSRect frame, bounds;
@property NSPoint position;
@property CGFloat cornerRadius, borderWidth, shadowRadius, contentsScale;
@property float opacity, shadowOpacity;
@property NSSize shadowOffset;
@property BOOL masksToBounds;
@property CGColorRef backgroundColor, borderColor, shadowColor;
@property (strong) id contents, delegate;
@property (copy) NSString *contentsGravity;
- (void)addSublayer:(CALayer *)l;
- (void)setNeedsDisplay;
- (void)setAffineTransform:(CGAffineTransform)t;
@end
@interface CATextLayer : CALayer
@property (strong) id string;
@property CGFloat fontSize;
@property CGColorRef foregroundColor;
@property (copy) NSString *alignmentMode;
@end
@interface CAGradientLayer : CALayer
@property (copy) NSArray *colors;
@end
@interface CAShapeLayer : CALayer
@property CGPathRef path;
@property CGColorRef fillColor, strokeColor;
@property CGFloat lineWidth;
@end
@interface NSView (Layers)
@property BOOL wantsLayer;
@property (strong) CALayer *layer;
@end
extern CGPathRef CGPathCreateWithEllipseInRect(NSRect r, const CGAffineTransform *m);
extern CGAffineTransform CGAffineTransformMakeRotation(CGFloat a);

@interface LayerCard : NSView @end
@implementation LayerCard
- (BOOL)wantsUpdateLayer { return YES; }
- (void)updateLayer {
    self.layer.backgroundColor = [NSColor colorWithCalibratedRed:0.9 green:0.95 blue:1 alpha:1].CGColor;
    say(@"updateLayer");
}
@end
@interface LayerMark : NSView @end           // (it does not say that it wants to be asked, and asks for no layer)
@implementation LayerMark
- (void)updateLayer {
    self.layer.backgroundColor = [NSColor colorWithCalibratedRed:0 green:0 blue:1 alpha:1].CGColor;
    say(@"mark %d %d", self.layer != nil, self.wantsLayer);
}
@end
@interface NSTableHeaderView : NSView
@property (assign) NSTableView *tableView;
@end
@interface OwnHeading : NSTableHeaderView @end
@implementation OwnHeading
- (void)setTableView:(NSTableView *)t { [super setTableView:t]; say(@"heading of %d", t != nil && self.tableView == t); }
@end
@interface Layers : NSObject @end
@implementation Layers { CALayer *moving; }
static CGColorRef ink(double r, double g, double b, double a) { return [NSColor colorWithCalibratedRed:r green:g blue:b alpha:a].CGColor; }
- (void)press:(id)sender {
    moving.position = NSMakePoint(330, 40);
    say(@"moved to %g", moving.position.x);
}
- (void)start {
    NSView *card = [[LayerCard alloc] initWithFrame:NSMakeRect(20, 150, 170, 120)];
    say(@"layer %d", card.layer != nil);
    card.wantsLayer = YES;
    card.layer.cornerRadius = 14;
    card.layer.borderWidth = 2;
    card.layer.borderColor = ink(0.2, 0.4, 0.8, 1);
    card.layer.shadowOpacity = 0.6; card.layer.shadowRadius = 5; card.layer.shadowOffset = NSMakeSize(3, -4);
    [root addSubview:card];
    NSTextField *label = [NSTextField labelWithString:@"On a card"];
    label.frame = NSMakeRect(20, 80, 130, 20);
    [card addSubview:label];
    NSButton *b = [NSButton buttonWithTitle:@"Press" target:self action:@selector(press:)];
    b.frame = NSMakeRect(40, 20, 90, 28);
    [card addSubview:b];
    say(@"label's %d", label.layer != nil);
    [root addSubview:[[LayerMark alloc] initWithFrame:NSMakeRect(195, 200, 10, 10)]];
    NSTableView *table = [[NSTableView alloc] initWithFrame:NSMakeRect(0, 0, 50, 50)];
    table.headerView = [[OwnHeading alloc] initWithFrame:NSMakeRect(0, 0, 50, 20)];

    NSView *clip = [[NSView alloc] initWithFrame:NSMakeRect(210, 150, 170, 120)];
    clip.wantsLayer = YES;
    clip.layer.cornerRadius = 30; clip.layer.masksToBounds = YES;
    clip.layer.backgroundColor = ink(1, 0.85, 0.4, 1);
    [root addSubview:clip];
    CAGradientLayer *shade = [CAGradientLayer layer];
    shade.frame = NSMakeRect(0, 60, 170, 60);
    shade.colors = @[(__bridge id)ink(0.8, 0.1, 0.3, 1), (__bridge id)ink(0.3, 0.1, 0.7, 1)];
    [clip.layer addSublayer:shade];
    CATextLayer *text = [CATextLayer layer];
    text.frame = NSMakeRect(0, 75, 170, 30);
    text.string = @"Text layer"; text.fontSize = 20; text.alignmentMode = @"center";
    [clip.layer addSublayer:text];
    CAShapeLayer *ring = [CAShapeLayer layer];
    ring.path = CGPathCreateWithEllipseInRect(NSMakeRect(60, 8, 44, 44), 0);
    ring.fillColor = ink(1, 1, 1, 0.8); ring.strokeColor = ink(0.8, 0.3, 0, 1); ring.lineWidth = 4;
    [clip.layer addSublayer:ring];

    NSView *host = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 400, 130)];
    host.layer = [CALayer layer];
    host.wantsLayer = YES;
    [root addSubview:host];
    moving = [CALayer layer];
    moving.frame = NSMakeRect(20, 20, 60, 40);
    moving.backgroundColor = ink(0, 0.6, 0.3, 1);
    [host.layer addSublayer:moving];
    CALayer *turned = [CALayer layer];
    turned.frame = NSMakeRect(170, 40, 60, 40);
    turned.backgroundColor = ink(0.8, 0.2, 0.2, 1); turned.opacity = 0.6;
    [turned setAffineTransform:CGAffineTransformMakeRotation(0.5)];
    [host.layer addSublayer:turned];
    CALayer *own = [CALayer layer];
    own.frame = NSMakeRect(270, 80, 100, 30);
    own.delegate = self;
    [own setNeedsDisplay];
    [host.layer addSublayer:own];
}
- (void)drawLayer:(CALayer *)l inContext:(CGContextRef)c {
    say(@"drawn %gx%g", l.bounds.size.width, l.bounds.size.height);
    CGContextSetRGBFillColor(c, 0, 0, 0.6, 1);
    CGContextFillRect(c, NSMakeRect(0, 0, 100, 30));
    CGContextSetRGBFillColor(c, 1, 1, 0, 1);
    CGContextFillRect(c, NSMakeRect(5, 5, 20, 10));
}
@end

@interface NSAlert : NSObject
@property (copy) NSString *messageText, *informativeText;
@property (strong) NSView *accessoryView;
@property BOOL showsSuppressionButton;
@property (readonly, strong) NSButton *suppressionButton;
@property (readonly, copy) NSArray *buttons;
- (NSButton *)addButtonWithTitle:(NSString *)t;
- (NSInteger)runModal;
- (void)beginSheetModalForWindow:(NSWindow *)w completionHandler:(void (^)(NSInteger))h;
@end
@interface Alerts : NSObject @end
@implementation Alerts                   /* an alert with a text field and a checkbox, then one as a sheet, then a plain one */
- (void)start { [self performSelector:@selector(ask) withObject:nil afterDelay:0.5]; }
- (void)ask {
    NSAlert *a = [NSAlert new];
    a.messageText = @"Rename the session?";
    a.informativeText = @"A new name for it, which is shown in its tab and in the title of its window.";
    [a addButtonWithTitle:@"Rename"];
    [a addButtonWithTitle:@"Cancel"];
    NSTextField *name = [[NSTextField alloc] initWithFrame:NSMakeRect(0, 0, 240, 24)];
    name.stringValue = @"";
    a.accessoryView = name;
    a.showsSuppressionButton = YES;
    a.suppressionButton.title = @"Always do this";
    NSInteger code = [a runModal];
    say(@"answered %ld name %@ always %ld", (long)code, name.stringValue, (long)a.suppressionButton.state);
    NSAlert *b = [NSAlert new];
    b.messageText = @"Close it?";
    [b addButtonWithTitle:@"Close"];
    [b addButtonWithTitle:@"Cancel"];
    b.showsSuppressionButton = YES;
    [b beginSheetModalForWindow:win completionHandler:^(NSInteger c) {
        say(@"sheet %ld", (long)c);
        NSAlert *d = [NSAlert new];
        d.messageText = @"Plain";
        [d addButtonWithTitle:@"Yes"];
        [d addButtonWithTitle:@"No"];
        say(@"plain %ld", (long)[d runModal]);
    }];
}
@end

/* ---------------------------------------------------------------- a collection view: two sections that flow, then a layout of one's own */
@interface Tile : NSCollectionViewItem @end
@implementation Tile
static int tiles;
- (void)loadView {
    tiles++;
    self.view = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 10, 10)];
    NSTextField *f = [NSTextField labelWithString:@""];
    f.frame = NSMakeRect(4, 4, 60, 18);
    [self.view addSubview:f];
    self.textField = f;
}
- (void)setSelected:(BOOL)on {
    [super setSelected:on];
    self.textField.stringValue = [self.representedObject stringByAppendingString:on ? @"*" : @""];
}
@end

@interface Ring : NSCollectionViewLayout @end
@implementation Ring
- (NSSize)collectionViewContentSize { return NSMakeSize(300, 200); }
- (NSCollectionViewLayoutAttributes *)layoutAttributesForItemAtIndexPath:(NSIndexPath *)p {
    NSCollectionViewLayoutAttributes *a = [NSCollectionViewLayoutAttributes layoutAttributesForItemWithIndexPath:p];
    a.frame = NSMakeRect(20 * p.item, 100 * p.section + 10 * p.item, 50, 40);
    a.zIndex = -p.item;
    return a;
}
- (NSArray *)layoutAttributesForElementsInRect:(NSRect)r {
    NSMutableArray *all = [NSMutableArray new];
    for (int s = 0; s < 2; s++)
        for (int i = 0; i < 3; i++) [all addObject:[self layoutAttributesForItemAtIndexPath:[NSIndexPath indexPathForItem:i inSection:s]]];
    return all;
}
@end

@interface Grid : NSObject @end
@implementation Grid { NSCollectionView *grid; NSMutableArray *words, *more; NSScrollView *scroll; }
- (NSInteger)numberOfSectionsInCollectionView:(NSCollectionView *)v { return 2; }
- (NSInteger)collectionView:(NSCollectionView *)v numberOfItemsInSection:(NSInteger)s { return s ? more.count : words.count; }
- (NSCollectionViewItem *)collectionView:(NSCollectionView *)v itemForRepresentedObjectAtIndexPath:(NSIndexPath *)p {
    NSCollectionViewItem *i = [v makeItemWithIdentifier:@"tile" forIndexPath:p];
    i.representedObject = p.section ? more[p.item] : words[p.item];
    [i view];
    i.textField.stringValue = i.representedObject;
    return i;
}
- (NSView *)collectionView:(NSCollectionView *)v viewForSupplementaryElementOfKind:(NSString *)k atIndexPath:(NSIndexPath *)p {
    NSTextField *f = (NSTextField *)[v makeSupplementaryViewOfKind:k withIdentifier:@"head" forIndexPath:p];
    f.stringValue = [NSString stringWithFormat:@"section %ld", (long)p.section];
    return f;
}
- (NSSet *)collectionView:(NSCollectionView *)v shouldSelectItemsAtIndexPaths:(NSSet *)s {
    NSMutableSet *ok = [NSMutableSet new];
    for (NSIndexPath *p in s) if (![[v itemAtIndexPath:p].representedObject isEqual:@"no"]) [ok addObject:p];
    return ok;
}
- (void)tell:(NSString *)what paths:(NSSet *)s {
    NSMutableArray *a = [NSMutableArray new];
    for (NSIndexPath *p in s) [a addObject:[NSString stringWithFormat:@"%ld.%ld", (long)p.section, (long)p.item]];
    say(@"%@ %@", what, [[a sortedArrayUsingSelector:@selector(compare:)] componentsJoinedByString:@" "]);
}
- (void)collectionView:(NSCollectionView *)v didSelectItemsAtIndexPaths:(NSSet *)s { [self tell:@"chosen" paths:s]; }
- (void)collectionView:(NSCollectionView *)v didDeselectItemsAtIndexPaths:(NSSet *)s { [self tell:@"let go" paths:s]; }
- (void)where:(NSString *)what {
    NSMutableArray *a = [NSMutableArray new];
    for (NSCollectionViewItem *i in grid.visibleItems)
        [a addObject:[NSString stringWithFormat:@"%@ %d,%d", i.textField.stringValue, (int)i.view.frame.origin.x, (int)i.view.frame.origin.y]];
    say(@"%@: %@", what, [a componentsJoinedByString:@"; "]);
}
- (void)start {
    words = [@[@"a", @"b", @"c", @"no", @"e", @"f", @"g"] mutableCopy];
    more = [NSMutableArray new];
    for (int i = 0; i < 200; i++) [more addObject:[NSString stringWithFormat:@"m%d", i]];
    scroll = [[NSScrollView alloc] initWithFrame:NSMakeRect(0, 100, 400, 200)];
    scroll.hasVerticalScroller = YES;
    grid = [[NSCollectionView alloc] initWithFrame:NSMakeRect(0, 0, 400, 200)];
    NSCollectionViewFlowLayout *flow = [NSCollectionViewFlowLayout new];
    flow.itemSize = NSMakeSize(80, 40);
    flow.sectionInset = (NSEdgeInsets){5, 10, 5, 10};
    flow.headerReferenceSize = NSMakeSize(0, 20);
    grid.collectionViewLayout = flow;
    grid.dataSource = self;
    grid.delegate = self;
    grid.selectable = YES;
    grid.allowsMultipleSelection = YES;
    [grid registerClass:[Tile class] forItemWithIdentifier:@"tile"];
    [grid registerClass:[NSTextField class] forSupplementaryViewOfKind:NSCollectionElementKindSectionHeader withIdentifier:@"head"];
    scroll.documentView = grid;
    [root addSubview:scroll];
    NSButton *b = [NSButton buttonWithTitle:@"Change" target:self action:@selector(change:)];
    b.frame = NSMakeRect(10, 10, 100, 30);
    [root addSubview:b];
    b = [NSButton buttonWithTitle:@"Ring" target:self action:@selector(ring:)];
    b.frame = NSMakeRect(120, 10, 100, 30);
    [root addSubview:b];
    b = [NSButton buttonWithTitle:@"End" target:self action:@selector(end:)];
    b.frame = NSMakeRect(230, 10, 100, 30);
    [root addSubview:b];
    [win makeFirstResponder:grid];
    [self performSelector:@selector(first) withObject:nil afterDelay:0.05];
}
- (void)first {
    [self where:@"flows"];
    say(@"content %d of %d wide", (int)grid.frame.size.height, (int)grid.frame.size.width);
    NSIndexPath *p = [grid indexPathForItemAtPoint:NSMakePoint(200, 30)];
    say(@"at 200,30: %ld.%ld, between: %d", (long)p.section, (long)p.item, [grid indexPathForItemAtPoint:NSMakePoint(5, 30)] != nil);
}
- (void)change:(id)x {
    [grid performBatchUpdates:^{
        [words removeObjectAtIndex:1];
        [words insertObject:@"new" atIndex:3];
        [grid deleteItemsAtIndexPaths:[NSSet setWithObject:[NSIndexPath indexPathForItem:1 inSection:0]]];
        [grid insertItemsAtIndexPaths:[NSSet setWithObject:[NSIndexPath indexPathForItem:3 inSection:0]]];
    } completionHandler:^(BOOL done) {
        [self where:[NSString stringWithFormat:@"changed %d", done]];
        [self tell:@"still chosen" paths:grid.selectionIndexPaths];
    }];
}
- (void)end:(id)x {
    [grid scrollToItemsAtIndexPaths:[NSSet setWithObject:[NSIndexPath indexPathForItem:199 inSection:1]] scrollPosition:4];
    [self performSelector:@selector(atEnd) withObject:nil afterDelay:0.05];
}
- (void)atEnd {
    NSCollectionViewItem *last = [grid itemAtIndexPath:[NSIndexPath indexPathForItem:199 inSection:1]];
    say(@"the end: %@, few tiles made: %d, a at the top: %d", last.textField.stringValue, tiles < 90,
        [grid itemAtIndexPath:[NSIndexPath indexPathForItem:0 inSection:0]] != nil);
}
- (void)ring:(id)x {
    grid.collectionViewLayout = [Ring new];
    [self performSelector:@selector(ringed) withObject:nil afterDelay:0.05];
}
- (void)ringed { [self where:@"ring"]; }
@end

// ---------------------------------------------------------------- reckoned: cells as large as the width of the view allows
@interface Reckoned : NSObject @end
@implementation Reckoned { NSCollectionView *grid; NSScrollView *scroll; int asked; }
- (NSInteger)collectionView:(NSCollectionView *)v numberOfItemsInSection:(NSInteger)s { return 3000; }
- (NSCollectionViewItem *)collectionView:(NSCollectionView *)v itemForRepresentedObjectAtIndexPath:(NSIndexPath *)p {
    NSCollectionViewItem *i = [v makeItemWithIdentifier:@"tile" forIndexPath:p];
    if (!asked++) {
        NSRect f = i.view.frame, at = [v.collectionViewLayout layoutAttributesForItemAtIndexPath:p].frame;
        say(@"has its place: %d", f.origin.x == at.origin.x && f.size.width == at.size.width && f.size.width > 0);
    }
    return i;
}
- (NSSize)collectionView:(NSCollectionView *)v layout:(NSCollectionViewLayout *)l sizeForItemAtIndexPath:(NSIndexPath *)p {
    double side = (v.frame.size.width - 30) / 4;                  /* (none, before there is a width) */
    return NSMakeSize(side > 0 ? side : 0, side > 0 ? side : 0);
}
- (void)start {
    scroll = [[NSScrollView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    grid = [[NSCollectionView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    grid.collectionViewLayout = [NSCollectionViewFlowLayout new];
    grid.dataSource = self;
    grid.delegate = self;
    [grid registerClass:[Tile class] forItemWithIdentifier:@"tile"];
    scroll.documentView = grid;
    [root addSubview:scroll];
    NSButton *b = [NSButton buttonWithTitle:@"Narrow" target:self action:@selector(narrow)];
    b.frame = NSMakeRect(10, 260, 100, 30);
    [root addSubview:b];
    b = [NSButton buttonWithTitle:@"Say" target:self action:@selector(done)];
    b.frame = NSMakeRect(120, 260, 100, 30);
    [root addSubview:b];
    /* a layout that is asked before its view has a width, and again when it has one */
    NSScrollView *around = [[NSScrollView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    NSCollectionView *early = [[NSCollectionView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    NSCollectionViewFlowLayout *flow = [NSCollectionViewFlowLayout new];
    early.collectionViewLayout = flow;
    early.dataSource = self;
    around.documentView = early;
    [flow layoutAttributesForItemAtIndexPath:[NSIndexPath indexPathForItem:1 inSection:0]];
    around.frame = NSMakeRect(0, 0, 230, 100);
    NSRect second = [flow layoutAttributesForItemAtIndexPath:[NSIndexPath indexPathForItem:1 inSection:0]].frame;
    say(@"beside the first: %d", second.origin.x >= 50 && second.origin.y == 0);
    [self performSelector:@selector(wide) withObject:nil afterDelay:0.05];
}
- (void)tell:(NSString *)what {
    NSRect a = [grid itemAtIndexPath:[NSIndexPath indexPathForItem:5 inSection:0]].view.frame;
    say(@"%@: the sixth %g,%g %gx%g, few asked for: %d", what, a.origin.x, a.origin.y, a.size.width, a.size.height, asked < 60);
}
- (void)wide {
    say(@"without room: %d asked for", asked);
    scroll.frame = NSMakeRect(0, 0, 390, 200);
}
- (void)narrow {
    [self tell:@"wide"];
    scroll.frame = NSMakeRect(0, 0, 230, 200);
    asked = 0;
}
- (void)done { [self tell:@"narrow"]; }
@end

// ---------------------------------------------------------------- kept: what a property holds that nobody here has heard of; Escape
@interface NSWindow (Unheard)
@property (copy) int (^unheardOfBlock)(int);
@end
@interface Chained : NSView @end
@implementation Chained
- (BOOL)acceptsFirstResponder { return YES; }
@end
@interface Kept : NSObject
- (void)gone;
@end
@interface Above : NSView { @public int cancelled; } @end
@implementation Above
- (void)cancelOperation:(id)x {
    cancelled++;
    say(@"cancelled %d", cancelled);
    if (cancelled == 2) [(Kept *)NSApp.delegate gone];
}
@end
@implementation Kept { Above *above; }
__attribute__((noinline)) static void give(NSWindow *w, int n) {
    int many[4] = {n, n + 1, n + 2, n + 3};
    int a = many[1], b = many[3];
    w.unheardOfBlock = ^(int x) { return a * 100 + b * 10 + x; };      /* (it lives on this function's stack) */
}
__attribute__((noinline)) static int scribble(int n) {
    volatile int room[256];
    for (int i = 0; i < 256; i++) room[i] = -n;
    return room[n];
}
- (void)start {
    give(win, 1);
    scribble(7);
    say(@"the block: %d", win.unheardOfBlock(5));
    above = [[Above alloc] initWithFrame:NSMakeRect(0, 0, 100, 100)];
    Chained *inside = [[Chained alloc] initWithFrame:NSMakeRect(0, 0, 50, 50)];
    [above addSubview:inside];
    [root addSubview:above];
    say(@"first %d", [win makeFirstResponder:inside]);
}
- (void)gone {
    NSView *inside = above.subviews[0];
    [inside removeFromSuperview];
    [win makeFirstResponder:inside];                                    /* (too late) */
    say(@"it has the keyboard still: %d", win.firstResponder == (id)inside);
}
@end

// ---------------------------------------------------------------- pages: pages that come into a panel, and Escape in it
@interface NSViewController (Coming)
- (void)viewWillAppear;
- (void)viewDidLayout;
- (void)viewDidAppear;
@end
@interface NSPanel : NSWindow @end
@interface NSWindow (Closing)
- (void)performClose:(id)x;
@property (readonly) BOOL isVisible;
@end
@interface PageOne : NSViewController @end
@implementation PageOne
- (void)loadView { self.view = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)]; }
- (void)viewWillAppear { [super viewWillAppear]; say(@"will appear"); }
- (void)viewDidLayout { [super viewDidLayout]; say(@"laid out %g", self.view.frame.size.width); }
- (void)viewDidAppear { [super viewDidAppear]; say(@"on view %g", self.view.frame.size.width); }
@end
@interface Sheaf : NSPanel @end
@implementation Sheaf
- (void)performClose:(id)x { say(@"escaped"); [super performClose:x]; say(@"there still: %d", self.isVisible); }
@end
@interface Pages : NSObject @end
@implementation Pages { Sheaf *panel; PageOne *leaf; NSTextField *field; }
- (void)start { [self performSelector:@selector(open) withObject:nil afterDelay:0.02]; }
- (void)open {
    panel = [[Sheaf alloc] initWithContentRect:NSMakeRect(0, 0, 300, 200) styleMask:1 backing:2 defer:NO];   /* (no close button) */
    [panel makeKeyAndOrderFront:nil];
    [self performSelector:@selector(turn) withObject:nil afterDelay:0.05];
}
- (void)turn {
    leaf = [PageOne new];
    NSView *all = panel.contentView, *v = leaf.view;
    v.translatesAutoresizingMaskIntoConstraints = NO;
    [all addSubview:v];
    say(@"added");
    [v.leadingAnchor constraintEqualToAnchor:all.leadingAnchor].active = YES;
    [v.trailingAnchor constraintEqualToAnchor:all.trailingAnchor].active = YES;
    [v.topAnchor constraintEqualToAnchor:all.topAnchor].active = YES;
    [v.bottomAnchor constraintEqualToAnchor:all.bottomAnchor].active = YES;
    field = [[NSTextField alloc] initWithFrame:NSMakeRect(10, 10, 100, 24)];
    [v addSubview:field];
    [panel makeFirstResponder:field];
}
@end

// ---------------------------------------------------------------- settled: layouts that come to an end
@interface NSView (Layout) - (void)layout; @end
@interface Odd : NSView @end                                /* as large as no rounded number says */
@implementation Odd - (NSSize)intrinsicContentSize { return NSMakeSize(180.046875, 14.375); } @end
@interface Around : NSView { @public int laid; Odd *odd; } @end
@implementation Around
- (void)layout {
    [super layout];
    laid++;
    NSRect f = self.frame;
    f.size = odd.intrinsicContentSize;
    self.frame = f;
}
@end

@interface Settled : NSObject @end
@implementation Settled { Around *around; NSTextView *text; }
- (void)start {
    around = [[Around alloc] initWithFrame:NSMakeRect(20, 200, 10, 10)];
    around->odd = [[Odd alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];
    text = [[NSTextView alloc] initWithFrame:NSMakeRect(0, 0, 300, 20)];
    text.string = @"A text that would be happy with less room, but its place is fixed.";
    text.horizontallyResizable = text.verticallyResizable = YES;
    text.textContainer.widthTracksTextView = NO;
    text.textContainer.containerSize = NSMakeSize(290, 10000);
    [root addSubview:around];
    [around addSubview:around->odd];
    [around addSubview:text];
    around.translatesAutoresizingMaskIntoConstraints = around->odd.translatesAutoresizingMaskIntoConstraints = text.translatesAutoresizingMaskIntoConstraints = NO;
    tie(around->odd, 1, around, 1, 0), tie(around->odd, 3, around, 3, 0), tie(around->odd, 2, around, 2, 0), tie(around->odd, 4, around, 4, 0);
    tie(text, 1, around, 1, 8), tie(text, 3, around->odd, 4, 3), tie(text, 7, nil, 0, 300);
    tie(around, 1, root, 1, 20), tie(around, 3, root, 3, 50);
    [self performSelector:@selector(say) withObject:nil afterDelay:0.6];
}
- (void)say {
    int before = around->laid;
    say(@"laid out %s; around %g x %g, text %g x %g", before && before < 12 ? "a few times" : "again and again",
        around.frame.size.width, around.frame.size.height, text.frame.size.width, text.frame.size.height);
}
@end

// ---------------------------------------------------------------- company: a program in the background, which ends when this one does
@interface NSTask : NSObject
@property (copy) NSString *launchPath;
@property (copy) NSArray *arguments;
@property (readonly) int processIdentifier;
- (void)launch;
@end
@interface Company : NSObject @end
@implementation Company { NSTask *task; }
- (void)start { [self performSelector:@selector(go) withObject:nil afterDelay:0.05]; }
- (void)go {
    task = [NSTask new];
    task.launchPath = @"/bin/sleep";
    task.arguments = @[@"300"];
    [task launch];
    say(@"started %d", task.processIdentifier);
}
@end

// ---------------------------------------------------------------- what the pointer looks like, and tool tips
@interface NSCursor : NSObject
+ (NSCursor *)pointingHandCursor;
+ (NSCursor *)crosshairCursor;
+ (NSCursor *)closedHandCursor;
+ (NSCursor *)arrowCursor;
+ (NSCursor *)currentCursor;
+ (void)hide;
+ (void)unhide;
- (instancetype)initWithImage:(NSImage *)i hotSpot:(NSPoint)p;
- (NSPoint)hotSpot;
- (void)set;
- (void)push;
- (void)pop;
@end
@interface NSTextField (Pointers)
- (void)setSelectable:(BOOL)f;
@end
@interface NSView (Pointers)
- (void)addCursorRect:(NSRect)r cursor:(NSCursor *)c;
- (long)addToolTipRect:(NSRect)r owner:(id)o userData:(void *)d;
@property (copy) NSString *toolTip;
@end
@interface Spots : NSView { int asked; } @end
@implementation Spots
- (void)resetCursorRects {
    say(@"asked %d", ++asked);
    [self addCursorRect:NSMakeRect(0, 0, 50, 50) cursor:[NSCursor pointingHandCursor]];
    [self addCursorRect:NSMakeRect(50, 0, 50, 50) cursor:[NSCursor crosshairCursor]];
}
- (NSString *)view:(NSView *)v stringForToolTip:(long)tag point:(NSPoint)p userData:(void *)d {
    return [NSString stringWithFormat:@"tip %ld at %.0f,%.0f for %ld", tag, p.x, p.y, (long)d];
}
- (void)mouseMoved:(id)e { if ([self convertPoint:[e locationInWindow] fromView:nil].x > 150) [[NSCursor closedHandCursor] set]; }
@end
@interface Pointers : NSObject @end
@implementation Pointers
- (void)start {
    Spots *spots = [[Spots alloc] initWithFrame:NSMakeRect(0, 200, 200, 100)];
    [root addSubview:spots];
    [spots addToolTipRect:NSMakeRect(0, 0, 50, 50) owner:spots userData:(void *)7];
    NSTextField *text = field(150, @"editable", nil), *label = field(120, @"label", nil);
    label.editable = NO;
    [(id)label setSelectable:NO];
    label.toolTip = @"only a label";
    NSSplitView *split = [[NSSplitView alloc] initWithFrame:NSMakeRect(200, 0, 200, 100)];
    split.vertical = YES;
    [split addSubview:[[NSView alloc] initWithFrame:NSMakeRect(0, 0, 100, 100)]];
    [split addSubview:[[NSView alloc] initWithFrame:NSMakeRect(109, 0, 91, 100)]];
    [root addSubview:split];
    split.toolTip = @"two halves";
    (void)text;
    NSCursor *mine = [[NSCursor alloc] initWithImage:[[NSImage alloc] initWithSize:NSMakeSize(16, 16)] hotSpot:NSMakePoint(3, 4)];
    say(@"mine %.0f,%.0f", mine.hotSpot.x, mine.hotSpot.y);
    [mine push];
    BOOL shown = [NSCursor currentCursor] == mine;
    [mine pop];
    say(@"shown %d, then %d", shown, [NSCursor currentCursor] == [NSCursor arrowCursor]);
}
@end

// ---------------------------------------------------------------- a view that is placed before its container has a size
@interface NSStackView (Grown)
- (id)initWithFrame:(NSRect)f;
@end
@interface NSView (Grown)
- (void)setSubviews:(NSArray *)v;
@end
@interface NSDate : NSObject
+ (id)dateWithTimeIntervalSince1970:(double)t;
@end
@interface NSTimeZone : NSObject
+ (id)timeZoneWithName:(NSString *)n;
@end
@interface NSDateFormatter : NSObject
@property (copy) NSString *dateFormat;
@property (copy) NSTimeZone *timeZone;
- (NSString *)stringFromDate:(id)d;
- (void)setAMSymbol:(NSString *)s;
- (void)setPMSymbol:(NSString *)s;
- (void)setShortMonthSymbols:(NSArray *)s;
- (NSArray *)shortMonthSymbols;
- (NSArray *)shortWeekdaySymbols;
@end
@interface Grown : NSObject @end
@implementation Grown { NSView *main, *page; }
- (void)start {
    NSStackView *stack = [[NSStackView alloc] initWithFrame:NSMakeRect(0, 0, 400, 300)];
    stack.orientation = 1;
    stack.spacing = 0;
    main = [NSView new];
    [main.widthAnchor constraintEqualToConstant:400].active = YES;
    [main.heightAnchor constraintEqualToConstant:240].active = YES;
    NSView *footer = [NSView new];
    [footer.heightAnchor constraintEqualToConstant:60].active = YES;
    [stack addArrangedSubview:main];
    [stack addArrangedSubview:footer];
    page = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 400, 240)];
    [main addSubview:page];
    win.contentView = stack;
    [self performSelector:@selector(tell) withObject:nil afterDelay:0.2];
}
- (void)tell {
    say(@"main %.0f %.0f %.0f %.0f", main.frame.origin.x, main.frame.origin.y, main.frame.size.width, main.frame.size.height);
    say(@"page %.0f %.0f %.0f %.0f", page.frame.origin.x, page.frame.origin.y, page.frame.size.width, page.frame.size.height);
    NSView *a = [NSView new], *b = [NSView new], *c = [NSView new];
    page.subviews = @[a, b];
    page.subviews = @[c, a];
    say(@"%d views, in order %d, b left %d", (int)page.subviews.count, page.subviews[0] == c && page.subviews[1] == a, [b superview] == nil);
    NSDateFormatter *f = [NSDateFormatter new];
    f.timeZone = [NSTimeZone timeZoneWithName:@"UTC"];
    f.dateFormat = @"d MMM MMMM h a";
    [f setAMSymbol:@"morning"];
    [f setPMSymbol:@"evening"];
    [f setShortMonthSymbols:@[@"Jä", @"Fe", @"Mä"]];
    say(@"%@ / %@ / %d %@", [f stringFromDate:[NSDate dateWithTimeIntervalSince1970:60 * 86400]], [f stringFromDate:[NSDate dateWithTimeIntervalSince1970:72000]],
        (int)[f shortMonthSymbols].count, [f shortWeekdaySymbols][0]);
}
@end

// ---------------------------------------------------------------- shares: who gets how much room; and what a program calls its classes in archives
@interface NSObject (Shares)
- (Class)class;
- (id)performSelector:(SEL)s withObject:(id)o;
- (id)performSelector:(SEL)s;
@end
@interface NSCoder : NSObject
- (void)encodeObject:(id)o forKey:(NSString *)k;
- (id)decodeObjectForKey:(NSString *)k;
@end
@protocol NSCoding
- (void)encodeWithCoder:(NSCoder *)c;
- (id)initWithCoder:(NSCoder *)c;
@end
@interface NSView (Shares)
@property (readonly) NSLayoutYAxisAnchor *centerYAnchor;
@end
@interface NSKeyedArchiver : NSCoder
+ (NSData *)archivedDataWithRootObject:(id)o;
+ (void)setClassName:(NSString *)n forClass:(Class)c;
@end
@interface NSKeyedUnarchiver : NSCoder
+ (id)unarchiveObjectWithData:(NSData *)d;
+ (void)setClass:(Class)c forClassName:(NSString *)n;
@end
extern NSString *NSStringFromClass(Class c);
@interface NSObject (NotThere)
- (id)methodThatIsNotThere;
@end
extern long functionThatIsNotThere(void);
@protocol Places
- (int)authorizationStatus;
- (void)startUpdatingLocation;
- (void)setDelegate:(id)d;
@end
@interface Apple : NSObject <NSCoding>
@property (copy) NSString *kind;
@end
@implementation Apple
- (void)encodeWithCoder:(NSCoder *)c { [c encodeObject:self.kind forKey:@"kind"]; }
- (id)initWithCoder:(NSCoder *)c { if ((self = [super init])) self.kind = [c decodeObjectForKey:@"kind"]; return self; }
@end
@interface Pear : Apple @end
@implementation Pear @end

@interface Shares : NSObject <NSApplicationDelegate> @end
@implementation Shares {
    NSSplitView *split;
    NSView *left, *right, *row, *box;
}
- (void)start {
    split = [[NSSplitView alloc] initWithFrame:NSMakeRect(0, 0, 400, 300)];
    split.vertical = YES;
    split.dividerStyle = 2;
    left = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 60, 300)];
    right = [[NSView alloc] initWithFrame:NSMakeRect(61, 0, 339, 300)];
    [split addSubview:left];
    [split addSubview:right];
    [left.widthAnchor constraintGreaterThanOrEqualToConstant:150].active = YES;           // (more than it has)
    [root addSubview:split];
    [split.leadingAnchor constraintEqualToAnchor:root.leadingAnchor].active = YES;
    [split.trailingAnchor constraintEqualToAnchor:root.trailingAnchor].active = YES;
    [split.topAnchor constraintEqualToAnchor:root.topAnchor].active = YES;
    [split.bottomAnchor constraintEqualToAnchor:root.bottomAnchor].active = YES;
    split.translatesAutoresizingMaskIntoConstraints = NO;

    NSStackView *stack = [NSStackView stackViewWithViews:@[]];                            // a row is as high as what is in it
    stack.orientation = 1;
    stack.alignment = NSLayoutAttributeLeading;
    stack.translatesAutoresizingMaskIntoConstraints = NO;
    [right addSubview:stack];
    [stack.topAnchor constraintEqualToAnchor:right.topAnchor].active = YES;
    [stack.leadingAnchor constraintEqualToAnchor:right.leadingAnchor].active = YES;
    row = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 100, 170)];
    box = [NSView new];
    box.translatesAutoresizingMaskIntoConstraints = NO;
    [row addSubview:box];
    [box.heightAnchor constraintEqualToConstant:18].active = YES;
    [box.widthAnchor constraintEqualToConstant:50].active = YES;
    [box.centerYAnchor constraintEqualToAnchor:row.centerYAnchor].active = YES;
    [NSLayoutConstraint activateConstraints:[NSLayoutConstraint constraintsWithVisualFormat:@"V:|->=8-[box]->=8-|" options:0 metrics:nil
                                                                                       views:@{@"box": box}]];
    [NSLayoutConstraint activateConstraints:[NSLayoutConstraint constraintsWithVisualFormat:@"H:|-4-[box]->=4-|" options:0 metrics:nil
                                                                                       views:@{@"box": box}]];
    [stack addArrangedSubview:row];
    [self performSelector:@selector(tell) withObject:nil afterDelay:0.2];
}
- (void)tell {
    say(@"left %.0f right %.0f", left.frame.size.width, right.frame.size.width);
    say(@"row %.0f high, box at %.0f %.0f", row.frame.size.height, box.frame.origin.x, box.frame.origin.y);
    Apple *a = [Apple new];
    a.kind = @"Boskoop";
    [NSKeyedArchiver setClassName:@"Fruit" forClass:[Apple class]];
    NSData *d = [NSKeyedArchiver archivedDataWithRootObject:a];
    say(@"unknown: %d", [NSKeyedUnarchiver unarchiveObjectWithData:d] == nil);
    [NSKeyedUnarchiver setClass:[Pear class] forClassName:@"Fruit"];
    Apple *b = [NSKeyedUnarchiver unarchiveObjectWithData:d];
    say(@"a %@ is a %@ now", b.kind, NSStringFromClass([b class]));
    id<Places> manager = [[objc_getClass("CLLocationManager") alloc] init];
    [manager setDelegate:self];
}
- (void)locationManager:(id)m didFailWithError:(NSError *)e {
    say(@"%@ %d", e.domain, (int)e.code);
    id v = left;                                                    // (what is missing here: an app goes on without)
    say(@"missing: %d %ld", [v methodThatIsNotThere] == nil, functionThatIsNotThere());
}
- (void)locationManagerDidChangeAuthorization:(id<Places>)m { say(@"location: %d", [m authorizationStatus]); [m startUpdatingLocation]; }
@end

// ---------------------------------------------------------------- menubar: views a program draws itself in the menu bar; fields with grey words
@protocol StatusItem
@property (readonly) NSView *button;
- (void)setView:(NSView *)v;
- (void)setLength:(double)n;
@end
@protocol StatusBar
- (id<StatusItem>)statusItemWithLength:(double)n;
@end
@interface Gauge : NSView @end
@implementation Gauge {
@public
    double level;
}
- (void)drawRect:(NSRect)r { [[NSColor redColor] set]; NSRectFill(NSMakeRect(2, 2, level, 10)); }
- (void)mouseDown:(NSEvent *)e { say(@"the gauge was clicked"); }
@end
@interface Menubar : NSObject @end
@implementation Menubar {
    id<StatusItem> one, two;
    Gauge *gauge;
}
- (void)start {
    id<StatusBar> bar = [objc_getClass("NSStatusBar") performSelector:@selector(systemStatusBar)];
    one = [bar statusItemWithLength:-1];
    gauge = [[Gauge alloc] initWithFrame:NSMakeRect(0, 0, 40, 22)];
    gauge->level = 8;
    [one setLength:40];
    [one.button addSubview:gauge];
    say(@"button %.0f wide", one.button.frame.size.width);
    two = [bar statusItemWithLength:-1];
    Gauge *other = [[Gauge alloc] initWithFrame:NSMakeRect(0, 0, 30, 22)];
    other->level = 20;
    [two setView:other];
    NSTextField *f = [[NSTextField alloc] initWithFrame:NSMakeRect(20, 20, 200, 24)];
    f.placeholderString = @"Grüße 😀";
    [root addSubview:f];
    [self performSelector:@selector(more) withObject:nil afterDelay:5];
}
- (void)more { gauge->level = 30; [gauge setNeedsDisplay:YES]; }
@end

@interface Tests : NSObject @end
@implementation Tests @end

// ---------------------------------------------------------------- what large programs do to AppKit's own classes
extern void *class_getInstanceMethod(Class, SEL);
extern void method_exchangeImplementations(void *, void *);
static int moved;
@interface NSView (Watched)
- (void)watched_viewDidMoveToWindow;
@end
@implementation NSView (Watched)
- (void)watched_viewDidMoveToWindow { moved++; [self watched_viewDidMoveToWindow]; }
@end
@interface NSControl (Styles)
@property (copy) NSAttributedString *attributedStringValue;
- (void)setLineBreakMode:(NSUInteger)m;
@end
@interface StyledLabel : NSTextField
@property int styled;
@end
@implementation StyledLabel
- (void)style {
    self.styled++;
    self.attributedStringValue = [[NSAttributedString alloc] initWithString:self.stringValue attributes:nil];
}
- (void)setStringValue:(NSString *)s { [super setStringValue:s]; [self style]; }
- (void)setLineBreakMode:(NSUInteger)m { [super setLineBreakMode:m]; [self style]; }
@end
static int texts;
@interface NSTextView (Watched)
- (void)watched_viewWillMoveToWindow:(NSWindow *)w;
@end
@implementation NSTextView (Watched)
- (void)watched_viewWillMoveToWindow:(NSWindow *)w { texts++; [self watched_viewWillMoveToWindow:w]; }
@end
extern BOOL class_addMethod(Class, SEL, void *, const char *);
extern void *class_replaceMethod(Class, SEL, void *, const char *), *method_getImplementation(void *);
static int fields;
@interface NSControl (Fits)
- (NSSize)sizeThatFits:(NSSize)s;
@end
@interface NSBackgroundActivityScheduler : NSObject
- (instancetype)initWithIdentifier:(NSString *)i;
- (void)scheduleWithBlock:(void (^)(void (^)(NSInteger)))b;
- (void)invalidate;
@property (readonly) NSString *identifier;
@property double interval;
@property BOOL repeats;
@end
@interface NSTextField (Noted)
- (void)noted_viewWillMoveToWindow:(NSWindow *)w;
+ (instancetype)labelWithAttributedString:(NSAttributedString *)s;
@property (copy) NSAttributedString *placeholderAttributedString;
@end
@implementation NSTextField (Noted)
- (void)noted_viewWillMoveToWindow:(NSWindow *)w { fields++; [self noted_viewWillMoveToWindow:w]; }
@end
@interface NSCell (Sizes)
- (NSSize)cellSize;
@end
@interface NSColor (Blue)
+ (NSColor *)blueColor;
@end
@interface NSImage (Caps)
@property NSEdgeInsets capInsets;
@end
@interface FromTheTop : NSView @end
@implementation FromTheTop
- (BOOL)isFlipped { return YES; }
@end
@interface BigButton : NSButton @end
@implementation BigButton
- (NSSize)intrinsicContentSize { NSSize s = [(NSCell *)self.cell cellSize]; s.width += 20; return s; }
@end
@interface NSObject (Kinds)
- (BOOL)isNSString__;
- (BOOL)isNSArray__;
@end
@interface NSTextAttachment : NSObject
@property (strong) NSImage *image;
@end
@interface NSAttributedString (Pictures)
+ (NSAttributedString *)attributedStringWithAttachment:(NSTextAttachment *)a;
- (void)appendAttributedString:(NSAttributedString *)s;
@end
@interface NSTableView (Highlight)
@property NSInteger selectionHighlightStyle;
@end
@interface Habits : NSObject <NSApplicationDelegate> @end
@implementation Habits { int picks; }
- (void)tableViewSelectionDidChange:(NSNotification *)n { picks++; }
- (NSInteger)numberOfRowsInTableView:(NSTableView *)t { return 1; }
- (NSView *)tableView:(NSTableView *)t viewForTableColumn:(NSTableColumn *)c row:(NSInteger)row { return [NSView new]; }
- (void)start {
    method_exchangeImplementations(class_getInstanceMethod([NSView class], @selector(viewDidMoveToWindow)),
                                   class_getInstanceMethod([NSView class], @selector(watched_viewDidMoveToWindow)));
    StyledLabel *label = [[StyledLabel alloc] initWithFrame:NSMakeRect(20, 200, 200, 22)];
    label.stringValue = @"styled";
    [label setLineBreakMode:4];
    say(@"%@ %d times", label.stringValue, label.styled);
    [root addSubview:label];
    say(@"moved %d", moved > 0);
    // NSTextView's version of a method, which is not every view's
    void *one = class_getInstanceMethod([NSTextView class], @selector(viewWillMoveToWindow:));
    method_exchangeImplementations(one, class_getInstanceMethod([NSTextView class], @selector(watched_viewWillMoveToWindow:)));
    [root addSubview:[[NSView alloc] initWithFrame:NSMakeRect(0, 0, 10, 10)]];
    say(@"texts %d", texts);
    [root addSubview:[[NSTextView alloc] initWithFrame:NSMakeRect(20, 20, 100, 100)]];
    say(@"texts %d", texts);
    // the careful way: added if the class has none, else exchanged
    Class field = [NSTextField class];
    SEL was = @selector(viewWillMoveToWindow:), new = @selector(noted_viewWillMoveToWindow:);
    void *old = class_getInstanceMethod(field, was), *mine = class_getInstanceMethod(field, new);
    if (class_addMethod(field, was, method_getImplementation(mine), "v@:@"))
        class_replaceMethod(field, new, method_getImplementation(old), "v@:@");
    else
        method_exchangeImplementations(old, mine);
    NSTextField *hint = [NSTextField labelWithAttributedString:[[NSAttributedString alloc] initWithString:@"hint" attributes:nil]];
    [root addSubview:hint];
    say(@"fields %d", fields);
    hint.placeholderAttributedString = [[NSAttributedString alloc] initWithString:@"type here" attributes:nil];
    say(@"%@: %@ %@", hint.stringValue, hint.placeholderAttributedString.string, hint.placeholderString);
    hint.placeholderString = @"plain";
    say(@"%@ %d", hint.placeholderString, hint.placeholderAttributedString == nil);
    // a button that is as large as its cell, and a little more
    BigButton *b = [[BigButton alloc] initWithFrame:NSMakeRect(20, 150, 10, 10)];
    b.title = @"Big";
    [root addSubview:b];
    // a small round picture whose middle grows
    NSImage *round = [NSImage imageWithSize:NSMakeSize(21, 21) flipped:NO drawingHandler:^BOOL(NSRect r) {
        [[NSColor redColor] set];
        NSRectFill(r);
        [[NSColor blueColor] set];
        NSRectFill(NSMakeRect(10, 10, 1, 1));
        return YES;
    }];
    round.capInsets = (NSEdgeInsets){10, 10, 10, 10};
    NSImageView *wide = [[NSImageView alloc] initWithFrame:NSMakeRect(250, 100, 100, 60)];
    wide.imageScaling = 1;
    wide.image = round;
    [root addSubview:wide];
    // a picture in a layer of a view whose y goes down: upright all the same
    FromTheTop *turned = [[FromTheTop alloc] initWithFrame:NSMakeRect(250, 20, 40, 40)];
    turned.wantsLayer = YES;
    CALayer *part = [CALayer layer];
    part.frame = NSMakeRect(0, 0, 40, 40);
    part.contents = [NSImage imageWithSize:NSMakeSize(40, 40) flipped:NO drawingHandler:^BOOL(NSRect r) {
        [[NSColor redColor] set];
        NSRectFill(r);
        [[NSColor blueColor] set];
        NSRectFill(NSMakeRect(0, 0, 40, 20));
        return YES;
    }];
    [turned.layer addSublayer:part];
    [root addSubview:turned];
    say(@"big %d", b.intrinsicContentSize.width > 10 && b.intrinsicContentSize.width < 200);
    NSTextField *text = [NSTextField labelWithAttributedString:[[NSAttributedString alloc]
                         initWithString:@"some words that need more than one line" attributes:nil]];
    NSSize all = [text sizeThatFits:NSMakeSize(0, 0)], some = [text sizeThatFits:NSMakeSize(100, 1000)];
    say(@"fits %d %d", all.width > 150 && all.height < 25, some.width <= 100 && some.height > 40);
    // a label with a picture among its words
    NSTextAttachment *key = [NSTextAttachment new];
    key.image = [NSImage imageWithSize:NSMakeSize(30, 30) flipped:NO drawingHandler:^BOOL(NSRect r) {
        [[NSColor colorWithCalibratedRed:0 green:0 blue:1 alpha:1] set];
        NSRectFill(r);
        return YES;
    }];
    NSMutableAttributedString *keys = [[NSMutableAttributedString alloc] initWithString:@"" attributes:nil];
    [keys appendAttributedString:[NSAttributedString attributedStringWithAttachment:key]];
    [keys appendAttributedString:[[NSAttributedString alloc] initWithString:@" key" attributes:nil]];
    NSTextField *pressed = [NSTextField labelWithAttributedString:keys];
    say(@"wide %d", pressed.intrinsicContentSize.width > 45 && pressed.intrinsicContentSize.width < 80);
    pressed.frame = NSMakeRect(130, 20, 110, 40);
    [root addSubview:pressed];
    // a table that shows what is selected in a way of its own
    NSTableView *table = [[NSTableView alloc] initWithFrame:NSMakeRect(250, 200, 100, 40)];
    [table addTableColumn:column(@"one", 90)];
    table.selectionHighlightStyle = -1;
    table.dataSource = (id)self;
    table.delegate = (id)self;
    [root addSubview:table];
    [table selectRowIndexes:[NSIndexSet indexSetWithIndex:0] byExtendingSelection:NO];
    say(@"selected %ld", table.selectedRow);
    [table reloadData];             // the same row is another one now
    [table selectRowIndexes:[NSIndexSet indexSetWithIndex:0] byExtendingSelection:NO];
    say(@"reloaded %ld told %d kind %d", table.selectedRow, picks, [(id)@"x" isNSString__] && ![(id)@"x" isNSArray__]);
    [table selectRowIndexes:[NSIndexSet indexSetWithIndex:0] byExtendingSelection:NO];
    say(@"again %d", picks);
    // work that comes back until it is called off
    static int rounds;
    NSBackgroundActivityScheduler *work = [[objc_getClass("NSBackgroundActivityScheduler") alloc] initWithIdentifier:@"org.example.work"];
    work.interval = 0.2;
    work.repeats = YES;
    [work scheduleWithBlock:^(void (^done)(NSInteger)) {
        done(1);
        if (++rounds == 3) {
            say(@"%@ every %.1f s: 3 times", work.identifier, work.interval);
            [work invalidate];
        }
    }];
}
@end

// ---------------------------------------------------------------- the main thread waits for what other threads are told
@interface NSFileHandle : NSObject
@property (copy) void (^readabilityHandler)(NSFileHandle *);
- (NSData *)availableData;
@end
@interface NSPipe : NSObject
+ (NSPipe *)pipe;
@property (readonly) NSFileHandle *fileHandleForReading;
@end
@interface NSTask (Ends)
@property (strong) id standardOutput;
@property (copy) void (^terminationHandler)(NSTask *);
@property (readonly) int terminationStatus;
@end
@interface NSThread : NSObject
+ (BOOL)isMainThread;
@end
extern id dispatch_group_create(void), dispatch_get_global_queue(long, unsigned long), dispatch_semaphore_create(long);
extern void dispatch_group_enter(id), dispatch_group_leave(id), dispatch_after(unsigned long long, id, void (^)(void));
extern long dispatch_group_wait(id, unsigned long long), dispatch_semaphore_wait(id, unsigned long long), dispatch_semaphore_signal(id);
extern unsigned long long dispatch_time(unsigned long long, long long);
@interface Waiting : NSObject @end
@implementation Waiting
- (void)start { [self performSelector:@selector(go) withObject:nil afterDelay:0.05]; }     // (from the run loop)
- (void)go {
    id group = dispatch_group_create();
    NSTask *task = [NSTask new];
    NSPipe *pipe = [NSPipe pipe];
    task.launchPath = @"/bin/echo";
    task.arguments = @[@"hello"];
    task.standardOutput = pipe;
    __block unsigned long got = 0;
    __block int mains = 0;
    dispatch_group_enter(group);
    pipe.fileHandleForReading.readabilityHandler = ^(NSFileHandle *h) {
        NSData *d = [h availableData];
        mains += [NSThread isMainThread];
        got += d.length;
        if (!d.length) { h.readabilityHandler = nil; dispatch_group_leave(group); }
    };
    dispatch_group_enter(group);
    task.terminationHandler = ^(NSTask *t) { mains += [NSThread isMainThread]; dispatch_group_leave(group); };
    [task launch];
    long late = dispatch_group_wait(group, dispatch_time(0, 20000000000LL));
    say(@"late %d got %lu status %d on the main thread %d", late != 0, got, task.terminationStatus, mains);
    id sem = dispatch_semaphore_create(0);
    dispatch_after(dispatch_time(0, 50000000LL), dispatch_get_global_queue(0, 0), ^{ dispatch_semaphore_signal(sem); });
    say(@"timer late %d", dispatch_semaphore_wait(sem, dispatch_time(0, 20000000000LL)) != 0);
}
@end

// ---------------------------------------------------------------- windows that are gone when they are closed, and some that are not
@interface NSWindow (Passing)
@property BOOL releasedWhenClosed;
@property (readonly, getter=isKeyWindow) BOOL keyWindow;
@property (readonly, getter=isVisible) BOOL visible;
- (void)close;
- (void)makeKeyWindow;
- (void)orderOut:(id)sender;
@end
@interface NSApplication (Passing)
- (NSArray *)windows;
@end
@interface Noticing : NSWindow @end                         // told that it becomes the key window, however that comes about
@implementation Noticing
- (void)makeKeyWindow {
    BOOL before = self.isKeyWindow;
    [super makeKeyWindow];
    say(@"make key: visible %d, key %d then %d", self.visible, before, self.isKeyWindow);
}
@end
@interface Passing : NSObject
@property (weak) NSWindow *known;
@property (weak) NSWindow *listed;
@property (weak) NSWindow *kept;
@property (strong) NSWindow *keeper;
@property (strong) NSMutableArray *list;
@end
static NSWindow *passing(NSString *title) {
    NSWindow *w = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 200, 100) styleMask:15 backing:2 defer:NO];
    w.title = title;
    w.releasedWhenClosed = NO;
    [w makeKeyAndOrderFront:nil];
    return w;
}
@implementation Passing
- (void)start { [self performSelector:@selector(open) withObject:nil afterDelay:0.01]; }
- (void)open {
    Noticing *only = [[Noticing alloc] initWithContentRect:NSMakeRect(0, 0, 200, 100) styleMask:15 backing:2 defer:NO];
    only.releasedWhenClosed = NO;
    for (NSWindow *w in [[NSApplication sharedApplication] windows]) [w orderOut:nil];
    [only makeKeyAndOrderFront:nil];                        // (no window at all had the keyboard before)
    [only close];
    self.known = passing(@"known");
    self.keeper = passing(@"kept");
    self.kept = self.keeper;
    self.list = [NSMutableArray arrayWithArray:@[passing(@"listed")]];
    self.listed = self.list[0];
    Noticing *own = [[Noticing alloc] initWithContentRect:NSMakeRect(0, 0, 200, 100) styleMask:15 backing:2 defer:NO];
    [own makeKeyAndOrderFront:nil];
    [own orderOut:nil];
    [own makeKeyAndOrderFront:nil];
    [own close];
    [self performSelector:@selector(shut) withObject:nil afterDelay:0.01];
}
- (void)shut {
    int n = 0;
    for (NSWindow *w in [[NSApplication sharedApplication] windows]) n += w != nil;       // (a list that is soon nobody's)
    say(@"windows %d", n);
    [self.known close];
    [self.kept close];
    [self.listed close];
    [self performSelector:@selector(look) withObject:nil afterDelay:7];
}
- (void)look { say(@"known %d kept %d listed %d", self.known != nil, self.kept != nil, self.listed != nil); }
@end

// panels as launchers have them: a list's controller says how large it would like to be, in views that are only pinned to each
// other; on a material with round corners of a picture's; with keys that a cell of the program's own draws in a label
@interface NSVisualEffectView : NSView
@property NSInteger material, blendingMode, state;
@property (strong) NSImage *maskImage;
@end
@interface NSTextAttachmentCell : NSCell
- (instancetype)initTextCell:(NSString *)text;
@end
@interface NSTextAttachment (Cells)
@property (strong) id attachmentCell;
@end
@interface NSViewController (Children)
@property NSSize preferredContentSize;
- (void)addChildViewController:(NSViewController *)c;
- (void)preferredContentSizeDidChangeForViewController:(NSViewController *)c;
@end
@interface Red : NSView @end
@implementation Red
- (void)drawRect:(NSRect)r { [[NSColor colorWithCalibratedRed:1 green:0 blue:0 alpha:1] set]; NSRectFill(self.bounds); }
@end

@interface KeyCell : NSTextAttachmentCell @end
@implementation KeyCell
- (NSRect)cellFrameForTextContainer:(NSTextContainer *)c proposedLineFragment:(NSRect)line glyphPosition:(NSPoint)p characterIndex:(NSUInteger)i {
    return NSMakeRect(0, -4, [[self stringValue] length] * 20, 20);
}
- (void)drawWithFrame:(NSRect)r inView:(NSView *)v characterIndex:(NSUInteger)i {
    [[NSColor colorWithCalibratedRed:0 green:0 blue:1 alpha:1] set];
    NSRectFill(r);
}
@end

@interface Holder : NSViewController @end
@implementation Holder
- (void)preferredContentSizeDidChangeForViewController:(NSViewController *)c {
    say(@"would like %d x %d", (int)c.preferredContentSize.width, (int)c.preferredContentSize.height);
}
@end

static void pin(NSView *v, NSView *to, double by) {
    v.translatesAutoresizingMaskIntoConstraints = NO;
    [v.leadingAnchor constraintEqualToAnchor:to.leadingAnchor constant:by].active = YES;
    [v.trailingAnchor constraintEqualToAnchor:to.trailingAnchor constant:-by].active = YES;
    [v.topAnchor constraintEqualToAnchor:to.topAnchor constant:by].active = YES;
    [v.bottomAnchor constraintEqualToAnchor:to.bottomAnchor constant:-by].active = YES;
}

@interface NSWindow (Frameless)
@property NSInteger titleVisibility;
@property BOOL titlebarAppearsTransparent;
- (void)orderFront:(id)sender;
@end
@interface Launcher : NSObject <NSApplicationDelegate> @end
@implementation Launcher { NSViewController *list; NSVisualEffectView *back; NSWindow *plain; }
- (void)start {
    plain = [[NSWindow alloc] initWithContentRect:NSMakeRect(50, 60, 70, 80) styleMask:0x8081 backing:2 defer:NO];
    plain.title = @"no frame";
    plain.titleVisibility = 1;
    plain.titlebarAppearsTransparent = YES;
    [plain orderFront:nil];
    [win makeKeyAndOrderFront:nil];
    NSView *red = [[Red alloc] initWithFrame:NSMakeRect(0, 0, 400, 300)];
    [root addSubview:red];
    back = [[NSVisualEffectView alloc] initWithFrame:NSMakeRect(0, 0, 10, 10)];
    back.material = 5;
    back.maskImage = [NSImage imageWithSize:NSMakeSize(41, 41) flipped:NO drawingHandler:^BOOL(NSRect r) {
        [[NSColor blackColor] set];
        [[NSBezierPath bezierPathWithRoundedRect:r xRadius:20 yRadius:20] fill];
        return YES;
    }];
    NSEdgeInsets caps = {20, 20, 20, 20};
    back.maskImage.capInsets = caps;
    [root addSubview:back];
    back.translatesAutoresizingMaskIntoConstraints = NO;
    [back.trailingAnchor constraintEqualToAnchor:root.trailingAnchor constant:-10].active = YES;
    [back.bottomAnchor constraintEqualToAnchor:root.bottomAnchor constant:-10].active = YES;
    Holder *holder = [Holder new];
    holder.view = back;
    list = [NSViewController new];
    list.view = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 10, 10)];
    [holder addChildViewController:list];
    [back addSubview:list.view];
    pin(list.view, back, 5);
    list.preferredContentSize = NSMakeSize(190, 90);
    NSTextAttachment *a = [NSTextAttachment new];
    a.attachmentCell = [[KeyCell alloc] initTextCell:@"ab"];
    NSTextField *keys = [NSTextField labelWithAttributedString:[NSAttributedString attributedStringWithAttachment:a]];
    say(@"key %d wide", (int)keys.intrinsicContentSize.width);
    keys.frame = NSMakeRect(20, 240, 60, 40);
    [root addSubview:keys];
    [self performSelector:@selector(look) withObject:nil afterDelay:0.3];
}
- (void)look {
    say(@"panel %d x %d", (int)back.frame.size.width, (int)back.frame.size.height);
    list.preferredContentSize = NSMakeSize(290, 190);
    list.preferredContentSize = NSMakeSize(290, 190);
    [self performSelector:@selector(again) withObject:nil afterDelay:0.3];
}
- (void)again { say(@"panel %d x %d at %d", (int)back.frame.size.width, (int)back.frame.size.height, (int)back.frame.origin.x); }
@end

extern char *getenv(const char *);
// Quick Look: a view and the panel show what the program's items are; and a view of which only the height is said, in one that moves
@protocol QLPreviewItem
@property (readonly) NSURL *previewItemURL;
@end
@interface QLPreviewView : NSView
@property (strong) id previewItem;
- (void)refreshPreviewItem;
@end
@interface QLPreviewPanel : NSWindow
+ (QLPreviewPanel *)sharedPreviewPanel;
+ (BOOL)sharedPreviewPanelExists;
@property (assign) id dataSource;
@property (readonly) id currentPreviewItem, currentController;
@property NSInteger currentPreviewItemIndex;
- (void)reloadData;
@end
@interface Previewed : NSObject <QLPreviewItem> @property (strong) NSURL *previewItemURL; @property (strong) NSString *previewItemTitle; @end
@implementation Previewed @end

@interface Previews : NSObject <NSApplicationDelegate> @end
@implementation Previews { NSArray *items; NSView *outer, *loose; NSLayoutConstraint *down; }
- (void)start {
    NSString *place = [NSString stringWithUTF8String:getenv("PREVIEWS")];
    NSMutableArray *all = [NSMutableArray array];
    for (NSString *name in @[@"blue.png", @"words.txt", @"what.unknown"]) {
        Previewed *p = [Previewed new];
        p.previewItemURL = [NSURL fileURLWithPath:[place stringByAppendingPathComponent:name]];
        p.previewItemTitle = [@"The " stringByAppendingString:name];
        [all addObject:p];
    }
    items = all;
    for (int i = 0; i < 2; i++) {
        QLPreviewView *q = [[QLPreviewView alloc] initWithFrame:NSMakeRect(0, 0, 0, 0)];           // (its size comes later)
        [root addSubview:q];
        q.previewItem = items[i];
        q.frame = NSMakeRect(10 + 190 * i, 190, 180, 100);
        NSScrollView *s = (id)q.subviews[0];
        if ([s isKindOfClass:[NSScrollView class]]) say(@"text %g of %g", s.documentView.frame.size.width, s.contentSize.width);
    }
    outer = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 100, 100)];
    loose = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 10, 10)];
    [root addSubview:outer];
    [outer addSubview:loose];
    outer.translatesAutoresizingMaskIntoConstraints = loose.translatesAutoresizingMaskIntoConstraints = NO;
    down = [outer.topAnchor constraintEqualToAnchor:root.topAnchor constant:0];
    down.active = YES;
    [outer.leadingAnchor constraintEqualToAnchor:root.leadingAnchor constant:0].active = YES;
    [outer.widthAnchor constraintEqualToConstant:50].active = YES;
    [outer.heightAnchor constraintEqualToConstant:50].active = YES;
    [loose.heightAnchor constraintEqualToConstant:50].active = YES;
    [self performSelector:@selector(move) withObject:nil afterDelay:0.2];
    [self performSelector:@selector(panel) withObject:nil afterDelay:0.5];
}
- (void)move { down.constant = 56; }
- (void)panel {
    say(@"loose at %d, %d high", (int)loose.frame.origin.y, (int)loose.frame.size.height);
    say(@"exists %d", [QLPreviewPanel sharedPreviewPanelExists]);
    QLPreviewPanel *p = [QLPreviewPanel sharedPreviewPanel];
    [p makeKeyAndOrderFront:nil];
    say(@"exists %d, controlled by us %d, %@", [QLPreviewPanel sharedPreviewPanelExists], p.currentController == self, p.title);
    p.currentPreviewItemIndex = 2;
    say(@"%@ %d", p.title, p.currentPreviewItem == items[2]);
    [p close];
}
- (BOOL)acceptsPreviewPanelControl:(QLPreviewPanel *)p { return YES; }
- (void)beginPreviewPanelControl:(QLPreviewPanel *)p { say(@"begins"); p.dataSource = self; }
- (void)endPreviewPanelControl:(QLPreviewPanel *)p { say(@"ends"); }
- (NSInteger)numberOfPreviewItemsInPreviewPanel:(QLPreviewPanel *)p { return items.count; }
- (id)previewPanel:(QLPreviewPanel *)p previewItemAtIndex:(NSInteger)i { return items[i]; }
@end

// apps in /Applications, and what Spotlight and Launch Services know of them; files in a folder
typedef struct __MDQuery *MDQueryRef;
typedef struct __MDItem *MDItemRef;
extern MDQueryRef MDQueryCreate(void *a, NSString *query, NSArray *values, NSArray *order);
extern void MDQuerySetSearchScope(MDQueryRef q, NSArray *scopes, unsigned options);
extern unsigned char MDQueryExecute(MDQueryRef q, unsigned long options);
extern long MDQueryGetResultCount(MDQueryRef q);
extern MDItemRef MDQueryGetResultAtIndex(MDQueryRef q, long i);
extern MDItemRef MDItemCreate(void *a, NSString *path);
extern id MDItemCopyAttribute(MDItemRef i, NSString *name);
extern NSString *const kMDItemContentType, *const kMDItemFSSize, *const kMDItemCFBundleIdentifier, *const kMDItemDisplayName;
extern NSString *const kMDQueryDidFinishNotification;
extern NSString *const NSMetadataQueryDidFinishGatheringNotification, *const NSMetadataItemFSNameKey;
@interface NSMetadataItem : NSObject
- (id)valueForAttribute:(NSString *)name;
@end
@interface NSMetadataQuery : NSObject
@property (copy) NSPredicate *predicate;
@property (copy) NSArray *searchScopes;
@property (readonly) NSUInteger resultCount;
- (BOOL)startQuery;
- (id)resultAtIndex:(NSUInteger)i;
@end
@interface NSFileManager : NSObject
+ (NSFileManager *)defaultManager;
- (NSArray *)contentsOfDirectoryAtPath:(NSString *)p error:(NSError **)e;
- (BOOL)fileExistsAtPath:(NSString *)p;
@end
@interface NSWorkspace : NSObject
+ (NSWorkspace *)sharedWorkspace;
- (NSURL *)URLForApplicationWithBundleIdentifier:(NSString *)i;
- (NSString *)fullPathForApplication:(NSString *)n;
- (BOOL)launchApplication:(NSString *)n;
- (BOOL)openURL:(NSURL *)u;
- (void)openApplicationAtURL:(NSURL *)u configuration:(id)c completionHandler:(void (^)(id, NSError *))done;
@end

@interface Finds : NSObject <NSApplicationDelegate> @end
@implementation Finds { MDQueryRef later; NSMetadataQuery *query; }
static MDQueryRef sought(NSString *text, NSString *scope) {
    MDQueryRef q = MDQueryCreate(NULL, text, nil, @[@"kMDItemDisplayName"]);
    if (!q) return NULL;
    MDQuerySetSearchScope(q, @[scope], 0);
    return q;
}
static NSString *names(MDQueryRef q) {
    NSMutableArray *all = [NSMutableArray array];
    for (long i = 0; i < MDQueryGetResultCount(q); i++) [all addObject:MDItemCopyAttribute(MDQueryGetResultAtIndex(q, i), kMDItemDisplayName)];
    return joined(all);
}
- (void)start {
    NSFileManager *files = [NSFileManager defaultManager];
    NSString *folder = [NSString stringWithUTF8String:getenv("FINDS")];
    say(@"%@", joined([files contentsOfDirectoryAtPath:@"/Applications" error:NULL]));
    say(@"inside: %d", [files fileExistsAtPath:@"/Applications/Second One.app/Contents/Info.plist"]);
    NSWorkspace *shared = [NSWorkspace sharedWorkspace];
    say(@"%@ %@", [shared URLForApplicationWithBundleIdentifier:@"org.example.first"].path, [shared fullPathForApplication:@"Second One"]);
    say(@"none: %d", [shared URLForApplicationWithBundleIdentifier:@"org.example.none"] == nil);
    [shared openApplicationAtURL:[NSURL fileURLWithPath:@"/Applications/First.app"] configuration:nil completionHandler:^(id app, NSError *e) { say(@"opened"); }];
    [shared openURL:[NSURL fileURLWithPath:@"/Applications/Second One.app"]];
    [shared launchApplication:@"First"];
    [shared openURL:[NSURL fileURLWithPath:[folder stringByAppendingPathComponent:@"a b.txt"]]];
    [shared openURL:[NSURL URLWithString:@"https://example.org/a%20b"]];
    NSArray *queries = @[@"kMDItemContentType = com.apple.application-bundle", @"kMDItemDisplayName = \"sec*\"cd", @"kMDItemDisplayName == '*one'cdw && !(kMDItemFSName = *x*)",
                         @"kMDItemContentTypeTree = public.item || kMDItemCFBundleIdentifier = 'org.example.f*'"];
    for (NSString *text in queries) {
        MDQueryRef q = sought(text, @"/Applications");
        MDQueryExecute(q, 1);
        say(@"%@", names(q));
    }
    for (NSString *text in @[@"kMDItemFSSize > 100", @"InRange(kMDItemFSSize, 1, 100)", @"kMDItemContentTypeTree = 'public.text'", @"kMDItemFSContentChangeDate > $time.today(-2)",
                             @"kMDItemFSName = \"UBER*\"cd"]) {
        MDQueryRef q = sought(text, folder);
        MDQueryExecute(q, 1);
        say(@"%@", names(q));
    }
    say(@"nonsense: %d", sought(@"kMDItemFSName = ", folder) == NULL);
    MDItemRef one = MDItemCreate(NULL, [folder stringByAppendingPathComponent:@"deep/long.txt"]);
    say(@"%@ %@", MDItemCopyAttribute(one, kMDItemContentType), MDItemCopyAttribute(one, kMDItemFSSize));
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(done:) name:kMDQueryDidFinishNotification object:nil];
    later = sought(@"kMDItemCFBundleIdentifier = *", @"/Applications");
    say(@"starts %d %ld", MDQueryExecute(later, 4), MDQueryGetResultCount(later));
}
- (void)done:(NSNotification *)n {
    say(@"%@", names(later));
    query = [NSMetadataQuery new];
    query.predicate = [NSPredicate predicateWithFormat:@"kMDItemFSName ENDSWITH '.txt'"];
    query.searchScopes = @[[NSString stringWithUTF8String:getenv("FINDS")]];
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(gathered:) name:NSMetadataQueryDidFinishGatheringNotification object:query];
    [query startQuery];
}
- (void)gathered:(NSNotification *)n {
    say(@"%d %@", (int)query.resultCount, [[query resultAtIndex:0] valueForAttribute:NSMetadataItemFSNameKey]);
}
@end

/* the light and the dark look: colours, pictures and views that go with the program, a window or a view of its own */
extern NSString *const NSAppearanceNameAqua, *const NSAppearanceNameDarkAqua, *const NSAppearanceNameVibrantDark;
@interface NSAppearance : NSObject
+ (NSAppearance *)appearanceNamed:(NSString *)name;
+ (NSAppearance *)currentDrawingAppearance;
- (NSString *)name;
- (NSString *)bestMatchFromAppearancesWithNames:(NSArray *)names;
- (void)performAsCurrentDrawingAppearance:(void (^)(void))block;
@end
@interface NSObject (Looks)
- (void)setAppearance:(NSAppearance *)look;
- (NSAppearance *)appearance;
- (NSAppearance *)effectiveAppearance;
+ (NSColor *)colorWithName:(NSString *)name dynamicProvider:(NSColor *(^)(NSAppearance *))block;
+ (NSData *)dataWithBytes:(const void *)b length:(NSUInteger)n;
+ (NSTextField *)wrappingLabelWithString:(NSString *)s;
- (NSSize)fittingSize;
+ (NSImage *)imageWithSize:(NSSize)size flipped:(BOOL)f drawingHandler:(BOOL (^)(NSRect))block;
- (void)addObserver:(id)o forKeyPath:(NSString *)k options:(unsigned long)n context:(void *)c;
@end
@interface NSColor (Looks)
+ (NSColor *)textBackgroundColor;
+ (NSColor *)textColor;
+ (NSColor *)windowBackgroundColor;
+ (NSColor *)colorWithSRGBRed:(CGFloat)r green:(CGFloat)g blue:(CGFloat)b alpha:(CGFloat)a;
+ (NSColor *)colorWithCGColor:(CGColorRef)c;
- (NSColor *)colorWithAlphaComponent:(CGFloat)a;
- (CGColorRef)CGColor;
@end
static NSString *look(id of) { return [[of effectiveAppearance].name isEqualToString:NSAppearanceNameDarkAqua] ? @"dark" : @"light"; }
@interface Shown : NSView @property (strong) NSColor *own; @end
@implementation Shown
- (void)drawRect:(NSRect)r {
    [[NSColor textBackgroundColor] setFill];
    NSRectFill(self.bounds);
    [self.own setFill];
    NSRectFill(NSMakeRect(0, 0, 20, 20));
    [[[NSColor textColor] colorWithAlphaComponent:1] setFill];
    NSRectFill(NSMakeRect(20, 0, 20, 20));
}
- (void)viewDidChangeEffectiveAppearance {
    say(@"%@ now %@ drawing %@", self.identifier, look(self), [[NSAppearance currentDrawingAppearance].name isEqualToString:NSAppearanceNameAqua] ? @"light" : @"dark");
}
@end
@interface Looks : NSObject <NSApplicationDelegate> @end
@implementation Looks { Shown *plain, *kept; }
static NSString *shade(NSColor *c) { return [NSString stringWithFormat:@"%.2f", c.redComponent]; }
- (void)start {
    NSColor *own = [NSColor colorWithName:nil dynamicProvider:^NSColor *(NSAppearance *a) {
        return [[a bestMatchFromAppearancesWithNames:@[NSAppearanceNameAqua, NSAppearanceNameDarkAqua]] isEqualToString:NSAppearanceNameDarkAqua] ?
            [NSColor colorWithSRGBRed:0 green:1 blue:0 alpha:1] : [NSColor colorWithSRGBRed:1 green:0 blue:0 alpha:1]; }];
    plain = [[Shown alloc] initWithFrame:NSMakeRect(0, 200, 60, 40)];
    kept = [[Shown alloc] initWithFrame:NSMakeRect(100, 200, 60, 40)];
    plain.identifier = @"plain"; kept.identifier = @"kept";
    plain.own = kept.own = own;
    [root addSubview:plain];
    [root addSubview:kept];
    NSImageView *drawn = [[NSImageView alloc] initWithFrame:NSMakeRect(200, 200, 40, 40)];
    drawn.image = (id)[(id)objc_getClass("NSImage") imageWithSize:NSMakeSize(40, 40) flipped:NO drawingHandler:^BOOL(NSRect r) {
        [own setFill]; NSRectFill(r); return YES; }];
    [root addSubview:drawn];
    int y = 160;
    for (NSString *title in @[@"Dark", @"Mine", @"System"]) {
        NSButton *b = [NSButton buttonWithTitle:title target:self action:@selector(press:)];
        b.frame = NSMakeRect(20, y -= 40, 100, 30);
        [root addSubview:b];
    }
    NSButton *check = [NSButton checkboxWithTitle:@"Check" target:nil action:0];
    check.frame = NSMakeRect(200, 120, 100, 20);
    [root addSubview:check];
    NSTextField *words = [NSTextField labelWithString:@"Words"];
    words.frame = NSMakeRect(200, 80, 100, 20);
    [root addSubview:words];
    NSTextField *field = [[NSTextField alloc] initWithFrame:NSMakeRect(200, 40, 100, 22)];
    field.stringValue = @"Field";
    [root addSubview:field];
    [(id)NSApp addObserver:self forKeyPath:@"effectiveAppearance" options:0 context:NULL];
    say(@"%@ %@ %d", look(NSApp), look(plain), [(id)NSApp appearance] == nil);
    // how large a view would be: as wide as it says itself, and as high as its words are then
    NSTextField *lines = [NSTextField wrappingLabelWithString:@"many words that do not fit into one line of a hundred points"];
    lines.translatesAutoresizingMaskIntoConstraints = NO;
    NSSize one = [(id)lines fittingSize];
    [lines.widthAnchor constraintEqualToConstant:100].active = YES;
    NSSize many = [(id)lines fittingSize];
    say(@"fits %d %d %d", one.width > 200, many.width >= 100 && many.width < 106, many.height > 2.5 * one.height);
    // the system's colours keep their names in rich text
    const char *rtf = "{\\rtf1\\ansi{\\colortbl;\\red0\\green0\\blue0;\\red0\\green0\\blue0;}"
        "{\\*\\expandedcolortbl;;\\cssrgb\\c0\\c0\\c0\\cname textColor;}\\cf1 one\\cf2 two}";
    NSAttributedString *text = [[NSAttributedString alloc] initWithRTF:[NSData dataWithBytes:rtf length:strlen(rtf)] documentAttributes:0];
    for (int i = 0; i < 2; i++) {
        NSColor *c1 = [text attribute:NSForegroundColorAttributeName atIndex:0 effectiveRange:0], *c2 = [text attribute:NSForegroundColorAttributeName atIndex:4 effectiveRange:0];
        say(@"%@ %d %d", text.string, [c1 isEqual:[NSColor textColor]], [c2 isEqual:[NSColor textColor]]);
        text = [[NSAttributedString alloc] initWithRTF:[text RTFFromRange:NSMakeRange(0, 6) documentAttributes:0] documentAttributes:0];
    }
}
- (void)observeValueForKeyPath:(NSString *)path ofObject:(id)o change:(NSDictionary *)c context:(void *)x { say(@"observed %@", look(o)); }
- (void)press:(NSButton *)b {
    if ([b.title isEqualToString:@"Dark"]) {
        CGColorRef before = [[NSColor textColor] CGColor];
        [(id)NSApp setAppearance:[NSAppearance appearanceNamed:NSAppearanceNameDarkAqua]];
        say(@"%@ %@ %@", shade([NSColor textColor]), shade([NSColor windowBackgroundColor]), shade([NSColor colorWithCGColor:before]));
        [[NSAppearance appearanceNamed:NSAppearanceNameAqua] performAsCurrentDrawingAppearance:^{ say(@"inside %@", shade([NSColor textColor])); }];
        say(@"best %d %d", [[[NSAppearance appearanceNamed:NSAppearanceNameVibrantDark] bestMatchFromAppearancesWithNames:@[NSAppearanceNameAqua, NSAppearanceNameDarkAqua]] isEqualToString:NSAppearanceNameDarkAqua],
            [[(id)NSApp effectiveAppearance] bestMatchFromAppearancesWithNames:@[@"other"]] == nil);
    } else if ([b.title isEqualToString:@"Mine"]) {
        [(id)kept setAppearance:[NSAppearance appearanceNamed:NSAppearanceNameAqua]];
        say(@"%@ %@", look(plain), look(kept));
    } else {
        [(id)NSApp setAppearance:nil];
        say(@"%@", look(win));
    }
}
@end

// ----------------------------------------------------------------------- another program in front: who it is, and keys for it
@interface NSRunningApplication : NSObject
@property (readonly) NSString *localizedName, *bundleIdentifier;
@property (readonly) NSURL *executableURL;
@property (readonly) int processIdentifier;
@property (readonly) NSImage *icon;
+ (instancetype)currentApplication;
+ (instancetype)runningApplicationWithProcessIdentifier:(int)pid;
- (BOOL)terminate;
@end
@interface NSWorkspace (Front)
- (NSRunningApplication *)frontmostApplication;
@end
extern void CFRelease(const void *);
extern void *CGEventCreateKeyboardEvent(void *source, unsigned short code, BOOL down);
extern void CGEventSetFlags(void *event, unsigned long long flags);
extern void CGEventKeyboardSetUnicodeString(void *event, unsigned long n, const unsigned short *text);
extern void CGEventPost(unsigned tap, void *event);
@interface Elsewhere : NSObject <NSApplicationDelegate> @end
@implementation Elsewhere { NSWindow *panel; }
- (void)start { [self performSelector:@selector(look) withObject:nil afterDelay:1]; }
- (void)who:(NSString *)when {
    NSRunningApplication *front = [[NSWorkspace sharedWorkspace] frontmostApplication];
    BOOL own = front.processIdentifier == [NSRunningApplication currentApplication].processIdentifier;
    say(@"%@: %@", when, own ? @"this one" : front.localizedName);
    if (own) return;
    say(@"%@ %@ %d %d %d", front.bundleIdentifier, front.executableURL.lastPathComponent, front.icon != nil, [front terminate],
        [NSRunningApplication runningApplicationWithProcessIdentifier:front.processIdentifier] == front);
}
- (void)press:(int)code with:(unsigned long long)flags text:(NSString *)text {
    for (int down = 1; down >= 0; down--) {
        void *e = CGEventCreateKeyboardEvent(0, code, down);
        CGEventSetFlags(e, flags);
        unsigned short c = text ? text.UTF8String[0] : 0;
        if (text) CGEventKeyboardSetUnicodeString(e, 1, &c);
        CGEventPost(0, e);
        CFRelease(e);
    }
}
- (void)about:(id)sender { say(@"about, here"); }
- (void)look {
    [self who:@"window"];
    [self press:34 with:1 << 20 text:nil];                  // Command-I: this program's own, as long as it has the keyboard
    panel = [[objc_getClass("NSPanel") alloc] initWithContentRect:NSMakeRect(0, 0, 50, 50) styleMask:0x81 backing:2 defer:NO];
    [panel makeKeyAndOrderFront:nil];
    [self who:@"panel"];
    [self performSelector:@selector(leave) withObject:nil afterDelay:0.3];
}
- (void)leave {
    [(id)panel orderOut:nil];
    [(id)win orderOut:nil];
    [self who:@"nothing"];
    [self press:9 with:1 << 20 | 1 << 17 text:nil];
    [self press:0 with:0 text:@"e"];
}
@end

// ---------------------------------------------------------------- tops: a cell of its own in a field, whose coordinates begin at the top
@interface NSViewController (Loaded)
@property (readonly, getter=isViewLoaded) BOOL viewLoaded;
@end
@interface NSView (Flipped)
- (BOOL)isFlipped;
- (void)setBezeled:(BOOL)f;
- (void)setBordered:(BOOL)f;
@end
@interface Early : NSViewController @end
@implementation Early
- (void)loadView {                                                      /* (what is made there asks, not to begin again) */
    say(@"loaded while it is made: %d", self.isViewLoaded);
    self.view = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 10, 10)];
    say(@"with a view: %d", self.isViewLoaded);
}
@end
@interface TopCell : NSTextFieldCell @end
@implementation TopCell
- (void)drawInteriorWithFrame:(NSRect)r inView:(NSView *)v {
    [[NSColor colorWithCalibratedRed:1 green:0 blue:0 alpha:1] set];
    NSRectFill(NSMakeRect(0, 0, r.size.width, 6));
}
@end
@interface TopField : NSTextField @end
@implementation TopField
+ (Class)cellClass { return [TopCell class]; }
@end
@interface Tops : NSObject @end
@implementation Tops { Early *early; }
- (void)start {
    early = [Early new];
    [early view];
    TopField *f = [[TopField alloc] initWithFrame:NSMakeRect(20, 100, 200, 40)];
    [root addSubview:f];
    NSTextField *plain = [[NSTextField alloc] initWithFrame:NSMakeRect(20, 40, 200, 30)];
    plain.stringValue = @"HHHHHHHH";
    [plain setBezeled:NO];
    [plain setBordered:NO];
    [root addSubview:plain];
    say(@"from the top: %d %d %d", f.isFlipped, [NSButton new].isFlipped, [NSView new].isFlipped);
}
@end

// ---------------------------------------------------------------- movie: a recording's facts, its time, its end, its pictures
typedef struct { long long value; int scale; unsigned flags; long long epoch; } CMTime;
extern CMTime CMTimeMake(long long, int);
extern double CMTimeGetSeconds(CMTime);
extern NSString *const AVPlayerItemDidPlayToEndTimeNotification;
@interface Asset : NSObject
+ (instancetype)assetWithURL:(id)u;
- (NSArray *)tracks;
- (CMTime)duration;
- (BOOL)isPlayable;
@end
@interface Part : NSObject
- (NSString *)mediaType;
- (NSSize)naturalSize;
- (float)nominalFrameRate;
@end
@interface Entry : NSObject
+ (instancetype)playerItemWithAsset:(id)a;
- (NSInteger)status;
- (id)error;
@end
@interface Player : NSObject
+ (instancetype)playerWithPlayerItem:(id)i;
+ (instancetype)queuePlayerWithItems:(id)i;
- (CMTime)currentTime;
- (NSInteger)timeControlStatus;
- (float)rate;
- (void)play;
- (void)seekToTime:(CMTime)t;
- (id)addPeriodicTimeObserverForInterval:(CMTime)i queue:(id)q usingBlock:(void (^)(CMTime))b;
@end
@interface NSObject (Movies)
+ (id)playerLayerWithPlayer:(id)p;
+ (id)playerLooperWithPlayer:(id)p templateItem:(id)i;
+ (id)assetImageGeneratorWithAsset:(id)a;
- (CGImageRef)copyCGImageAtTime:(CMTime)t actualTime:(CMTime *)a error:(id *)e;
- (void)setPlayer:(id)p;
- (NSInteger)loopCount;
- (BOOL)isReadyForDisplay;
@end
extern size_t CGImageGetWidth(CGImageRef);
@interface Movie : NSObject @end
@implementation Movie { Player *player, *queue; Entry *item; id layer, looper; int ends; }
- (void)start {
    Asset *asset = [objc_getClass("AVAsset") assetWithURL:[NSURL fileURLWithPath:@"movie.mp4"]];
    for (Part *t in [asset tracks]) say(@"track %@ %gx%g %g", [t mediaType], [t naturalSize].width, [t naturalSize].height, (double)[t nominalFrameRate]);
    CMTime d = [asset duration];
    say(@"asset %d %.2f", [asset isPlayable], CMTimeGetSeconds(d));
    id pictures = [objc_getClass("AVAssetImageGenerator") assetImageGeneratorWithAsset:asset];
    CGImageRef still = [pictures copyCGImageAtTime:CMTimeMake(9, 10) actualTime:0 error:0];
    if (still) say(@"still %d", (int)CGImageGetWidth(still));
    item = [objc_getClass("AVPlayerItem") playerItemWithAsset:asset];
    player = [objc_getClass("AVPlayer") playerWithPlayerItem:item];
    layer = [objc_getClass("AVPlayerLayer") playerLayerWithPlayer:player];
    root.wantsLayer = YES;
    [layer setFrame:NSMakeRect(20, 100, 160, 180)];
    [root.layer addSublayer:layer];
    NSView *view = [[objc_getClass("AVPlayerView") alloc] initWithFrame:NSMakeRect(200, 100, 160, 120)];
    [view setPlayer:player];
    [root addSubview:view];
    for (NSString *key in @[@"rate", @"timeControlStatus"]) [player addObserver:self forKeyPath:key options:1 context:0];
    [item addObserver:self forKeyPath:@"status" options:1 context:0];
    [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(ended:) name:AVPlayerItemDidPlayToEndTimeNotification object:item];
    __block int told = 0;
    [player addPeriodicTimeObserverForInterval:CMTimeMake(1, 4) queue:nil usingBlock:^(CMTime t) { if (told++ < 9) say(@"at %.2f", CMTimeGetSeconds(t)); }];
    [player play];
    say(@"before: %d %d", (int)[item status], (int)[player timeControlStatus]);

    Entry *none = [objc_getClass("AVPlayerItem") playerItemWithAsset:[objc_getClass("AVAsset") assetWithURL:[NSURL fileURLWithPath:@"none.mp4"]]];
    [none addObserver:self forKeyPath:@"status" options:1 context:0];
    [(Player *)[objc_getClass("AVPlayer") playerWithPlayerItem:none] play];
    queue = [objc_getClass("AVQueuePlayer") queuePlayerWithItems:@[]];
    looper = [objc_getClass("AVPlayerLooper") playerLooperWithPlayer:queue templateItem:[objc_getClass("AVPlayerItem") playerItemWithAsset:asset]];
    [queue play];
}
- (void)observeValueForKeyPath:(NSString *)key ofObject:(id)o change:(NSDictionary *)c context:(void *)x {
    say(@"%@ %@%@", key, c[@"new"], [key isEqualToString:@"status"] && [o error] ? @" with an error" : @"");
}
- (void)ended:(NSNotification *)n {
    say(@"ended %d at %.2f, rate %g", n.object == item, CMTimeGetSeconds([player currentTime]), (double)[player rate]);
    if (ends++) return;
    [player seekToTime:CMTimeMake(7, 10)];
    [player play];
}
- (void)about:(id)x { say(@"now %.2f, looped %d, shows %d", CMTimeGetSeconds([player currentTime]), [looper loopCount] >= 2, [layer isReadyForDisplay]); }
- (void)copy:(id)x { [player seekToTime:CMTimeMake(2, 10)]; }
- (void)paste:(id)x { [player seekToTime:CMTimeMake(9, 10)]; }
@end

// ---------------------------------------------------------------- parcels: pictures and colours in the asset catalog of another bundle
@interface NSBundle : NSObject
+ (NSBundle *)bundleWithPath:(NSString *)p;
- (NSImage *)imageForResource:(NSString *)n;
@end
@interface NSColor (Parcels)
+ (NSColor *)colorNamed:(NSString *)n bundle:(NSBundle *)b;
- (void)getRed:(CGFloat *)r green:(CGFloat *)g blue:(CGFloat *)b alpha:(CGFloat *)a;
@end
@interface NSFileManager (Parcels)
- (NSURL *)containerURLForSecurityApplicationGroupIdentifier:(NSString *)g;
@end
@interface NSObject (Parcels)
+ (id)configuration;
- (id)environment;
- (NSArray *)arguments;
@end
@interface NSString (Parcels)
- (BOOL)hasSuffix:(NSString *)s;
@end
@interface Parcels : NSObject @end
@implementation Parcels
- (void)start {
    CGFloat x = 20;
    for (NSString *name in @[@"one", @"two"]) {
        NSBundle *b = [NSBundle bundleWithPath:[[NSString stringWithUTF8String:getenv("PARCELS")] stringByAppendingPathComponent:[name stringByAppendingString:@".bundle"]]];
        NSImage *image = [b imageForResource:@"sign"];
        CGFloat r = -1, g = -1, bl = -1, a = -1;
        [[NSColor colorNamed:@"tint" bundle:b] getRed:&r green:&g blue:&bl alpha:&a];
        say(@"%@ %gx%g %g %g %g", name, image.size.width, image.size.height, (double)r, (double)g, (double)bl);
        NSImageView *v = [[NSImageView alloc] initWithFrame:NSMakeRect(x, 100, 40, 40)];
        v.image = image;
        [root addSubview:v];
        x += 60;
    }
    say(@"in the program itself: %d", [NSColor colorNamed:@"tint" bundle:nil] != nil);
    NSString *shared = [[NSFileManager defaultManager] containerURLForSecurityApplicationGroupIdentifier:@"group.example"].path;
    say(@"shared: %d %d", [shared hasSuffix:@"/Library/Group Containers/group.example"], [[NSFileManager defaultManager] fileExistsAtPath:shared]);
    id how = [objc_getClass("NSWorkspaceOpenConfiguration") configuration];
    say(@"to open with: %d %d", (int)[(NSArray *)[how environment] count], (int)[how arguments].count);
}
@end

// ------------------------------------------------------------- panes of glass (macOS 26)
@interface NSGlassEffectView : NSView
@property (strong) NSView *contentView;
@property CGFloat cornerRadius;
@property (copy) NSColor *tintColor;
@property NSInteger style;
@end
@interface NSWindow (Glass)
- (void)layoutIfNeeded;
@end
static NSString *box(NSRect r) { return [NSString stringWithFormat:@"%g %g %gx%g", r.origin.x, r.origin.y, r.size.width, r.size.height]; }
@interface Glass : NSObject @end
@implementation Glass
- (void)start {
    Class Pane = NSClassFromString(@"NSGlassEffectView");
    NSGlassEffectView *pane = [[Pane alloc] initWithFrame:NSMakeRect(20, 150, 120, 60)];     // (its content has the pane's size)
    pane.cornerRadius = 16;
    pane.tintColor = [NSColor colorWithSRGBRed:0 green:0.4 blue:1 alpha:1];
    NSView *b = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 5, 5)];
    pane.contentView = b;
    [root addSubview:pane];
    NSGlassEffectView *around = [[Pane alloc] init];                                          // (this one that of its content)
    NSView *inner = [[NSView alloc] init];
    around.translatesAutoresizingMaskIntoConstraints = NO;
    around.contentView = inner;
    [root addSubview:around];
    [NSLayoutConstraint activateConstraints:@[
        [inner.widthAnchor constraintEqualToConstant:90], [inner.heightAnchor constraintEqualToConstant:40],
        [around.leadingAnchor constraintEqualToAnchor:root.leadingAnchor constant:200], [around.topAnchor constraintEqualToAnchor:root.topAnchor constant:30]]];
    [win layoutIfNeeded];
    say(@"inside: %@", box(b.frame));
    say(@"around: %@ %d", box(around.frame), around.contentView == inner);
    around.contentView = nil;
    say(@"empty: %d %d", (int)around.subviews.count, inner.superview == nil);
    say(@"%g %d %d", (double)pane.cornerRadius, (int)pane.style, pane.window == win);
    [pane setHidden:NO];
}
@end

int main(int argc, const char **argv) {
    NSApplication *app = [NSApplication sharedApplication];
    char name[32] = {0};
    strncpy(name, argc > 1 ? argv[1] : "fields", 31);
    if (name[0] >= 'a') name[0] -= 32;
    win = [[NSWindow alloc] initWithContentRect:NSMakeRect(100, 100, 400, 300) styleMask:15
                                        backing:NSBackingStoreBuffered defer:NO];
    win.title = [NSString stringWithUTF8String:name];
    root = win.contentView;
    id test = [objc_getClass(name) new];
    app.delegate = test;
    NSMenu *bar = [[NSMenu alloc] initWithTitle:@""], *menu = [[NSMenu alloc] initWithTitle:@"App"];
    NSMenuItem *top = [[NSMenuItem alloc] initWithTitle:@"App" action:0 keyEquivalent:@""];
    [menu addItemWithTitle:@"About" action:@selector(about:) keyEquivalent:@"i"];
    [menu addItemWithTitle:@"Copy" action:@selector(copy:) keyEquivalent:@"c"];
    [menu addItemWithTitle:@"Paste" action:@selector(paste:) keyEquivalent:@"v"];
    [menu addItemWithTitle:@"Cut" action:@selector(cut:) keyEquivalent:@"x"];
    [menu addItemWithTitle:@"Undo" action:@selector(undo:) keyEquivalent:@"z"];
    [menu addItemWithTitle:@"Redo" action:@selector(redo:) keyEquivalent:@"Z"];
    top.submenu = menu;
    [bar addItem:top];
    app.mainMenu = bar;
    [test start];
    [win makeKeyAndOrderFront:nil];
    [app run];
    return 0;
}
