# Trading Post

A menu, a settings screen and a ledger in a window, made only of screen files. There is no
view function and no system that fills a screen: [the code](src/post.ct) says what goods and
options there are, opens the menu, and applies what the settings send.

| Screen | Shows |
| --- | --- |
| [menu](screens/menu.screen.json) | Buttons that open the other two screens |
| [settings](screens/settings.screen.json) | A slider and a check linked to `Options`, and **Back** |
| [ledger](screens/ledger.screen.json) | A window with a table: a row for every entry of `Good` in [data](data/goods.data.json), to sort by any column |

Open this folder in Sprout Studio and choose **Screens** to change them, or change them from a
terminal with `sprout game edit-screen`.

```sh
carrot test games/menu-demo
```

See [the guide](../../docs/game-screens.md).
