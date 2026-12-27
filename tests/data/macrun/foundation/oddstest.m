/* Many small things bigger programs need: copies, terminfo, processes, glob, media times, pixel buffers, text clusters. */
#import "FoundationMini.h"
typedef __SIZE_TYPE__ size_t;
extern int printf(const char *, ...);
extern int strcmp(const char *, const char *);
extern int getpid(void), getppid(void);
extern int snprintf(char *, size_t, const char *, ...);

@interface NSObject (Odds)
+ (id)allocWithZone:(void *)z;
- (void)setObject:(id)o forKey:(id)k;
- (id)copy;
- (BOOL)isKindOfClass:(Class)c;
+ (id)setWithObject:(id)o;
+ (id)setWithObjects:(id)o, ...;
- (BOOL)containsObject:(id)o;
- (NSUInteger)indexOfObject:(id)o;
+ (id)JSONObjectWithData:(id)d options:(NSUInteger)o error:(id *)e;
- (id)dataUsingEncoding:(NSUInteger)e;
- (id)propertyList;
- (NSUInteger)count;
- (id)description;
- (id)objectForKey:(id)k;
@end
@interface NSArray (Odds)
+ (id)arrayWithObjects:(const id *)o count:(NSUInteger)n;
@end
/* ---- a class whose copies differ from it */
@interface Item : NSObject { @public int dot; }
@end
@implementation Item
- (id)copyWithZone:(void *)z { Item *c = [Item new]; c->dot = dot; return c; }
- (NSUInteger)hash { return 7; }                                  /* as weak as can be */
- (BOOL)isEqual:(id)o { return [(NSObject *)o isKindOfClass:[Item class]] && ((Item *)o)->dot == dot; }
@end
/* a dictionary class of the program's with variables of its own, and a class that makes its objects through super */
@interface NSMutableDictionary (Odds)
- (id)init;
@end
@interface Safe : NSMutableDictionary { id store; int count; }
@end
@implementation Safe
- (id)init { if ((self = [super init])) { store = [NSMutableDictionary new]; count = 0; } return self; }
- (void)setObject:(id)o forKey:(id)k { count++; [(NSMutableDictionary *)store setObject:o forKey:k]; }
- (id)objectForKey:(id)k { return [store objectForKey:k]; }
- (NSUInteger)count { return [store count]; }
- (int)changes { return count; }
@end
/* structures by the names of properties */
typedef struct CGPoint { double x, y; } PointS;
typedef struct CGSize { double width, height; } SizeS;
typedef struct CGRect { PointS origin; SizeS size; } RectS;
typedef struct CGAffineTransform { double a, b, c, d, tx, ty; } AffineS;
typedef struct _NSRange { NSUInteger location, length; } RangeS;
typedef struct Own { int n; double d[3]; } OwnS;
@interface Shaped : NSObject
@property RectS frame;
@property SizeS size;
@property AffineS transform;
@property RangeS span;
@property OwnS own;
@end
@implementation Shaped @end
@interface NSObject (Shapes)
- (id)valueForKey:(NSString *)k;
- (void)setValue:(id)v forKey:(NSString *)k;
- (RectS)rectValue;
- (SizeS)sizeValue;
- (RangeS)rangeValue;
- (const char *)objCType;
- (void)getValue:(void *)p;
+ (id)valueWithBytes:(const void *)p objCType:(const char *)t;
+ (id)playerItemWithURL:(id)u;
+ (id)URLAssetWithURL:(id)u options:(id)o;
- (id)asset;
+ (id)URLWithString:(NSString *)s;
@end
/* what Swift programs call: AVPlayerItem(asset:automaticallyLoadedAssetKeys:) */
extern id new_item(id asset, const void *keys) __asm("_$sSo12AVPlayerItemC12AVFoundationE5asset28automaticallyLoadedAssetKeysABSo7AVAssetC_SayAC22AVPartialAsyncPropertyCyAGGGtcfC");
static int made;
@interface Counted : NSObject @end
@implementation Counted
+ (id)allocWithZone:(void *)z { made++; return [super allocWithZone:z]; }
@end
static Item *item(int dot) { Item *i = [Item new]; i->dot = dot; return i; }

