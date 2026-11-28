import XCTest
@testable import GamifyLearnCore

final class HTMLEntityDecoderTests: XCTestCase {
    func testNamedEntities() {
        XCTAssertEqual(HTMLEntityDecoder.decode("&quot;Hello&quot; &amp; &lt;b&gt; &apos;x&apos;"), "\"Hello\" & <b> 'x'")
        XCTAssertEqual(HTMLEntityDecoder.decode("Pok&eacute;mon"), "Pokémon")
        XCTAssertEqual(HTMLEntityDecoder.decode("&ldquo;Hi&rdquo; &hellip;"), "\u{201C}Hi\u{201D} \u{2026}")
    }

    func testDecimalNumericEntity() {
        XCTAssertEqual(HTMLEntityDecoder.decode("Don&#039;t"), "Don't")
        XCTAssertEqual(HTMLEntityDecoder.decode("&#233;"), "é")
    }

    func testHexNumericEntity() {
        XCTAssertEqual(HTMLEntityDecoder.decode("It&#x27;s"), "It's")
        XCTAssertEqual(HTMLEntityDecoder.decode("&#X41;"), "A")
    }

    func testPlainTextUnchanged() {
        XCTAssertEqual(HTMLEntityDecoder.decode("No entities here"), "No entities here")
        XCTAssertEqual(HTMLEntityDecoder.decode(""), "")
    }

    func testUnknownAndMalformedEntitiesAreKept() {
        XCTAssertEqual(HTMLEntityDecoder.decode("Fish & Chips"), "Fish & Chips")
        XCTAssertEqual(HTMLEntityDecoder.decode("&unknown;"), "&unknown;")
        XCTAssertEqual(HTMLEntityDecoder.decode("&#xZZ;"), "&#xZZ;")
        XCTAssertEqual(HTMLEntityDecoder.decode("trailing &amp"), "trailing &amp")
    }

    func testDecodesOnlyOnce() {
        XCTAssertEqual(HTMLEntityDecoder.decode("&amp;quot;"), "&quot;")
    }
}
