import Foundation

public enum Badge: String, Codable, CaseIterable, Hashable {
    case firstSteps
    case perfectFive
    case streakStarter
    case century
    case topicExplorer

    public var title: String {
        switch self {
        case .firstSteps: return "First Steps"
        case .perfectFive: return "Perfect Five"
        case .streakStarter: return "Streak Starter"
        case .century: return "Century"
        case .topicExplorer: return "Topic Explorer"
        }
    }

    public var detail: String {
        switch self {
        case .firstSteps: return "Complete your first round"
        case .perfectFive: return "Answer 5 out of 5 correctly"
        case .streakStarter: return "Reach a 3-day streak"
        case .century: return "Earn 100 points"
        case .topicExplorer: return "Complete every topic"
        }
    }
}