extern int setupterm(const char *, int, int *), tigetnum(const char *), tigetflag(const char *);
extern char *tigetstr(const char *);
extern int proc_pidinfo(int, int, unsigned long long, void *, int), proc_listallpids(void *, int), proc_name(int, void *, unsigned);
extern int sysctl(int *, unsigned, void *, size_t *, void *, size_t);
typedef struct { size_t count; int matches; size_t offset; int flags; char **paths; void *more[8]; } glob_t;
extern int glob(const char *, int, void *, glob_t *);
extern void globfree(glob_t *);
extern void qsort_b(void *, size_t, size_t, int (^)(const void *, const void *));

typedef struct { long long value; int scale; unsigned flags; long long epoch; } CMTime;
extern CMTime CMTimeMake(long long, int), CMTimeMakeWithSeconds(double, int), CMTimeAdd(CMTime, CMTime), CMTimeSubtract(CMTime, CMTime);
extern CMTime CMTimeConvertScale(CMTime, int, unsigned), CMTimeMultiply(CMTime, int);
extern double CMTimeGetSeconds(CMTime);
extern int CMTimeCompare(CMTime, CMTime);
extern const CMTime kCMTimeInvalid, kCMTimePositiveInfinity;
extern int CVPixelBufferCreate(id, size_t, size_t, unsigned, id, id *);
extern void *CVPixelBufferGetBaseAddress(id);
extern size_t CVPixelBufferGetBytesPerRow(id), CVPixelBufferGetPlaneCount(id), CVPixelBufferGetWidthOfPlane(id, size_t);

typedef struct { long location, length; } Range;
extern Range CFStringGetRangeOfComposedCharactersAtIndex(id, long);
extern id CFXMLCreateStringByUnescapingEntities(id, id, id);
extern int CMBlockBufferCreateWithMemoryBlock(id, void *, size_t, id, void *, size_t, size_t, unsigned, id *);
extern int CMBlockBufferCopyDataBytes(id, size_t, size_t, void *);
extern size_t CMBlockBufferGetDataLength(id);

extern id DASessionCreate(id), DADiskCreateFromVolumePath(id, id, id), DADiskCopyDescription(id);
extern const char *DADiskGetBSDName(id);
extern NSString *const kDADiskDescriptionVolumeKindKey, *const kDADiskDescriptionMediaSizeKey, *const kDADiskDescriptionVolumePathKey;

extern id objc_getClass(const char *);
@interface NSNumber (Doubles)
+ (NSNumber *)numberWithDouble:(double)d;
- (double)doubleValue;
@end
@interface NSObject (Decimals)
+ (id)decimalNumberWithString:(NSString *)s;
+ (id)decimalNumberHandlerWithRoundingMode:(NSUInteger)m scale:(short)s raiseOnExactness:(BOOL)a raiseOnOverflow:(BOOL)b
                          raiseOnUnderflow:(BOOL)c raiseOnDivideByZero:(BOOL)d;
- (id)decimalNumberByRoundingAccordingToBehavior:(id)b;
+ (id)localeWithLocaleIdentifier:(NSString *)s;
- (NSString *)stringFromNumber:(id)n;
- (id)numberFromString:(NSString *)s;
- (BOOL)getObjectValue:(id *)o forString:(NSString *)s errorDescription:(id *)e;
- (void)setLocale:(id)l;
- (void)setNumberStyle:(NSUInteger)n;
- (void)setMaximumFractionDigits:(NSUInteger)n;
- (void)setMaximumSignificantDigits:(NSUInteger)n;
- (void)setUsesSignificantDigits:(BOOL)b;
- (void)setGeneratesDecimalNumbers:(BOOL)b;
- (void)setRoundingMode:(NSUInteger)n;
- (void)setGroupingSize:(NSUInteger)n;
- (void)setCurrencyCode:(NSString *)s;
- (void)setPositiveFormat:(NSString *)s;
- (void)setMinimum:(id)n;
- (id)decimalNumberByMultiplyingBy:(id)n withBehavior:(id)b;
- (NSString *)stringByApplyingTransform:(NSString *)t reverse:(BOOL)r;
+ (id)requestWithURL:(id)u;
+ (id)sharedURLCache;
- (id)initWithURL:(id)u statusCode:(NSInteger)c HTTPVersion:(id)v headerFields:(id)h;
- (id)initWithResponse:(id)r data:(id)d;
- (void)storeCachedResponse:(id)c forRequest:(id)r;
- (id)cachedResponseForRequest:(id)r;
- (void)removeCachedResponseForRequest:(id)r;
- (id)response;
- (id)data;
+ (id)dataWithJSONObject:(id)o options:(NSUInteger)f error:(NSError **)e;
@end

