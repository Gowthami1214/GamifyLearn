# Agent notes for GamifyLearn

- UI lives only in `App/Resources/Main.storyboard`; never create or lay out views in Swift (the validator greps for it).
- When editing the storyboard by hand, keep every `<rect key="frame">` consistent with its constraints
  (iPhone 15 Pro, `retina6_12`: safe area top 103 pt with a nav bar, bottom inset 34 pt). The validator checks this.
- Windows verification (all must pass): `powershell -ExecutionPolicy Bypass -File scripts\verify_windows.ps1`
  - Core only: `cd Core; swift build; swift test`
  - Storyboard: `python scripts\validate_storyboard.py`; colours: `python scripts\contrast_check.py`
- After any storyboard change regenerate docs: `python scripts\generate_ui_docs.py` (PNG export needs Microsoft Edge).
- The iOS app itself is only buildable on macOS: `xcodegen generate`, then see `.github/workflows/ios.yml`.
- Swift on this machine: toolchain 6.4.3 under `%LOCALAPPDATA%\Programs\Swift`; `SDKROOT` is set in the user environment.
  The `wchar_t ... broken by a context change` warnings come from the toolchain's WinSDK module and are expected.
