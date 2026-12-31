# `sprout_screens`

The screens of a game as plain data: elements (`Ui`), the difference between two screens
(`compare`, `apply`), text with styles, icons and links (`Rich`, `Markup`), and screen files with links to values of the game (`ScreenFile`,
`fill_in`). It draws nothing and knows no window, so it is compiled into every game.

Game code uses it through [`sprout_game`](../game/README.md#screens). `sprout_player` draws
the elements with Radish. See [the guide](../../docs/game-screens.md) for how to make a
screen, and why only changes leave the game.