extern NSString *NSHomeDirectory(void);
@interface NSObject (Folders)
- (NSURL *)URLForDirectory:(unsigned long)which inDomain:(unsigned long)domain appropriateForURL:(NSURL *)u create:(BOOL)c error:(id *)e;
- (BOOL)removeItemAtURL:(NSURL *)u error:(id *)e;
- (NSString *)stringByReplacingOccurrencesOfString:(NSString *)a withString:(NSString *)b;
- (long)code;
@end

/* ---- a class written by hand, both halves of it still without a superclass */
struct ro { unsigned flags, start, size, spare; void *strong; const char *name; void *methods, *protocols, *ivars, *weak, *properties; };
struct cls { void *isa, *superclass, *cache, *vtable; struct ro *data; };
extern void *objc_getClass_(const char *) __asm("_objc_getClass");
extern void *_objc_empty_cache;
extern const char *class_getName(Class), *object_getClassName(id);
typedef struct { long at, n; } Span2;
extern Span2 DCSGetTermRangeInString(void *, id, long);
extern void *DCSCopyTextDefinition(void *, id, Span2);
extern Class objc_readClassPair(Class, const void *);
static struct ro late_ro = { 0, 16, 16, 0, 0, "Late" }, late_meta_ro = { 1, 40, 40, 0, 0, "Late" };
static struct cls late_meta = { 0, 0, &_objc_empty_cache, 0, &late_meta_ro }, late = { &late_meta, 0, &_objc_empty_cache, 0, &late_ro };
static Class unfinished(void) { return (__bridge Class)(void *)&late; }

