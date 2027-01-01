# Tools that a game or plugin adds to Studio

A game, or a plugin it uses, can add tools to Sprout Studio: a panel, fields in the
Inspector and the Data panel, menu commands, and clicks in the 2D and 3D views. They are
written in Carrot, and their screens are the same `Ui` as the screens of a game, drawn
with Radish. [`games/lands-demo`](../games/lands-demo) is a complete one: it paints areas
on a picture and edits the data file of each.

## Where a tool is

`studio/tools.json` in the game's folder lists them; a plugin has the same file in its
own package, and its tools are then known as `plugin-id`.

```json
{
  "tools": [
    {
      "id": "areas",
      "title": "Areas",
      "files": ["assets/map.png", "data/areas/"],
      "menu": [{ "id": "clear", "label": "Clear the chosen area" }],
      "views": ["2d"],
      "inspects": ["Region"]
    }
  ]
}
```

| Key | What it is for |
| --- | --- |
| `id`, `title` | Its name. The code is the package `studio/<id>/`, or `studio/<package>/` |
| `files` | The files it reads and changes, from the game's folder; a name ending in `/` is a folder. Only below `assets/`, `data/`, `languages/` and `screens/` |
| `menu` | Commands, in the tool's card and the command palette (Ctrl P) |
| `views` | `2d`, `3d`: the views whose clicks it can take |
| `inspects` | Component and data types that it shows its own fields for |

The package is an ordinary program whose only dependency it needs is
[`sprout_studio_tool`](../packages/studio_tool):

```carrot,no_run
use sprout_studio_tool.{ToolAnswer, ToolAsk, ToolCall, Ui, on, run}

fn answer(call: ToolCall): Result<ToolAnswer, String> {
    let screen = Ui.column([on(Ui.button("More"), "more")])
    Result.Ok(ToolAnswer.show(screen))
}

fn main() {
    run(answer)
}
```

## What happens

Studio builds the tool with `carrot build --offline` when it is first used and again when
its source changes, and shows the compiler's words when it does not build. For each thing
the player does, Studio starts the program, writes one `ToolCall` to its standard input
and reads one `ToolAnswer` from its standard output. Nothing of the tool stays running in
between; what it has to remember it gives back in `keep`.

The call holds what was asked (`Open`, an `Event` of its screen, a `Menu` command or a
`View` click), the files that the list names, the scene, its entities, the selection and,
for fields, what is inspected. The answer can hold a new screen, new contents for files,
scene commands (those of the headless scene API) and a line for the player.

- A tool gets no handle to the project. Studio writes only the files its entry names,
  checks that none changed since the call, and runs the scene commands itself.
- All of one answer is one step of **Undo**, files and scene together.
- A tool that crashes, runs longer than 5 seconds or answers something that does not hold
  together changes nothing; its message is shown in the panel, and Studio and unsaved
  work go on.
- The program runs with your rights, as the game's own code does when it plays. This
  keeps a mistake from doing harm; it is not a sandbox against a program that means to.
- Exported games do not contain `studio/`.

In Studio the tools are under **World → Tools of this game**. Views give their clicks to a
tool only while **Clicks in the view go to the tool** is on.

## Without a window

```sh
sprout game tool PROJECT                       # list the tools
sprout game tool PROJECT --tool areas --press paint --entered '{"x":10,"y":10}'
sprout game tool PROJECT --tool areas --menu clear --apply
sprout game tool PROJECT --tool areas --click 2,1 --apply
```

Without `--apply` it says what it would change. `--json` gives the whole answer with the
screen, `--inspect Region:north` asks for the fields, and `--state` passes what the last
answer kept.

# Editor tool command protocol

`sprout_editor` provides the headless boundary for editor tools. The host can
capture a scene and selection with `prepare_tool`, then send that request to an
explicitly selected native tool using `run_editor_tool` on a worker.
Apply its response with `apply_tool_reply` and the original request.

The tool receives one UTF-8 JSON request on standard input and writes one
UTF-8 `EditorToolReply` to standard output. Echo its protocol, action, revision
and digest. For example, an edit can contain the command `rename_entity` and
`params_json` equal to `{"id":"0000000000000001","name":"West corner"}`.
The command names and parameters are the same as the headless scene API.

The host runs the child with bounded output and a deadline. An error, stale
revision, wrong scene or invalid command publishes nothing. A successful
response applies all edits as a single **Undo**. The protocol cannot save
files or run commands on the operating system. The native tool itself runs
with your OS permissions, so select only trusted programs; this is crash
isolation, not an operating-system sandbox.

