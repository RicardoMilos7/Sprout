# Ledger of the Realm

10,000 provinces with twelve columns, 240 realms that serve each other, and a new day each
second. Open this folder in Sprout Studio and press **Play**.

- **Provinces** is one table: click a title to sort, Shift and click to sort by several columns,
  search, make a column wider at its edge, and hide some under **Columns**. Select with a click,
  Shift and Ctrl, and the line above says what they have together. **Recruit** changes a row.
- **Who rules whom** is a tree. Choose a realm, and the list beside it has its provinces.
- **Chronicle** has 5,000 deeds as text with icons, colours and links, in five languages. A link
  looks up its province. The names of the guests are full of markup signs, and stay as they are.
  Japanese letters are boxes on Windows for now.
- The note at the lower right is [a file](screens/notice.screen.json), and
  [text.markup.json](screens/text.markup.json) names the icons and styles.
- Every day changes 400 provinces. The selection and the place in the table stay.

```sh
carrot test games/realm-demo
carrot run games/realm-demo --example day_speed --release
carrot run packages/player --example text_speed --release
```

[realm.ct](src/realm.ct) has the tables, and [chronicle.ct](src/chronicle.ct) the texts. See [the guide](../../docs/game-screens.md#tables-lists-and-trees).
