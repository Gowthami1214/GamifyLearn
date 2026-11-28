import Foundation

/// Persists `GameState` as a single versioned JSON value in `UserDefaults`.
public final class GameStore {
    public static let storageKey = "gamifylearn.state.v1"

    private let defaults: UserDefaults

    public init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
    }

    /// Returns the saved state, or a fresh state if nothing is saved or the data is corrupt.
    public func load() -> GameState {
        guard let data = defaults.data(forKey: Self.storageKey),
              let state = try? JSONDecoder().decode(GameState.self, from: data) else {
            return GameState()
        }
        return state
    }

    public func save(_ state: GameState) {
        guard let data = try? JSONEncoder().encode(state) else { return }
        defaults.set(data, forKey: Self.storageKey)
    }

    public func reset() {
        defaults.removeObject(forKey: Self.storageKey)
    }
}