In Studio, open **World → Plugins → Editor tool**, enter the exact absolute
path to a trusted tool and the action name, then choose **Run and preview
edits**. Review the proposed commands before choosing **Apply edits**.
You can discard the proposal without changing the scene. The same boundary
is available to custom hosts; tools that Studio finds by itself, with panels,
view clicks and Inspector fields, are the ones above.

## Author an ordinary custom panel

The version-two panel protocol adds a bounded value-only form to the same
trusted tool workflow. Studio renders the controls with Radish; the child
never receives a live widget, filesystem handle, project path, or editor
authority. Existing version-one tools and their command JSON are unchanged.

Try the included [region panel](../editor/examples/region_panel.ct). From
the root of this repository, build it as a native executable at an absolute
path you control:

```sh
carrot build editor --example region_panel --release --locked --offline -j1 -o /absolute/path/region_panel
```

On Windows choose a native executable filename ending in `.exe`. Open a
project in Studio, select one or more entities, then open **World → Plugins →
Editor tool**. Enter the executable's exact absolute path and action
`region.open`, and choose **Open custom panel**. Edit the region name and
district number, choose North or South, or toggle the geographical prefix.
**Preview region name** invokes the declared action on the same trusted
program. The proposed ordinary scene commands appear before **Apply panel
edits**. Apply publishes one undoable edit batch; Discard publishes nothing.
The example renames the selected entities; it does not save files or mutate
a viewport directly.

To change a panel's code, rebuild the executable at the trusted path and
choose **Reload panel**. Studio captures a fresh scene and opens the new
definition. Compatible, valid drafts with unchanged stable field IDs are
preserved; removed fields, changed control types, or invalidated constraints
use the new defaults. Reload is explicit: observing an executable change
never starts a process automatically. A crash, timeout, malformed reply,
or stale response cannot change the scene or replace a panel from a
different invocation.

### Protocol 2

A child accepts one UTF-8 `EditorPanelRequest` on standard input and writes
one UTF-8 `EditorPanelReply` to standard output. The outer protocol is
`EDITOR_PANEL_PROTOCOL` (2). The nested `scene` value is the ordinary
version-one request/reply; echo its action, revision and digest unchanged.
On entry the outer `panel` is absent and `values` is empty. On a declared
button action, Studio supplies the current panel ID and one typed value per
interactive field in schema order. Read-only text is not an input.
A program can query an input with `request.value("name")` and return a
fresh definition with its reply.

```carrot
use sprout_editor.{EditorPanel, EditorPanelAction, EditorPanelControl, EditorPanelField}

fn panel(): EditorPanel {
    EditorPanel {
        id: "region".to_string(),
        title: "Region editor".to_string(),
        description: "Edit the selected region.".to_string(),
        fields: [
            EditorPanelField {
                id: "name".to_string(),
                label: "Region name".to_string(),
                control: EditorPanelControl.Text {
                    value: "Valley".to_string(),
                    maximum: 64,
                },
            },
        ].to_list(),
        actions: [
            EditorPanelAction {
                id: "region.rename".to_string(),
                label: "Preview rename".to_string(),
            },
        ].to_list(),
    }
}
```

Controls are read-only text, bounded single-line text, whole numbers with
inclusive minimum and maximum, a toggle, and a bounded set of named choices.
Panels have at most 32 fields, 16 actions and 16 choices per field; stable
keys are unique short ASCII identifiers. Text inputs are limited to at most
1,024 UTF-8 bytes and labels/descriptions have smaller independent display
budgets. The host checks a complete schema before drawing it and checks
the typed draft inputs before executing an action. Invalid, duplicate,
missing or unexpected fields fail closed.

The same headless APIs are available to custom hosts:
`prepare_editor_panel`, `run_editor_panel`, `preview_editor_panel`,
and `apply_editor_panel`. The process uses the existing 16 MiB request,
128 KiB stdout and bounded stderr limits, an isolated working directory,
and a short deadline (3 seconds by default). Preview dry-runs scene commands
against the captured snapshot. Apply checks the original receipt and current
revision again, so stale previews cannot silently edit a newer scene.

This is an ordinary hosted custom panel and command-authoring capability, not
an in-process arbitrary Radish plugin. For panels that Studio finds and builds
by itself, use a tool of the game or a plugin, above. Run only native tool
executables you trust, as in protocol 1.
