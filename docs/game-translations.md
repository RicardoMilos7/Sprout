# Translate a Sprout project

Put a locale index in `data/locales/index.json`:

```json
{"default":"en","languages":["en","es"]}
```

In `data/locales/en.json`, give each key an English caption:

```json
{"menu.play":"Play","market.greeting":"Hello, {name}!"}
```

Use the same keys and placeholders in `data/locales/es.json`:

```json
{"menu.play":"Jugar","market.greeting":"¡Hola, {name}!"}
```

Put `@text:menu.play` in a world **Label**, **Screen Text** or **Screen Button**.
You can use the marker for a control's accessible name as well. Text without a
marker is literal. To show the marker itself, type `@@text:menu.play`.

List the font files each language needs in the same index. The paths are
project-relative, use `.ttf`, `.otf`, `.ttc` or `.otc`, and are bundled into the
exported game under `data/`:

```json
{"default":"en","languages":["en","es","ja"],
 "fonts":{"es":["fonts/Inter-Espanol.ttf"],"ja":["fonts/NotoSansJP-Regular.otf"]}}
```

The exporter refuses a missing, linked or larger-than-32-MiB font, and keeps
declared fonts even when unreferenced-media pruning is enabled.

The native player and visual preview load the project default from the same
files. A host that embeds Sprout can offer a language switch with
`Playing.select_language("es")` without restarting the current scene. Runtime
lookup falls back to the project default; an unknown key shows
`[[missing:menu.play]]`. An exported game includes the locale files. Before
building, the exporter reports missing scene keys or translations whose keys
or template placeholders don't match the default text.

Offer `Playing.languages()` in a native player's language settings. The
selection reaches the game's `Res<Language>` before the next submitted frame,
and the host's captions update as soon as the selection is made. An unknown
language leaves both unchanged. Treat the language as a local presentation
preference; don't derive lockstep simulation decisions from translated text.

For native game screens, put the same caption key on a text, button, check,
window title, tab title, choice answer, input hint, or spoken label. The
**Screens** workspace uses the same controls: select a preview language to
see changes without editing the screen file or resetting a focused input.
A translation saved in Studio can refresh this preview in place. Input
values, choice keys, and game event payloads are not translated.

```carrot
priv use sprout_game.Ui

fn start_screen(): Ui {
    Ui.window("@text:menu.play", Ui.column([
        Ui.button("@text:menu.play").key("play"),
        Ui.text("@@text:menu.play"),
    ]))
}
```

## Translate in Studio

Open **View → Open Translation Workspace** (or the **Translations** dock tab).
Add a language with a BCP 47 tag, then add a text key in the default language.
Choose the target language and select a key to edit both values side by side.
The key list is paged; search matches names or either language's text. **Missing**
shows absent default or target values, **Placeholders** reveals mismatched
template names, and **Unused hints** uses bounded project source scanning.
Dynamically computed keys can look unused; these hints are never a proof that
a key can be deleted.

Try the rendered value with a JSON object of sample placeholder strings,
such as `{"name":"Ari"}`. Preview uses the game's template interpolation and
default-language fallback. **Save language** commits only the chosen language
file. Studio refuses to overwrite an externally modified file or index.
**Reload** asks before discarding draft edits; closing Studio, returning to the
project hub, and exporting also protect drafts. After saving, **Preview in
Screens** selects that language in the actual screen preview without changing
authored widget identifiers or typed input. Export checks static authored
scene, screen, and data JSON caption references as well as catalog consistency.

## Translate from code

Use the catalog independently of the host for data fields, dynamic captions
and locale-format numbers and dates. `load_project` is for native projects and
`parse` accepts caller-supplied language files, including embedded data.

```carrot
priv use sprout_l10n.GameTexts

fn greeting(texts: &mut GameTexts): Result<String, String> {
    texts.select("es")?
    let args = Map.from([("name".to_string(), "Ari".to_string())])
    Result.Ok(texts.text("market.greeting", &args).text)
}
```

Pass keys to catalog lookup as plain names; the `@text:` marker is for
authored captions. `number`, `money`, and `date` use the selected language's
Carrot `i18n` rules. Game systems can use `Res<Language>` for `number`, `short`,
`percent`, `money`, and `date` formatting as well.

In a game system, read the project catalog through its `Files` parameter. This
uses the same approved overlays as the rest of the game's data. A real game
should keep the parsed catalog in a resource and reload it when `files.changed()`
is true, rather than parse it on every update. Apply `language.value.tag` again
when the player's selection changes.

```carrot
priv use sprout_game.{Files, Language, Res}
priv use sprout_l10n.GameTexts

fn market_caption(files: Files, language: Res<Language>): Result<String, String> {
    let mut texts = GameTexts.load_with(|path: str| files.text(path))?
    texts.select(language.value.tag.as_str())?
    let values = Map.from([("name".to_string(), "Ari".to_string())])
    Result.Ok(texts.text("market.greeting", &values).text)
}
```

The `text_load` example in `packages/l10n` measures loading a real
50,000-key catalog, including reading and validating its language files:

```sh
carrot run packages/l10n --example text_load --release --locked
```

In the Linux x86-64 cloud build, seven reads of the 1.23 MB fixture took
22.5 to 56.9 ms (22.7 ms median, including JSON parse and catalog construction).
The filesystem cache was warm; this is not a reference-PC or cold-disk result.
