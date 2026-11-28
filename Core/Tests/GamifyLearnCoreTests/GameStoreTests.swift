import XCTest
@testable import GamifyLearnCore

final class GameStoreTests: XCTestCase {
    private var suiteName: String!
    private var defaults: UserDefaults!

    override func setUp() {
        super.setUp()
        suiteName = "GameStoreTests.\(UUID().uuidString)"
        defaults = UserDefaults(suiteName: suiteName)!
    }

    override func tearDown() {
        defaults.removeObject(forKey: GameStore.storageKey)
        defaults.removePersistentDomain(forName: suiteName)
        defaults = nil
        super.tearDown()
    }

    func testLoadWithoutDataReturnsFreshState() {
        XCTAssertEqual(GameStore(defaults: defaults).load(), GameState())
    }

    func testRoundTrip() {
        let store = GameStore(defaults: defaults)
        let state = GameState(
            points: 160,
            streak: 3,
            lastCompletionDate: Date(timeIntervalSince1970: 1_800_000_000),
            roundsCompleted: 4,
            topicsCompleted: [9, 18],
            bestScores: [9: 5, 18: 3],
            badges: [.firstSteps, .perfectFive, .century]
        )
        store.save(state)
        XCTAssertEqual(GameStore(defaults: defaults).load(), state)
    }

    func testCorruptDataFallsBackToFreshState() {
        defaults.set(Data("definitely not json".utf8), forKey: GameStore.storageKey)
        XCTAssertEqual(GameStore(defaults: defaults).load(), GameState())
    }

    func testUsesVersionedKey() {
        XCTAssertEqual(GameStore.storageKey, "gamifylearn.state.v1")
        GameStore(defaults: defaults).save(GameState(points: 10))
        XCTAssertNotNil(defaults.data(forKey: "gamifylearn.state.v1"))
    }
}
