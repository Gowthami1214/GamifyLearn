import Foundation

/// The outcome of applying a finished round to the learner's state.
public struct GamificationUpdate: Equatable {
    public let state: GameState
    public let newBadges: [Badge]
    public let pointsEarned: Int

    public init(state: GameState, newBadges: [Badge], pointsEarned: Int) {
        self.state = state
        self.newBadges = newBadges
        self.pointsEarned = pointsEarned
    }
}

/// Pure gamification rules. Time and calendar are injected so every rule is testable.
public enum GamificationEngine {
    public static let pointsPerCorrectAnswer = 10
    public static let perfectRoundBonus = 10
    public static let pointsPerLevel = 100
    public static let streakStarterThreshold = 3

    public static func points(for result: QuizResult) -> Int {
        let base = max(0, result.correct) * pointsPerCorrectAnswer
        return base + (result.isPerfect ? perfectRoundBonus : 0)
    }

    public static func level(forPoints points: Int) -> Int {
        max(0, points) / pointsPerLevel + 1
    }

    public static func xpInLevel(forPoints points: Int) -> Int {
        max(0, points) % pointsPerLevel
    }

    public static func nextStreak(current: Int, lastCompletion: Date?, now: Date, calendar: Calendar) -> Int {
        guard let lastCompletion else { return 1 }
        if calendar.isDate(lastCompletion, inSameDayAs: now) { return max(current, 1) }
        let days = calendar.dateComponents(
            [.day],
            from: calendar.startOfDay(for: lastCompletion),
            to: calendar.startOfDay(for: now)
        ).day
        return days == 1 ? max(current, 0) + 1 : 1
    }

    public static func apply(
        _ result: QuizResult,
        to state: GameState,
        now: Date = Date(),
        calendar: Calendar = .current
    ) -> GamificationUpdate {
        let earned = points(for: result)
        var next = state
        next.points += earned
        next.streak = nextStreak(current: state.streak, lastCompletion: state.lastCompletionDate, now: now, calendar: calendar)
        next.lastCompletionDate = now
        next.roundsCompleted += 1
        next.topicsCompleted.insert(result.categoryID)
        next.bestScores[result.categoryID] = max(next.bestScores[result.categoryID] ?? 0, result.correct)

        let qualifying: [Badge: Bool] = [
            .firstSteps: next.roundsCompleted >= 1,
            .perfectFive: result.isPerfect && result.total == 5,
            .streakStarter: next.streak >= streakStarterThreshold,
            .century: next.points >= 100,
            .topicExplorer: QuizTopic.allCategoryIDs.isSubset(of: next.topicsCompleted)
        ]
        let newBadges = Badge.allCases.filter { qualifying[$0] == true && !state.badges.contains($0) }
        next.badges.formUnion(newBadges)
        return GamificationUpdate(state: next, newBadges: newBadges, pointsEarned: earned)
    }
}
