# GamifyLearn

GamifyLearn 1.0.0 is a gamified quiz app for iPhone, written for first-year programming learners who lose momentum.
Pick a topic, answer five multiple-choice questions from the [Open Trivia Database](https://opentdb.com), get feedback
straight away, and earn points, levels, a daily streak and badges. Progress is saved on the device.

- iPhone only, portrait, **iOS 15.0+**, Swift 5.9+ (Swift 5 language mode)
- **UIKit with every screen in `Main.storyboard`** (Auto Layout constraints stored in the storyboard). No SwiftUI, no programmatic UI, no third-party libraries
- One `UINavigationController` with two scenes (Dashboard and Quiz) joined by the Show segue `ShowQuizSegue`
- Questions come from `https://opentdb.com/api.php?amount=5&category=<id>&type=multiple` over HTTPS. No API key and no ATS exceptions
- Progress is one versioned `Codable` value stored in `UserDefaults` under `gamifylearn.state.v1`

## Repository layout

| Path | What it is |
|---|---|
| `Core/` | Pure-Swift package `GamifyLearnCore` (no UIKit): models, gamification engine, HTML entity decoder, networking (`HTTPClient`, `QuizService`), persistence (`GameStore`) and XCTest tests. Builds and tests on Windows, macOS and Linux. |
| `App/Sources/` | iOS app target: `AppDelegate`, `SceneDelegate`, `DashboardViewController`, `QuizViewController`, `TopicCell`, `CardView` (`@IBDesignable`), `Theme` (styling constants only). |
| `App/Resources/` | `Main.storyboard` (all screens), `LaunchScreen.storyboard`, `Info.plist`, `Assets.xcassets` (app icon and named colours with light and dark variants). |
| `App/Tests/` | UIKit-level unit tests. They load the real storyboard, check outlets, the prototype cell and the answer flow. |
| `project.yml` | XcodeGen spec. The `.xcodeproj` is generated and is not committed. |
| `.github/workflows/ios.yml` | macOS CI: `xcodegen generate`, `ibtool` storyboard check, simulator build, simulator tests, Core `swift test`. |
| `scripts/validate_storyboard.py` | Static storyboard checks that run on Windows (see below). |
| `scripts/contrast_check.py` | WCAG contrast ratios of white text on the feedback colours (must be at least 4.5:1). |
| `scripts/generate_ui_docs.py` | Builds `docs/UI_LAYOUTS.md` and the `docs/ui/` previews from the storyboard. |
| `scripts/verify_windows.ps1` | Runs every Windows-side check, prints a PASS/FAIL table and exits non-zero on failure. |
| `docs/UI_LAYOUTS.md` | Layout documentation generated from the storyboard, with design previews. |

## What is verified where

iOS apps can't be compiled, run or tested on Windows. Xcode, the iOS SDK, UIKit, `ibtool` and the Simulator only exist
on macOS. The project is split so that most of it can still be checked on Windows:

| Check | Windows | macOS CI (`ios.yml`) |
|---|---|---|
| `Core`: `swift build`, `swift test` (39 XCTest tests) | yes | yes |
| Storyboard static validation (`validate_storyboard.py`) | yes | yes |
| Colour contrast (`contrast_check.py`) | yes | yes |
| `ibtool` compile of both storyboards, failing on any error or warning | no | yes |
| App build for the iOS Simulator (fails on warnings in project sources) | no | yes |
| App unit tests on an iPhone simulator | no | yes |
| Running the app interactively | no | open in Xcode on a Mac |

`validate_storyboard.py` checks the following:

- the XML is well formed, ids are unique, and every outlet, collection, action, segue, constraint and layout-guide reference resolves
- `ShowQuizSegue` and `TopicCell` exist and match the Swift code
- every `@IBOutlet`, outlet collection and `@IBAction` is connected exactly once, and the reverse. The answer collection must hold exactly four buttons, tags 0 to 3
- custom classes exist and use `customModule="GamifyLearn"`
- every label and button uses a Dynamic Type text style with automatic font adjustment
- every colour is a named asset or a declared system colour
- every view is fully constrained, and the constraint constants from the spec are present
- every hand-written frame agrees with its required constraints, so Interface Builder will not report misplaced views
- `App/Sources` contains no programmatic UI (`addSubview`, `NSLayoutConstraint`, anchors, `UILabel(` and similar)

## Windows setup and checks

1. Install Git, Python 3 and the Swift toolchain. Follow the [Swift on Windows guide](https://www.swift.org/install/windows/):
   it needs Visual Studio 2022 Build Tools with the MSVC v143 C++ tools and a Windows 10/11 SDK. With winget:

   ```powershell
   winget install --id Microsoft.VisualStudio.2022.BuildTools -e --override "--wait --passive --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 --add Microsoft.VisualStudio.Component.Windows11SDK.22621"
   winget install --id Swift.Toolchain -e
   ```

2. Open a new terminal and confirm with `swift --version`.
3. Run all Windows checks:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\verify_windows.ps1
   ```

   Or run them one at a time:

   ```powershell
   cd Core; swift build; swift test; cd ..
   python scripts\validate_storyboard.py
   python scripts\contrast_check.py
   ```

4. Regenerate the UI documentation after a storyboard change. The PNG export uses Microsoft Edge headless:

   ```powershell
   python scripts\generate_ui_docs.py
   ```

On Windows the Swift 6.x toolchain prints `reference to type 'wchar_t' broken by a context change` warnings. They come
from the toolchain's own `WinSDK` module, not from this project, and they don't affect the result.

## Running the app (macOS with Xcode 15 or later)

```bash
brew install xcodegen
xcodegen generate
open GamifyLearn.xcodeproj
```

Choose an iPhone simulator (for example *iPhone 15 Pro*), then press **Run** (Cmd+R). Run the tests with **Product > Test** (Cmd+U).

To run the same steps as CI from a terminal:

```bash
xcodegen generate
xcrun ibtool --errors --warnings --notices --output-format human-readable-text App/Resources/Main.storyboard
xcodebuild -project GamifyLearn.xcodeproj -scheme GamifyLearn -destination 'generic/platform=iOS Simulator' build CODE_SIGNING_ALLOWED=NO
xcodebuild -project GamifyLearn.xcodeproj -scheme GamifyLearn -destination 'platform=iOS Simulator,name=iPhone 15 Pro' test CODE_SIGNING_ALLOWED=NO
(cd Core && swift test)
```

To run on a physical device, choose your team under *Signing & Capabilities*. The bundle id is `com.example.gamifylearn`.

## Gamification rules

- **Points:** 10 per correct answer, plus a 10-point bonus for a perfect round, so a round is worth at most 60
- **Level:** `points / 100 + 1`. XP within the level is `points % 100`
- **Daily streak:**
  - starts at 1 when there is no previous round
  - stays the same for another round on the same calendar day
  - goes up by 1 the next calendar day
  - resets to 1 after any longer gap
- **Badges** (each awarded once):
  - First Steps: 1 round
  - Perfect Five: 5/5
  - Streak Starter: 3-day streak
  - Century: 100 points
  - Topic Explorer: all five topics completed
- Leaving a round early saves nothing. A finished round is saved exactly once.

## Accessibility

- Dynamic Type text styles everywhere, and labels can wrap
- The Quiz scene scrolls and topic rows size themselves, so the largest accessibility sizes still work
- Touch targets are at least 44 pt (answer buttons are at least 54 pt)
- VoiceOver labels such as `Answer 2 of 4: ...`, plus *Correct* / *Incorrect* announcements
- Reduce Motion skips the progress and feedback animations
- Named colours have dark variants, and white text on the feedback colours is at least 5.3:1
