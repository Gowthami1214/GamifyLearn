import XCTest
@testable import GamifyLearnCore

final class GamificationEngineTests: XCTestCase {
    private var calendar: Calendar!
    private var day1: Date!

    override func setUp() {
        super.setUp()
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "UTC")!
        self.calendar = calendar
        day1 = calendar.date(from: DateComponents(year: 2026, month: 3, day: 10, hour: 9))!
    }

    private func date(daysAfterDay1 days: Int, hour: Int = 9) -> Date {
        let shifted = calendar.date(byAdding: .day, value: days, to: day1)!
        return calendar.date(bySettingHour: hour, minute: 0, second: 0, of: shifted)!
    }

    // MARK: Points

    func testPerfectRoundGivesSixtyPoints() {
        XCTAssertEqual(GamificationEngine.points(for: QuizResult(categoryID: 9, correct: 5, total: 5)), 60)
    }

    func testZeroCorrectGivesZeroPoints() {
        XCTAssertEqual(GamificationEngine.points(for: QuizResult(categoryID: 9, correct: 0, total: 5)), 0)
    }

    func testPartialRoundHasNoBonus() {
        XCTAssertEqual(GamificationEngine.points(for: QuizResult(categoryID: 9, correct: 4, total: 5)), 40)
    }

    // MARK: Levels

    func testLevelBoundaries() {
        XCTAssertEqual(GamificationEngine.level(forPoints: 0), 1)
        XCTAssertEqual(GamificationEngine.level(forPoints: 99), 1)
        XCTAssertEqual(GamificationEngine.xpInLevel(forPoints: 99), 99)
        XCTAssertEqual(GamificationEngine.level(forPoints: 100), 2)
        XCTAssertEqual(GamificationEngine.xpInLevel(forPoints: 100), 0)
        XCTAssertEqual(GamificationEngine.level(forPoints: 105), 2)
        XCTAssertEqual(GamificationEngine.xpInLevel(forPoints: 105), 5)
    }

    // MARK: Streaks

    func testStreakWithNoPreviousDateStartsAtOne() {
        XCTAssertEqual(GamificationEngine.nextStreak(current: 0, lastCompletion: nil, now: day1, calendar: calendar), 1)
    }

    func testStreakSameDayIsUnchanged() {
        let later = date(daysAfterDay1: 0, hour: 22)
        XCTAssertEqual(GamificationEngine.nextStreak(current: 4, lastCompletion: day1, now: later, calendar: calendar), 4)
        XCTAssertEqual(GamificationEngine.nextStreak(current: 0, lastCompletion: day1, now: later, calendar: calendar), 1)
    }

    func testStreakNextDayIncrements() {
        let lateNight = date(daysAfterDay1: 0, hour: 23)
        let earlyNextDay = date(daysAfterDay1: 1, hour: 0)
        XCTAssertEqual(GamificationEngine.nextStreak(current: 2, lastCompletion: lateNight, now: earlyNextDay, calendar: calendar), 3)
    }

    func testStreakSkippedDayResets() {
        XCTAssertEqual(GamificationEngine.nextStreak(current: 7, lastCompletion: day1, now: date(daysAfterDay1: 2), calendar: calendar), 1)
    }

    func testApplyUpdatesStateAndStreak() {
        let first = GamificationEngine.apply(QuizResult(categoryID: 18, correct: 3, total: 5), to: GameState(), now: day1, calendar: calendar)
        XCTAssertEqual(first.pointsEarned, 30)
        XCTAssertEqual(first.state.points, 30)
        XCTAssertEqual(first.state.streak, 1)
        XCTAssertEqual(first.state.roundsCompleted, 1)
        XCTAssertEqual(first.state.topicsCompleted, [18])
        XCTAssertEqual(first.state.bestScores[18], 3)
        XCTAssertEqual(first.state.lastCompletionDate, day1)

        let second = GamificationEngine.apply(QuizResult(categoryID: 18, correct: 2, total: 5), to: first.state, now: date(daysAfterDay1: 1), calendar: calendar)
        XCTAssertEqual(second.state.streak, 2)
        XCTAssertEqual(second.state.bestScores[18], 3, "Best score keeps the maximum")
        XCTAssertEqual(second.state.points, 50)
    }

    // MARK: Badges

    func testFirstStepsBadgeAwardedOnce() {
        let first = GamificationEngine.apply(QuizResult(categoryID: 9, correct: 1, total: 5), to: GameState(), now: day1, calendar: calendar)
        XCTAssertEqual(first.newBadges, [.firstSteps])
        let second = GamificationEngine.apply(QuizResult(categoryID: 9, correct: 1, total: 5), to: first.state, now: day1, calendar: calendar)
        XCTAssertTrue(second.newBadges.isEmpty)
        XCTAssertEqual(second.state.badges, [.firstSteps])
    }

    func testPerfectFiveBadgeAwardedOnce() {
        let first = GamificationEngine.apply(QuizResult(categoryID: 9, correct: 5, total: 5), to: GameState(), now: day1, calendar: calendar)
        XCTAssertEqual(first.newBadges, [.firstSteps, .perfectFive])
        let second = GamificationEngine.apply(QuizResult(categoryID: 9, correct: 5, total: 5), to: first.state, now: day1, calendar: calendar)
        XCTAssertFalse(second.newBadges.contains(.perfectFive))
    }

    func testStreakStarterBadge() {
        var state = GameState()
        var earned: [Badge] = []
        for day in 0..<3 {
            let update = GamificationEngine.apply(QuizResult(categoryID: 9, correct: 0, total: 5), to: state, now: date(daysAfterDay1: day), calendar: calendar)
            state = update.state
            earned += update.newBadges
        }
        XCTAssertEqual(state.streak, 3)
        XCTAssertEqual(earned.filter { $0 == .streakStarter }.count, 1)
    }

    func testCenturyBadge() {
        let start = GameState(points: 95, streak: 1, lastCompletionDate: day1, roundsCompleted: 3, badges: [.firstSteps])
        let update = GamificationEngine.apply(QuizResult(categoryID: 9, correct: 1, total: 5), to: start, now: day1, calendar: calendar)
        XCTAssertEqual(update.newBadges, [.century])
    }

    func testTopicExplorerBadge() {
        var state = GameState()
        var earned: [Badge] = []
        for topic in QuizTopic.all {
            let update = GamificationEngine.apply(QuizResult(categoryID: topic.categoryID, correct: 0, total: 5), to: state, now: day1, calendar: calendar)
            state = update.state
            earned += update.newBadges
        }
        XCTAssertEqual(earned.filter { $0 == .topicExplorer }.count, 1)
        XCTAssertTrue(state.badges.contains(.topicExplorer))
    }
}