int main(void) { @autoreleasepool {
    Item *a = item(1), *b = [a copy];
    b->dot = 2;
    printf("copies: %d %d %d\n", a != b, a->dot, b->dot);
    id s1 = [NSSet setWithObjects:item(1), item(2), nil], s2 = [NSSet setWithObjects:item(2), item(1), nil], s3 = [NSSet setWithObjects:item(1), item(3), nil];
    id sets = @[ s3, s1 ];
    printf("sets: %d %lu %d\n", [sets containsObject:s2], [sets indexOfObject:s2], [sets containsObject:[NSSet setWithObject:item(1)]]);
    id lists = @[ @[ item(4) ], @[ item(5), @"x" ] ];
    printf("lists: %d %d\n", [lists containsObject:@[ item(5), @"x" ]], [lists containsObject:@[ item(5), @"y" ]]);
    id json = [NSJSONSerialization JSONObjectWithData:[@"{\"a,]\": [1, 2, ], }" dataUsingEncoding:4] options:0 error:0];
    printf("json: %lu\n", [[json objectForKey:@"a,]"] count]);
    id plist = [@"{ \"~\\UF703\" = ('it\\'s', \"\\101\\n\"); }" propertyList];
    printf("plist: %d %s", [plist objectForKey:@"~\uF703"] != nil, [[(NSArray *)[plist objectForKey:@"~\uF703"] objectAtIndex:1] UTF8String]);

    Safe *safe = [Safe new];
    [safe setObject:@"one" forKey:@"k"];
    [safe setObject:@"two" forKey:@"k"];
    for (int i = 0; i < 3; i++) (void)[Counted new], (void)[[Counted alloc] init];
    printf("subclasses: %lu %d %s %d\n", [safe count], [safe changes], [(NSString *)[safe objectForKey:@"k"] UTF8String], made);

    int err = 9;
    int ok = setupterm("xterm-256color", 1, &err);
    char *up = tigetstr("kcuu1");
    printf("terminfo: %d %d colors %d am %d up ESC%s none %d nothing %d\n", ok, err, tigetnum("colors"), tigetflag("am"), up + 1,
           tigetstr("kf99") == 0, tigetstr("colors") == (char *)-1);
    printf("unknown terminal: %d", setupterm("no-such-terminal", 1, &err));
    printf(" %d\n", err);

    struct { unsigned flags, status, xstatus, pid, ppid, rest[7]; char comm[16], name[32]; unsigned more[6]; unsigned long long at[2]; } info;
    int got = proc_pidinfo(getpid(), 3, 0, &info, sizeof info), pids[4096], found = 0;
    int n = proc_listallpids(pids, sizeof pids);
    for (int i = 0; i < n; i++) found += pids[i] == getpid();
    printf("processes: %d %d %d %s %d\n", got, info.pid == getpid(), info.ppid == getppid(), info.name, found);
    char kinfo[648];
    int mib[4] = { 1, 14, 1, getpid() };
    size_t size = sizeof kinfo;
    printf("sysctl: %d %zu", sysctl(mib, 4, kinfo, &size, 0, 0), size);
    printf(" %d %d %s\n", *(int *)(kinfo + 40) == getpid(), *(int *)(kinfo + 560) == getppid(), kinfo + 243);

    glob_t g = { 0 };
    printf("glob: %d", glob("glob-{b,a}*.txt", 0x80, 0, &g));
    printf(" %zu %s %s %d\n", g.count, g.paths[0], g.paths[1], g.paths[2] == 0);
    globfree(&g);
    printf("no match: %d\n", glob("nothing-*", 0, 0, &g));
    int numbers[5] = { 3, 9, 1, 7, 5 };
    qsort_b(numbers, 5, sizeof(int), ^(const void *x, const void *y) { return *(int *)y - *(int *)x; });
    printf("sorted: %d %d %d %d %d\n", numbers[0], numbers[1], numbers[2], numbers[3], numbers[4]);

    CMTime t = CMTimeAdd(CMTimeMake(1, 3), CMTimeMake(1, 4)), u = CMTimeSubtract(t, CMTimeMakeWithSeconds(1.5, 600));
    printf("times: %lld/%d %.4f %lld/%d %d %d\n", t.value, t.scale, CMTimeGetSeconds(u), CMTimeMultiply(t, 3).value, CMTimeConvertScale(t, 1000, 1).scale,
           CMTimeCompare(t, u), CMTimeCompare(kCMTimePositiveInfinity, t));
    printf("invalid: %u %lld\n", CMTimeAdd(t, kCMTimeInvalid).flags, CMTimeConvertScale(t, 1000, 1).value);
    id pixels = nil, video = nil;
    CVPixelBufferCreate(nil, 10, 4, 'BGRA', nil, &pixels);
    CVPixelBufferCreate(nil, 10, 4, '420v', nil, &video);
    ((char *)CVPixelBufferGetBaseAddress(pixels))[3 * CVPixelBufferGetBytesPerRow(pixels)] = 1;
    printf("pixels: %d %zu %zu\n", CVPixelBufferGetBytesPerRow(pixels) >= 40, CVPixelBufferGetPlaneCount(video), CVPixelBufferGetWidthOfPlane(video, 1));
    char block[] = "sample data", out[8] = "";
    id bb = nil;
    CMBlockBufferCreateWithMemoryBlock(nil, block, 12, nil, 0, 0, 11, 0, &bb);
    printf("block: %zu %d %s\n", CMBlockBufferGetDataLength(bb), CMBlockBufferCopyDataBytes(bb, 7, 4, out), out);

    NSString *text = @"ae\u0301\U0001F468\u200D\U0001F469z";
    Range r1 = CFStringGetRangeOfComposedCharactersAtIndex(text, 2), r2 = CFStringGetRangeOfComposedCharactersAtIndex(text, 5);
    printf("clusters: %ld+%ld %ld+%ld\n", r1.location, r1.length, r2.location, r2.length);
    id disk = DADiskCreateFromVolumePath(nil, DASessionCreate(nil), [NSURL fileURLWithPath:@"/"]);
    NSDictionary *about = DADiskCopyDescription(disk);
    NSString *kind = [about objectForKey:kDADiskDescriptionVolumeKindKey], *bytes = [about objectForKey:kDADiskDescriptionMediaSizeKey];
    printf("disk: %s %s %d %d\n", DADiskGetBSDName(disk), [kind UTF8String], [[bytes description] length] > 6,
           [about objectForKey:kDADiskDescriptionVolumePathKey] != nil);
    printf("entities: %s\n", [CFXMLCreateStringByUnescapingEntities(nil, @"&lt;b&gt; &#65;&#x42; &amp;none;", nil) UTF8String]);
    // numbers rounded as a program says, and with all their digits in JSON
    id price = [objc_getClass("NSDecimalNumber") decimalNumberWithString:@"2.34567"];
    id two = [objc_getClass("NSDecimalNumberHandler") decimalNumberHandlerWithRoundingMode:0 scale:2 raiseOnExactness:NO
              raiseOnOverflow:NO raiseOnUnderflow:NO raiseOnDivideByZero:NO];
    NSData *written = [objc_getClass("NSJSONSerialization") dataWithJSONObject:@[price] options:0 error:nil];
    printf("rounded: %s %s %.9s\n", [[[price decimalNumberByRoundingAccordingToBehavior:two] description] UTF8String],
           [[[price decimalNumberByMultiplyingBy:price withBehavior:two] description] UTF8String], (const char *)[written bytes]);
    // a chain of ICU's rules
    NSString *plain = [@"Cr\u00e8me \u201cBr\u00fbl\u00e9e\u201d \u041f\u0440\u0438\u0432\u0435\u0442 \u3055\u304b\u306a"
                       stringByApplyingTransform:@"Any-Latin; Latin-ASCII; Any-Lower" reverse:NO];
    printf("transforms: %s %s %d\n", [plain UTF8String],
           [[@"a, b!" stringByApplyingTransform:@"[:Punctuation:] Remove; Upper" reverse:NO] UTF8String],
           [@"a" stringByApplyingTransform:@"No-Such" reverse:NO] == nil);
    // what a program keeps in the cache of its requests is there again
    NSURL *url = [NSURL URLWithString:@"https://example.org/a.png"];
    id request = [objc_getClass("NSURLRequest") requestWithURL:url], cache = [objc_getClass("NSURLCache") sharedURLCache];
    id answer = [[objc_getClass("NSHTTPURLResponse") alloc] initWithURL:url statusCode:200 HTTPVersion:nil headerFields:nil];
    [cache storeCachedResponse:[[objc_getClass("NSCachedURLResponse") alloc] initWithResponse:answer data:written] forRequest:request];
    id kept = [cache cachedResponseForRequest:request];
    printf("cache: %d %lu", [kept response] == answer, (unsigned long)[[kept data] length]);
    [cache removeCachedResponseForRequest:request];
    printf(" %d\n", [cache cachedResponseForRequest:request] == nil);
    // folders by number and domain: the Trash is not the home folder, the system's are not the user's; a new one for a file to replace
    id files = [NSFileManager defaultManager];
    long wanted[][2] = {{102, 1}, {9, 1}, {14, 2}, {5, 8}, {102, 2}};
    printf("folders:");
    for (int i = 0; i < 5; i++) {
        id wrong = nil;
        NSURL *at = [files URLForDirectory:wanted[i][0] inDomain:wanted[i][1] appropriateForURL:nil create:NO error:&wrong];
        NSString *where = [[at path] stringByReplacingOccurrencesOfString:NSHomeDirectory() withString:@"~"];
        printf(" %s", at ? [where UTF8String] : [[NSString stringWithFormat:@"%ld", (long)[wrong code]] UTF8String]);
    }
    NSURL *first = [files URLForDirectory:99 inDomain:1 appropriateForURL:url create:YES error:nil];
    NSURL *second = [files URLForDirectory:99 inDomain:1 appropriateForURL:url create:YES error:nil];
    printf(" %d %d\n", [files fileExistsAtPath:[first path]], [[first path] isEqual:[second path]]);
    [files removeItemAtURL:first error:nil];
    [files removeItemAtURL:second error:nil];
    printf("%s\n", [[NSString stringWithFormat:@"a lone dot: %.f%% %5.f %.d %.s|%.*f", 9.0, 2.6, 7, "gone", 1, 0.25] UTF8String]);
    // numbers as text: decimals of any length, currencies and separators of a locale, patterns, rounding, and back
    Class formatters = objc_getClass("NSNumberFormatter"), decimals = objc_getClass("NSDecimalNumber");
    id f = [formatters new], us = [objc_getClass("NSLocale") localeWithLocaleIdentifier:@"en_US"];
    [f setLocale:us];
    printf("numbers: %s", [[f stringFromNumber:[decimals decimalNumberWithString:@"360"]] UTF8String]);
    [f setNumberStyle:1];
    [f setMaximumFractionDigits:2];
    [f setRoundingMode:1];
    printf(" %s", [[f stringFromNumber:[decimals decimalNumberWithString:@"-99999999999999999999.125"]] UTF8String]);
    [f setGroupingSize:4];
    printf(" %s", [[f stringFromNumber:@1234567.891] UTF8String]);
    id money = [formatters new];
    [money setLocale:us];
    [money setNumberStyle:2];
    id same = [money copy];
    [money setCurrencyCode:@"EUR"];
    printf(" %s %s", [[money stringFromNumber:@-1234.5] UTF8String], [[same stringFromNumber:@7] UTF8String]);
    [money setLocale:[objc_getClass("NSLocale") localeWithLocaleIdentifier:@"de_DE"]];
    printf(" %s", [[[money stringFromNumber:@1234.5] stringByReplacingOccurrencesOfString:@"\u00a0" withString:@"_"] UTF8String]);
    id own = [formatters new];
    [own setPositiveFormat:@"000.0# 'kg'"];
    printf(" %s", [[own stringFromNumber:@12.345] UTF8String]);
    id digits = [formatters new];
    [digits setLocale:us];
    [digits setNumberStyle:1];
    [digits setUsesSignificantDigits:YES];
    [digits setMaximumSignificantDigits:3];
    printf(" %s\n", [[digits stringFromNumber:@0.0012345] UTF8String]);
    id read = [same numberFromString:@"$1,234.50"], none = [same numberFromString:@"12.50"];
    [same setGeneratesDecimalNumbers:YES];
    [same setMinimum:@10];
    id value = nil, wrong = nil;
    BOOL low = [same getObjectValue:&value forString:@"$9" errorDescription:&wrong];
    printf("read: %g %d %d %d %s\n", [read doubleValue], none == nil, low, wrong != nil,
           [[[same numberFromString:@"$20000000000000000000.01"] description] UTF8String]);
    Shaped *shape = [Shaped new], *twin = [Shaped new];
    shape.frame = (RectS){ { 1, 2 }, { 3, 4 } }; shape.size = (SizeS){ 5, 6 }; shape.transform = (AffineS){ 1, 0, 0, 2, 7, 8 };
    shape.span = (RangeS){ 9, 10 }; shape.own = (OwnS){ 11, { 12, 13, 14 } };
    for (NSString *key in [NSArray arrayWithObjects:(id[]){ @"frame", @"size", @"transform", @"span", @"own" } count:5])
        [twin setValue:[shape valueForKey:key] forKey:key];
    printf("shapes: %g %g %g %g, %g %g, %g %g, %lu %lu, %d %g", twin.frame.origin.x, twin.frame.origin.y, twin.frame.size.width, twin.frame.size.height,
           twin.size.width, twin.size.height, twin.transform.d, twin.transform.ty, (unsigned long)twin.span.location, (unsigned long)twin.span.length,
           twin.own.n, twin.own.d[2]);
    printf(" %s %g\n", [[shape valueForKey:@"transform"] objCType], [[shape valueForKey:@"frame"] rectValue].size.height);
    id film = [objc_getClass("AVPlayerItem") playerItemWithURL:[objc_getClass("NSURL") URLWithString:@"https://example.com/a.mp4"]];
    struct { long long value; int scale; unsigned flags; long long epoch; } lasts = { 1, 1, 1, 1 };
    id duration = [film valueForKey:@"duration"];
    [duration getValue:&lasts];
    printf("lasts: %s %lld %u %lld, %g\n", [duration objCType], lasts.value, lasts.flags, lasts.epoch, [[film valueForKey:@"presentationSize"] sizeValue].width);
    id asset = [objc_getClass("AVURLAsset") URLAssetWithURL:[objc_getClass("NSURL") URLWithString:@"https://example.com/a.mp4"] options:nil];
    id item = new_item(asset, 0);
    printf("item: %d %d\n", [(NSObject *)item isKindOfClass:objc_getClass("AVPlayerItem")], [item asset] == asset);
    /* a class that was looked at before it had a superclass, as Swift makes those with a generic one */
    printf("unfinished: %s", class_getName(unfinished()));
    late_meta.isa = *(void **)*(void **)objc_getClass_("NSObject"), late_meta.superclass = *(void **)objc_getClass_("Item");
    late.superclass = objc_getClass_("Item");
    Class whole = objc_readClassPair(unfinished(), 0);
    Item *one = [whole new];
    one->dot = 5;
    printf(", then %d %d %s\n", [one isKindOfClass:[Item class]], ((Item *)[one copy])->dot, object_getClassName(one));
    Span2 term = DCSGetTermRangeInString(0, @"house", 0);
    printf("no dictionary: %ld %d\n", term.at, DCSCopyTextDefinition(0, @"house", (Span2){ 0, 5 }) == 0);
} return 0; }
