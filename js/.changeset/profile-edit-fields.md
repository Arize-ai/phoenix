---
"@arizeai/phoenix-cli": minor
---

`px profile edit` now opens the editor with every supported profile field, set to `null` when the profile doesn't set it, and prints what each field is for before opening the editor. A profile made with a bare `px profile create <name>` no longer opens as `{}`. Fields left `null` are unset on save. OAuth tokens from `px auth login` are no longer shown in the editor and are kept on save, including tokens another `px` process refreshed while the editor was open. Changing or unsetting the profile's endpoint removes the tokens.
