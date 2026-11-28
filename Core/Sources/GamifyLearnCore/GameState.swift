import Foundation

/// Everything persisted about a learner's progress.
public struct GameState: Codable, Equatable {
    public var points: Int
    public var streak: Int
    public var lastCompletionDate: Date?
    public var roundsCompleted: Int
    public var topicsCompleted: Set<Int>
    public var bestScores: [Int: Int]
    public var badges: Set<Badge>

    public init(
        points: Int = 0,
        streak: Int = 0,
        lastCompletionDate: Date? = nil,
        roundsCompleted: Int = 0,
        topicsCompleted: Set<Int> = [],
        bestScores: [Int: Int] = [:],
        badges: Set<Badge> = []
    ) {
        self.points = points
        self.streak = streak
        self.lastCompletionDate = lastCompletionDate
        self.roundsCompleted = roundsCompleted
        self.topicsCompleted = topicsCompleted
        self.bestScores = bestScores
        self.badges = badges
    }

    public var level: Int { GamificationEngine.level(forPoints: points) }
    public var xpInLevel: Int { GamificationEngine.xpInLevel(forPoints: points) }
}
