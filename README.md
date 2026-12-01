# GamifyLearn

GamifyLearn is a gamified iOS quiz app built with UIKit and Swift for programming learners. Pick a topic, answer 5 multiple-choice questions from the [Open Trivia Database](https://opentdb.com), get instant feedback, and earn points, levels, daily streaks, and badges.

## Features

- **Topic-based quizzes**: 5 multiple-choice questions per round fetched from Open Trivia Database
- **Instant feedback**: Immediate answer feedback with score summary at the end of each round
- **Gamification**:
  - **Points**: 10 points per correct answer + 10 bonus points for a perfect 5/5 round
  - **Levels**: Level up every 100 points
  - **Daily streak**: Tracks consecutive days with completed rounds
  - **Badges**: Unlockable achievements (*First Steps*, *Perfect Five*, *Streak Starter*, *Century*, *Topic Explorer*)
- **Local persistence**: Progress is saved automatically on the device
- **Accessibility**: Dynamic Type support, VoiceOver labels, Reduce Motion support, and Dark Mode

## Screen Layouts

All screens are defined in `App/Resources/Main.storyboard` using UIKit and Auto Layout.

![GamifyLearn Screen Overview](docs/ui/overview-iphone15pro.png)

| Dashboard | Quiz Question | Quiz Complete |
|---|---|---|
| ![Dashboard](docs/ui/dashboard-populated-iphone15pro.png) | ![Quiz Question](docs/ui/quiz-question-iphone15pro.png) | ![Quiz Complete](docs/ui/quiz-complete-iphone15pro.png) |

See [docs/UI_LAYOUTS.md](docs/UI_LAYOUTS.md) for all screen states and layout details.

## Requirements

- iOS 15.0+
- Xcode 15.0+
- Swift 5.9+
- [XcodeGen](https://github.com/yonaskolb/XcodeGen)

## Getting Started

1. Install XcodeGen (if not already installed):
   ```bash
   brew install xcodegen
   ```

2. Generate the Xcode project and open it:
   ```bash
   xcodegen generate
   open GamifyLearn.xcodeproj
   ```

3. Select an iPhone simulator (e.g. **iPhone 15 Pro**) and press **Run** (`Cmd + R`).

## Running Tests

- **Core package tests** (Swift Package Manager):
  ```bash
  cd Core && swift test
  ```
- **App tests** (Xcode): Open `GamifyLearn.xcodeproj` and press **Test** (`Cmd + U`).

## Project Structure

- `App/Sources/` — UIKit view controllers, cells, and styling (`DashboardViewController`, `QuizViewController`, etc.)
- `App/Resources/` — `Main.storyboard`, `LaunchScreen.storyboard`, `Assets.xcassets`, `Info.plist`
- `App/Tests/` — UIKit and storyboard unit tests
- `Core/` — Pure Swift package (`GamifyLearnCore`) containing models, gamification logic, networking, persistence, and unit tests
- `project.yml` — XcodeGen configuration
