---
trigger: always_on
---

# Flutter Coding Standards

Apply these rules to all Dart/Flutter code under `app/`:

1. **Feature-First Folder Structure**: Organize code under `app/lib/features/<feature>/` (e.g., `auth/`, `cases/`, `upload/`, `report/`), with shared primitives under `app/lib/core/`. Keep `presentation/`, `data/`, and `models/` cleanly separated per feature.
2. **Sound Null Safety**: Write strictly null-safe Dart. Avoid force-unwrapping (`!`) on nullable values unless guaranteed by an immediate preceding guard; prefer pattern matching or safe defaults.
3. **Simple State Management**: Keep state management lightweight and consistent across the app (e.g., `ChangeNotifier` / `ValueNotifier` or simple Riverpod providers). Do not introduce heavy boilerplate or multiple competing state libraries.
4. **No Business Logic in Widgets**: Widgets are for UI rendering and user event dispatch only. Move API calls, Firebase Auth interactions, validation rules, and state transitions into controllers/repositories/services.
5. **Web-First, Mobile-Capable**: Ensure responsive layouts that work cleanly on desktop browsers (primary demo surface) and mobile viewports, and prominently render the non-legal-advice disclaimer on report/summary views.

