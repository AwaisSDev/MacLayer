/* The part of Apple's NaturalLanguage headers maclayer's overlay needs (maclayer's Swift SDK). */
#pragma once
#include <Foundation/Foundation.h>
NS_ASSUME_NONNULL_BEGIN
typedef NSString *NLLanguage NS_EXTENSIBLE_STRING_ENUM;
FOUNDATION_EXPORT NLLanguage const NLLanguageUndetermined;
FOUNDATION_EXPORT NLLanguage const NLLanguageEnglish;
FOUNDATION_EXPORT NLLanguage const NLLanguageGerman;
FOUNDATION_EXPORT NLLanguage const NLLanguageFrench;
typedef NS_ENUM(NSInteger, NLTokenUnit) { NLTokenUnitWord, NLTokenUnitSentence, NLTokenUnitParagraph, NLTokenUnitDocument } NS_SWIFT_NAME(NLTokenUnit);
@interface NLTokenizer : NSObject
typedef NS_OPTIONS(NSUInteger, NLTokenizerAttributes) {
    NLTokenizerAttributeNumeric = 1UL << 0, NLTokenizerAttributeSymbolic = 1UL << 1, NLTokenizerAttributeEmojic = 1UL << 2
} NS_SWIFT_NAME(NLTokenizer.Attributes);
- (instancetype)initWithUnit:(NLTokenUnit)unit NS_DESIGNATED_INITIALIZER;
- (instancetype)init NS_UNAVAILABLE;
@property (readonly, nonatomic) NLTokenUnit unit;
@property (nonatomic, retain, nullable) NSString *string;
- (void)setLanguage:(NLLanguage)language;
- (NSRange)tokenRangeAtIndex:(NSUInteger)characterIndex NS_REFINED_FOR_SWIFT;
- (NSRange)tokenRangeForRange:(NSRange)range NS_REFINED_FOR_SWIFT;
- (NSArray<NSValue *> *)tokensForRange:(NSRange)range NS_REFINED_FOR_SWIFT;
- (void)enumerateTokensInRange:(NSRange)range usingBlock:(void (NS_NOESCAPE ^)(NSRange tokenRange, NLTokenizerAttributes flags, BOOL *stop))block NS_REFINED_FOR_SWIFT;
@end
@interface NLLanguageRecognizer : NSObject
+ (nullable NLLanguage)dominantLanguageForString:(NSString *)string;
- (instancetype)init NS_DESIGNATED_INITIALIZER;
- (void)processString:(NSString *)string;
- (void)reset;
@property (readonly, nullable) NLLanguage dominantLanguage;
- (NSDictionary<NLLanguage, NSNumber *> *)languageHypothesesWithMaximum:(NSUInteger)maxHypotheses NS_REFINED_FOR_SWIFT;
@property (nonatomic, copy) NSDictionary<NLLanguage, NSNumber *> *languageHints NS_REFINED_FOR_SWIFT;
@property (nonatomic, copy) NSArray<NLLanguage> *languageConstraints;
@end
NS_ASSUME_NONNULL_END
